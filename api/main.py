# api/main.py
from dotenv import load_dotenv
import os
import sys
import json
import re
import hashlib
from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple, Optional
import math

import redis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, PROJECT_ROOT)

from prompt.builder import build_prompt, build_itinerary
from service.places import enrich_places_to_ui, apply_enrichment_to_trip
from rag.retriever import load_vector_store
from rag.utils import sanitize_folder_name
from api.typhoon import call_typhoon_api

# -------------------------
# Redis
# -------------------------
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
try:
    r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    r.ping()
except Exception:
    r = None  # ถ้า redis ไม่พร้อม ยังให้ระบบทำงานได้

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

print("✅ FastAPI app initialized.")

# -------------------------
# helpers
# -------------------------
def _parse_date(value: Any) -> datetime.date:
    if value is None:
        raise ValueError("date is required")
    if isinstance(value, datetime):
        return value.date()
    if hasattr(value, "year") and hasattr(value, "month") and hasattr(value, "day"):
        # date object
        return value
    return datetime.strptime(str(value), "%Y-%m-%d").date()

def _clean_llm_output(raw: str) -> str:
    """
    ดึง JSON array ออกจากข้อความโมเดล
    """
    cleaned = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE)
    match = re.search(r"(\[[\s\S]*\])", cleaned)
    if not match:
        raise ValueError("ไม่พบ JSON array ที่สมบูรณ์จากโมเดล")
    return match.group(1).strip()

