from dotenv import load_dotenv
import os
import sys
import json
import re
import redis
import hashlib
from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any

load_dotenv()

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(PROJECT_ROOT)

from prompt.builder import build_prompt  # ยังใช้ structure JSON
from service.places import enrich_places_to_ui, apply_enrichment_to_trip
from typhoon import call_typhoon_api
from rag.retriever import load_vector_store
from rag.utils import sanitize_folder_name

r = redis.Redis(host="localhost", port=6379, db=0)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

print("✅ FastAPI app initialized.")

@app.post("/api/plan/generate")
def generate_plan(payload: Dict[str, Any]):
    try:
        province = payload.get("province")

        start_date = (
            payload["start_date"]
            if isinstance(payload["start_date"], datetime)
            else datetime.strptime(payload["start_date"], "%Y-%m-%d").date()
        )
        end_date = (
            payload["end_date"]
            if isinstance(payload["end_date"], datetime)
            else datetime.strptime(payload["end_date"], "%Y-%m-%d").date()
        )

        user_input = {
            "start_date": start_date,
            "end_date": end_date,
            "group_type": payload.get("group_type"),
            "interests": payload.get("interests", []),
            "activities": payload.get("activities", []),
            "budget_type": payload.get("budget_type"),
            "budget_amount": payload.get("budget_amount"),
            "num_plans": payload.get("num_plans", 1),
            "preferred_province": province,
        }

        cache_key = hashlib.sha256(json.dumps(user_input, sort_keys=True, default=str).encode()).hexdigest()
        redis_key = f"trip_result:{cache_key}"

        if cached := r.get(redis_key):
            print("⚡ ใช้ผลลัพธ์จาก Redis Cache")
            return json.loads(cached)

        # ✅ โหลด vector store
        vector_store = load_vector_store(province)
        if not vector_store:
            raise HTTPException(status_code=404, detail=f"ไม่พบข้อมูลเวกเตอร์ของจังหวัด {province}")

        # ✅ RAG: similarity search
        query = province + " " + " ".join(user_input["interests"]) + " " + " ".join(user_input["activities"])
        print(f"🔍 FAISS Query: {query}")

        docs = vector_store.similarity_search(query, k=15)
        print(f"📚 ดึง context ทั้งหมด {len(docs)} รายการ")
        for i, doc in enumerate(docs):
            print(f"[Doc {i+1}] {doc.page_content}")

        context_text = "\n\n".join(doc.page_content for doc in docs)

        # ✅ รวม context + JSON instruction
        full_prompt = f"""
คุณคือผู้ช่วยวางแผนท่องเที่ยวประเทศไทย (Trip Planner)
ห้ามแต่งชื่อใหม่ ห้ามอ้างอิงสถานที่นอก context

Context (ใช้ได้เท่านี้เท่านั้น):
{context_text}

---

{build_prompt(user_input)}
""".strip()

        print("🧠 Full Prompt ส่ง Typhoon:")
        print(full_prompt[:1500] + "...")  # ตัด log

        # ✅ เรียก Typhoon
        raw_result = call_typhoon_api(full_prompt)

        cleaned = re.sub(r"^```(?:json)?|```$", "", raw_result.strip(), flags=re.MULTILINE)
        match = re.search(r"(\[[\s\S]*\])", cleaned)
        if not match:
            raise HTTPException(status_code=500, detail="ไม่พบ JSON ที่สมบูรณ์จาก Typhoon API")
        json_text = match.group(1).strip()

        try:
            plans = json.loads(json_text)
        except Exception:
            import json5
            plans = json5.loads(json_text)

        if not isinstance(plans, list):
            plans = [plans]

        result_json = {"plans": plans}

        print("📍 เริ่ม enrich ข้อมูลสถานที่...")
        enriched_places = enrich_places_to_ui(result_json)
        final_trip_data = apply_enrichment_to_trip(result_json, enriched_places)

        r.setex(redis_key, timedelta(days=1), json.dumps(final_trip_data, default=str))
        return final_trip_data

    except Exception as e:
        print("❌ ERROR:", e)
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
