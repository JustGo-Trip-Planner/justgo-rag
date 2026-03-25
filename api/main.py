from dotenv import load_dotenv
import os
import sys
import json
import re
import hashlib
from datetime import datetime, timedelta, date
from typing import Dict, Any

import redis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

from prompt.builder import build_prompt
from service.places import enrich_places_to_ui, apply_enrichment_to_trip
from api.gemini_client import call_gemini_api

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
r = redis.from_url(REDIS_URL, decode_responses=True)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

print("✅ FastAPI app initialized.")


def parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return datetime.strptime(value, "%Y-%m-%d").date()
    raise ValueError(f"รูปแบบวันที่ไม่ถูกต้อง: {value}")


# @app.post("/api/plan/generate")
# def generate_plan(payload: Dict[str, Any]):
#     try:
#         province = payload.get("province")
#         if not province:
#             raise HTTPException(status_code=400, detail="province is required")

#         if "start_date" not in payload or "end_date" not in payload:
#             raise HTTPException(status_code=400, detail="start_date and end_date are required")

#         start_date = parse_date(payload["start_date"])
#         end_date = parse_date(payload["end_date"])

#         if end_date < start_date:
#             raise HTTPException(status_code=400, detail="end_date must be greater than or equal to start_date")

#         user_input = {
#             "start_date": start_date,
#             "end_date": end_date,
#             "group_type": payload.get("group_type", "ทั่วไป"),
#             "interests": payload.get("interests", []),
#             "activities": payload.get("activities", []),
#             "budget_type": payload.get("budget_type", "ปานกลาง"),
#             "budget_amount": payload.get("budget_amount", 3000),
#             "num_plans": payload.get("num_plans", 1),
#             "preferred_province": province,
#         }

#         cache_key = hashlib.sha256(
#             json.dumps(user_input, sort_keys=True, default=str).encode("utf-8")
#         ).hexdigest()
#         redis_key = f"trip_result_gemini:{cache_key}"

#         cached = r.get(redis_key)
#         if cached:
#             print("⚡ ใช้ผลลัพธ์จาก Redis Cache")
#             return json.loads(cached)

#         full_prompt = build_prompt(user_input)

#         print("🧠 Full Prompt ส่ง Gemini:")
#         print(full_prompt[:1500] + "...")

#         raw_result = call_gemini_api(full_prompt)

#         print("📦 Raw result from Gemini:")
#         print(raw_result[:1500] + "...")

#         cleaned = raw_result.strip()
#         cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
#         cleaned = re.sub(r"\s*```$", "", cleaned)

#         match = re.search(r"(\[[\s\S]*\]|\{[\s\S]*\})", cleaned)
#         if not match:
#             raise HTTPException(status_code=500, detail="ไม่พบ JSON ที่สมบูรณ์จาก Gemini API")

#         json_text = match.group(1).strip()

#         try:
#             parsed = json.loads(json_text)
#         except Exception:
#             import json5
#             parsed = json5.loads(json_text)

#         plans = parsed if isinstance(parsed, list) else [parsed]
#         result_json = {"plans": plans}

#         print("📍 เริ่ม enrich ข้อมูลสถานที่...")
#         enriched_places = enrich_places_to_ui(result_json)
#         final_trip_data = apply_enrichment_to_trip(result_json, enriched_places)

#         r.setex(
#             redis_key,
#             timedelta(days=1),
#             json.dumps(final_trip_data, ensure_ascii=False, default=str),
#         )

#         return final_trip_data

#     except HTTPException:
#         raise
#     except Exception as e:
#         print("❌ ERROR:", e)
#         raise HTTPException(status_code=500, detail=str(e))

from typing import Dict, Any, List
from fastapi import HTTPException
from datetime import timedelta
import hashlib
import json
import re

@app.post("/api/plan/generate")
def generate_plan(payloads: List[Dict[str, Any]]):
    results = []

    for index, payload in enumerate(payloads):
        try:
            result = process_single_payload(payload)
            results.append(result)

        except HTTPException as e:
            results.append({
                "index": index,
                "status": "error",
                "detail": e.detail
            })

        except Exception as e:
            print(f"❌ ERROR at index {index}:", e)
            results.append({
                "index": index,
                "status": "error",
                "detail": str(e)
            })

    return results


def process_single_payload(payload: Dict[str, Any]):
    province = payload.get("province")
    if not province:
        raise HTTPException(status_code=400, detail="province is required")

    if "start_date" not in payload or "end_date" not in payload:
        raise HTTPException(status_code=400, detail="start_date and end_date are required")

    start_date = parse_date(payload["start_date"])
    end_date = parse_date(payload["end_date"])

    if end_date < start_date:
        raise HTTPException(status_code=400, detail="end_date must be greater than or equal to start_date")

    user_input = {
        "start_date": start_date,
        "end_date": end_date,
        "group_type": payload.get("group_type", "ทั่วไป"),
        "interests": payload.get("interests", []),
        "activities": payload.get("activities", []),
        "budget_type": payload.get("budget_type", "ปานกลาง"),
        "budget_amount": payload.get("budget_amount", 3000),
        "num_plans": payload.get("num_plans", 1),
        "preferred_province": province,
    }

    cache_key = hashlib.sha256(
        json.dumps(user_input, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    redis_key = f"trip_result_gemini:{cache_key}"

    cached = r.get(redis_key)
    if cached:
        print("⚡ ใช้ผลลัพธ์จาก Redis Cache")
        return json.loads(cached)

    full_prompt = build_prompt(user_input)

    print("🧠 Full Prompt ส่ง Gemini:")
    print(full_prompt[:1500] + "...")

    raw_result = call_gemini_api(full_prompt)

    print("📦 Raw result from Gemini:")
    print(raw_result[:1500] + "...")

    cleaned = raw_result.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    match = re.search(r"(\[[\s\S]*\]|\{[\s\S]*\})", cleaned)
    if not match:
        raise HTTPException(status_code=500, detail="ไม่พบ JSON ที่สมบูรณ์จาก Gemini API")

    json_text = match.group(1).strip()

    try:
        parsed = json.loads(json_text)
    except Exception:
        import json5
        parsed = json5.loads(json_text)

    plans = parsed if isinstance(parsed, list) else [parsed]
    result_json = {"plans": plans}

    print("📍 เริ่ม enrich ข้อมูลสถานที่...")
    enriched_places = enrich_places_to_ui(result_json)
    final_trip_data = apply_enrichment_to_trip(result_json, enriched_places)

    r.setex(
        redis_key,
        timedelta(days=1),
        json.dumps(final_trip_data, ensure_ascii=False, default=str),
    )

    return final_trip_data

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)