def _sanitize_numbers(obj: Any) -> Any:
    """
    แก้ NaN/Inf ให้เป็น None เพื่อให้ json.dumps ไม่พัง
    """
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return obj
    if isinstance(obj, dict):
        return {k: _sanitize_numbers(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_numbers(v) for v in obj]
    return obj

def _safe_json(obj: Any) -> str:
    safe_obj = _sanitize_numbers(obj)
    return json.dumps(safe_obj, ensure_ascii=False, default=str, allow_nan=False)

def _extract_sources_and_preview(docs: List[Any], preview_chars: int = 1500) -> Tuple[List[str], str]:
    """
    รวม source จาก metadata และตัด preview ของ context
    """
    sources = []
    seen = set()

    # รวมจาก metadata ให้มากที่สุด
    for d in docs:
        md = getattr(d, "metadata", {}) or {}
        # ลำดับความสำคัญของ key ที่มักเจอ
        src = (
            md.get("source")
            or md.get("file")
            or md.get("filename")
            or md.get("path")
            or md.get("url")
            or md.get("doc_id")
        )
        if src:
            s = str(src)
            if s not in seen:
                seen.add(s)
                sources.append(s)

    # context preview
    context_text = "\n\n".join(getattr(d, "page_content", "") for d in docs)
    context_preview = context_text[:preview_chars]

    return sources, context_preview

# -------------------------
# API
# -------------------------
@app.post("/api/plan/generate")
def generate_plan(payload: Dict[str, Any]):
    try:
        province = payload.get("province")
        if not province:
            raise HTTPException(status_code=422, detail="province is required")

        # รองรับทั้ง start_date/end_date แบบ string
        start_date = _parse_date(payload.get("start_date"))
        end_date = _parse_date(payload.get("end_date"))

        # ฟิลด์ใหม่ที่คุณเพิ่ม
        travel_with = payload.get("travel_with")  # เช่น "เพื่อน", "แฟน", "ครอบครัว"
        num_people = payload.get("num_people")    # เช่น 3,4

        # รองรับทั้งชื่อ field ใหม่/เก่า
        user_input = {
            "start_date": start_date,
            "end_date": end_date,
            "group_type": payload.get("group_type") or travel_with,  # compatibility
            "travel_with": travel_with,
            "num_people": num_people,
            "interests": payload.get("interests", payload.get("themes", [])) or [],
            "activities": payload.get("activities", []) or [],
            "budget_type": payload.get("budget_type", "per_person"),
            "budget_amount": payload.get("budget_amount", payload.get("budget", 0)),
            "num_plans": int(payload.get("num_plans", 1)),
            "preferred_province": province,
        }

        force_refresh = bool(payload.get("force_refresh", False))
        debug_mode = bool(payload.get("debug", True))  # ให้ default เป็น True จะได้เห็นแหล่งที่มาเลย

        # -------------------------
        # Cache key
        # -------------------------
        cache_key = hashlib.sha256(
            json.dumps(user_input, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        redis_key = f"trip_result:{cache_key}"

        if r and (not force_refresh):
            cached = r.get(redis_key)
            if cached:
                print("⚡ ใช้ผลลัพธ์จาก Redis Cache")
                return json.loads(cached)

        # -------------------------
        # Vector store (สำคัญ: ใช้ sanitize ให้ตรงกับโฟลเดอร์ embedding)
        # -------------------------
        safe_prov = sanitize_folder_name(province)
        vector_store = load_vector_store(safe_prov)
        if not vector_store:
            raise HTTPException(status_code=404, detail=f"ไม่พบ vector store ของจังหวัด {province}")

        query = f"{province} " + " ".join(user_input["interests"]) + " " + " ".join(user_input["activities"])
        print(f"🔍 FAISS Query: {query}")

        docs = vector_store.similarity_search(query, k=15)
        print(f"📚 ดึง context ทั้งหมด {len(docs)} รายการ")

        # ✅ จุดสำคัญ: ดึง “แหล่งที่มา” ของเอกสารที่ถูก retrieve
        used_sources, used_context_preview = _extract_sources_and_preview(docs)

        context_text = "\n\n".join(d.page_content for d in docs)

        full_prompt = f"""
คุณคือผู้ช่วยวางแผนท่องเที่ยวประเทศไทย (Trip Planner)
ห้ามแต่งชื่อใหม่ ห้ามอ้างอิงสถานที่นอก context

Context (ใช้ได้เท่านี้เท่านั้น):
{context_text}

---

{build_prompt(user_input)}
""".strip()

        # -------------------------
        # Call Typhoon -> fallback
        # -------------------------
        plans = None
        llm_mode = "typhoon"

        try:
            raw_result = call_typhoon_api(full_prompt)
            json_text = _clean_llm_output(raw_result)

            try:
                plans = json.loads(json_text)
            except Exception:
                import json5
                plans = json5.loads(json_text)

            if not isinstance(plans, list):
                plans = [plans]

        except Exception as e:
            llm_mode = "fallback"
            print(f"⚠️ Typhoon failed -> fallback build_itinerary(): {e}")

            plans = build_itinerary(
                province=province,
                start_date=str(start_date),
                end_date=str(end_date),
                themes=user_input["interests"],
                activities=user_input["activities"],
                budget=float(user_input["budget_amount"] or 0),
                num_plans=int(user_input["num_plans"]),
            )

        result_json: Dict[str, Any] = {"plans": plans}

        # -------------------------
        # Enrich
        # -------------------------
        print("📍 เริ่ม enrich ข้อมูลสถานที่...")
        enriched_places = enrich_places_to_ui(result_json)
        final_trip_data = apply_enrichment_to_trip(result_json, enriched_places)

        # -------------------------
        # Debug attribution (หลักฐานว่ามาจาก PDF/CSV อะไรบ้าง)
        # -------------------------
        if debug_mode:
            final_trip_data["debug"] = {
                "llm_mode": llm_mode,                 # typhoon หรือ fallback
                "retrieved_k": len(docs),
                "used_sources": used_sources,         # ✅ ถ้ามี pdf จะเห็นเป็น pdf:xxx.pdf
                "used_context_preview": used_context_preview,
                "query": query,
                "province_sanitized": safe_prov,
            }

        # -------------------------
        # Cache
        # -------------------------
        if r:
            r.setex(redis_key, timedelta(days=1), _safe_json(final_trip_data))

        # ป้องกัน NaN/Inf ก่อนส่งกลับ
        return _sanitize_numbers(final_trip_data)

    except HTTPException:
        raise
    except Exception as e:
        print("❌ ERROR:", e)
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port, reload=True)
