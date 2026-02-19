# api/main.py
from dotenv import load_dotenv
import os
import sys
import json
import re
import hashlib
from datetime import datetime, timedelta
from typing import Dict, Any

import redis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, PROJECT_ROOT)

from rag.utils import sanitize_folder_name
from rag.retriever import load_vector_store
from prompt.builder import build_prompt, build_vector_store, build_itinerary
from api.typhoon import call_typhoon_api

# -------------------------
# Redis (optional)
# -------------------------
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
try:
    r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    r.ping()
except Exception:
    r = None

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def _parse_date(value: Any):
    if isinstance(value, datetime):
        return value.date()
    return datetime.strptime(str(value), "%Y-%m-%d").date()

def _clean_llm_output(raw: str) -> str:
    cleaned = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE)
    match = re.search(r"(\[[\s\S]*\])", cleaned)
    if not match:
        raise ValueError("ไม่พบ JSON array ที่สมบูรณ์จากโมเดล")
    return match.group(1).strip()

def _safe_json(obj: Any) -> str:
    # กัน NaN/Inf ทำให้ json ไม่ compliant
    def _clean(x):
        if isinstance(x, float):
            if x != x or x == float("inf") or x == float("-inf"):
                return None
        if isinstance(x, dict):
            return {k: _clean(v) for k, v in x.items()}
        if isinstance(x, list):
            return [_clean(v) for v in x]
        return x
    return json.dumps(_clean(obj), ensure_ascii=False, default=str)

@app.post("/api/plan/generate")
def generate_plan(payload: Dict[str, Any]):
    try:
        province = payload.get("province")
        if not province:
            raise HTTPException(status_code=422, detail="province is required")

        start_date = _parse_date(payload.get("start_date"))
        end_date = _parse_date(payload.get("end_date"))

        user_input = {
            "start_date": start_date,
            "end_date": end_date,
            "group_type": payload.get("group_type"),
            "travel_with": payload.get("travel_with"),
            "num_people": payload.get("num_people"),
            "interests": payload.get("interests", []),
            "activities": payload.get("activities", []),
            "budget_type": payload.get("budget_type", "per_person"),
            "budget_amount": payload.get("budget_amount", 0),
            "num_plans": int(payload.get("num_plans", 1)),
            "preferred_province": province,
        }

        force_refresh = bool(payload.get("force_refresh", False))

        cache_key = hashlib.sha256(
            json.dumps(user_input, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        redis_key = f"trip_result:{cache_key}"

        if r and (not force_refresh):
            cached = r.get(redis_key)
            if cached:
                return json.loads(cached)

        # ✅ normalize จังหวัดเป็นชื่อโฟลเดอร์เดียวกันเสมอ
        safe_prov = sanitize_folder_name(province)

        # ✅ ถ้าไม่มี index -> สร้างอัตโนมัติ (PDF-only)
        vs = load_vector_store(safe_prov)
        if not vs:
            vs = build_vector_store(safe_prov)

        query = f"{province} " + " ".join(user_input["interests"]) + " " + " ".join(user_input["activities"])
        docs = vs.similarity_search(query, k=15)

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
        llm_mode = "fallback"
        used_sources = []

        try:
            raw = call_typhoon_api(full_prompt)
            json_text = _clean_llm_output(raw)
            plans = json.loads(json_text)
            if not isinstance(plans, list):
                plans = [plans]
            llm_mode = "typhoon"
            used_sources = list({d.metadata.get("source") for d in docs if d.metadata.get("source")})
        except Exception as e:
            plans = build_itinerary(
                province=province,
                start_date=str(start_date),
                end_date=str(end_date),
                themes=user_input["interests"],
                activities=user_input["activities"],
                budget=float(user_input["budget_amount"] or 0),
                num_plans=int(user_input["num_plans"]),
            )

        result = {
            "plans": plans,
            "debug": {
                "llm_mode": llm_mode,
                "retrieved_k": len(docs),
                "used_sources": used_sources,
                "used_context_preview": context_text[:800],
                "query": query,
                "province_sanitized": safe_prov,
            }
        }

        if r:
            r.setex(redis_key, timedelta(days=1), _safe_json(result))

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port)
