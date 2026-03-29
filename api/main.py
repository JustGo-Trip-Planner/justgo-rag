from dotenv import load_dotenv
import os
import sys
import json
import re
import hashlib
from datetime import datetime, timedelta, date
from typing import Dict, Any, List, Optional

import redis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv()

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from prompt.builder import build_prompt
from service.places import enrich_places_to_ui, apply_enrichment_to_trip
from api.gemini_client import call_gemini_api
from rag.retriever import load_vector_store


# -------------------------
# Redis (optional)
# -------------------------
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
try:
    r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    r.ping()
except Exception:
    r = None


# -------------------------
# FastAPI app
# -------------------------
app = FastAPI(title="Gemini + RAG Trip Planner API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -------------------------
# Request model
# -------------------------
class PlanGenerateRequest(BaseModel):
    province: str
    start_date: str
    end_date: str
    group_type: Optional[str] = "ทั่วไป"
    interests: List[str] = Field(default_factory=list)
    activities: List[str] = Field(default_factory=list)
    budget_type: Optional[str] = "ปานกลาง"
    budget_amount: Optional[float] = 3000
    num_plans: Optional[int] = 1
    force_refresh: Optional[bool] = False


# -------------------------
# Helpers
# -------------------------
def dump_payload(payload: PlanGenerateRequest) -> Dict[str, Any]:
    if hasattr(payload, "model_dump"):
        return payload.model_dump()
    return payload.dict()


def parse_date(value: Any):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError as e:
            raise HTTPException(status_code=422, detail=f"รูปแบบวันที่ไม่ถูกต้อง: {value}") from e
    raise HTTPException(status_code=422, detail=f"รูปแบบวันที่ไม่ถูกต้อง: {value}")


def clean_llm_output(raw: str) -> str:
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    match = re.search(r"(\[[\s\S]*\]|\{[\s\S]*\})", cleaned)
    if not match:
        raise HTTPException(status_code=500, detail="ไม่พบ JSON ที่สมบูรณ์จาก Gemini API")

    return match.group(1).strip()


def safe_json_dumps(obj: Any) -> str:
    def _clean(x: Any):
        if isinstance(x, float):
            if x != x or x == float("inf") or x == float("-inf"):
                return None
        if isinstance(x, dict):
            return {k: _clean(v) for k, v in x.items()}
        if isinstance(x, list):
            return [_clean(v) for v in x]
        return x

    return json.dumps(_clean(obj), ensure_ascii=False, default=str)


def build_cache_key(user_input: Dict[str, Any]) -> str:
    cache_payload = {
        "rag_version": "v1",
        **user_input,
    }
    return hashlib.sha256(
        json.dumps(cache_payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def build_retrieval_query(province: str, interests: List[str], activities: List[str]) -> str:
    parts = [province]
    if interests:
        parts.append(" ".join(interests))
    if activities:
        parts.append(" ".join(activities))
    return " ".join(part for part in parts if part).strip()


def retrieve_context(province: str, interests: List[str], activities: List[str], k: int = 15) -> str:
    retrieval_query = build_retrieval_query(province, interests, activities)
    print("🔎 Retrieval query:", retrieval_query)

    try:
        vector_store = load_vector_store(province)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"โหลด vector store ไม่สำเร็จ: {str(e)}") from e

    try:
        docs = vector_store.similarity_search(retrieval_query, k=k)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ค้นหา context จาก RAG ไม่สำเร็จ: {str(e)}") from e

    if not docs:
        raise HTTPException(status_code=404, detail=f"ไม่พบข้อมูล RAG สำหรับจังหวัด {province}")

    context = "\n\n".join(doc.page_content for doc in docs)
    print("📚 Retrieved context:")
    print(context[:1500] + "...")
    return context


def process_single_payload(payload: PlanGenerateRequest) -> Dict[str, Any]:
    province = (payload.province or "").strip()
    if not province:
        raise HTTPException(status_code=422, detail="province is required")

    start_date = parse_date(payload.start_date)
    end_date = parse_date(payload.end_date)

    if end_date < start_date:
        raise HTTPException(
            status_code=422,
            detail="end_date must be greater than or equal to start_date",
        )

    user_input = {
        "start_date": start_date,
        "end_date": end_date,
        "group_type": payload.group_type or "ทั่วไป",
        "interests": payload.interests or [],
        "activities": payload.activities or [],
        "budget_type": payload.budget_type or "ปานกลาง",
        "budget_amount": payload.budget_amount or 3000,
        "num_plans": int(payload.num_plans or 1),
        "preferred_province": province,
    }

    force_refresh = bool(payload.force_refresh or False)

    cache_key = build_cache_key(user_input)
    redis_key = f"trip_result_gemini_rag:{cache_key}"

    if r and not force_refresh:
        try:
            cached = r.get(redis_key)
            if cached:
                print("⚡ ใช้ผลลัพธ์จาก Redis Cache")
                return json.loads(cached)
        except Exception:
            pass

    context = retrieve_context(
        province=province,
        interests=user_input["interests"],
        activities=user_input["activities"],
        k=15,
    )

    try:
        full_prompt = build_prompt(user_input, context)
    except TypeError as e:
        raise HTTPException(
            status_code=500,
            detail="build_prompt ต้องรองรับ 2 arguments: build_prompt(user_input, context)",
        ) from e

    print("🧠 Full Prompt ส่ง Gemini:")
    print(full_prompt[:1500] + "...")

    try:
        raw_result = call_gemini_api(full_prompt)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"เรียก Gemini API ไม่สำเร็จ: {str(e)}") from e

    print("📦 Raw result from Gemini:")
    print(raw_result[:1500] + "...")

    json_text = clean_llm_output(raw_result)

    try:
        parsed = json.loads(json_text)
    except Exception:
        try:
            import json5
            parsed = json5.loads(json_text)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"แปลงผลลัพธ์ JSON ไม่สำเร็จ: {str(e)}") from e

    plans = parsed if isinstance(parsed, list) else [parsed]
    result_json = {"plans": plans}

    print("📍 เริ่ม enrich ข้อมูลสถานที่...")
    try:
        enriched_places = enrich_places_to_ui(result_json)
        final_trip_data = apply_enrichment_to_trip(result_json, enriched_places)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"enrich ข้อมูลสถานที่ไม่สำเร็จ: {str(e)}") from e

    response = {
        "request": dump_payload(payload),
        "result": final_trip_data,
        "debug": {
            "mode": "gemini_rag",
            "province": province,
            "num_plans_requested": int(payload.num_plans or 1),
        },
    }

    if r:
        try:
            r.setex(
                redis_key,
                timedelta(days=1),
                safe_json_dumps(response),
            )
        except Exception:
            pass

    return response


# -------------------------
# Routes
# -------------------------
@app.get("/")
def root():
    return {"message": "Gemini + RAG Trip Planner API is running"}


@app.post("/api/plan/generate")
def generate_plan(payloads: List[PlanGenerateRequest]):
    if not payloads:
        raise HTTPException(
            status_code=422,
            detail="request body must be a non-empty JSON array",
        )

    if len(payloads) > 5:
        raise HTTPException(
            status_code=422,
            detail="ส่งได้ไม่เกิน 5 payload ต่อครั้ง",
        )

    results = []

    for idx, payload in enumerate(payloads):
        try:
            result = process_single_payload(payload)
            results.append(result)
        except HTTPException as e:
            results.append(
                {
                    "request_index": idx,
                    "request": dump_payload(payload),
                    "error": {
                        "status_code": e.status_code,
                        "detail": e.detail,
                    },
                }
            )
        except Exception as e:
            print(f"❌ ERROR at index {idx}: {e}")
            results.append(
                {
                    "request_index": idx,
                    "request": dump_payload(payload),
                    "error": {
                        "status_code": 500,
                        "detail": str(e),
                    },
                }
            )

    return results


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("api.main:app", host="0.0.0.0", port=port, reload=True)