# api/main.py
from dotenv import load_dotenv
import os
import sys
import json
import re
import redis
import hashlib
import math
from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, List

# =========================
# 0) Load env + Fix HF cache path (avoid D:\ on Windows)
# =========================
load_dotenv()

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(PROJECT_ROOT)

HF_HOME = os.path.join(PROJECT_ROOT, ".hf")
os.environ.setdefault("HF_HOME", HF_HOME)
os.environ.setdefault("HUGGINGFACE_HUB_CACHE", os.path.join(HF_HOME, "hub"))
os.environ.setdefault("TRANSFORMERS_CACHE", os.path.join(HF_HOME, "transformers"))
os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", os.path.join(HF_HOME, "sentence-transformers"))

os.makedirs(os.environ["HF_HOME"], exist_ok=True)
os.makedirs(os.environ["HUGGINGFACE_HUB_CACHE"], exist_ok=True)
os.makedirs(os.environ["TRANSFORMERS_CACHE"], exist_ok=True)
os.makedirs(os.environ["SENTENCE_TRANSFORMERS_HOME"], exist_ok=True)

# =========================
# 1) Imports (after env is set)
# =========================
from prompt.builder import build_prompt, build_itinerary
from service.places import enrich_places_to_ui, apply_enrichment_to_trip
from typhoon import call_typhoon_api
from rag.retriever import load_vector_store

# =========================
# 2) App setup
# =========================
r = redis.Redis(host="localhost", port=6379, db=0)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

print("✅ FastAPI app initialized.")


# =========================
# Utils
# =========================
def _parse_date(v: Any):
    if isinstance(v, datetime):
        return v.date()
    if hasattr(v, "strftime"):  # date
        return v
    return datetime.strptime(v, "%Y-%m-%d").date()


def _safe_int(v: Any, default: int) -> int:
    try:
        return int(v)
    except Exception:
        return default


def _safe_float(v: Any, default: float) -> float:
    try:
        return float(v)
    except Exception:
        return default


def clean_json_numbers(obj: Any) -> Any:
    """แปลง NaN/Infinity/-Infinity -> None เพื่อให้ JSON serialize ได้"""
    if isinstance(obj, dict):
        return {k: clean_json_numbers(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [clean_json_numbers(v) for v in obj]
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return obj
    return obj


def fill_daily_budget_for_plan(plan: Dict[str, Any]) -> Dict[str, Any]:
    """เติม daily_budget/total_expense_breakdown/total_budget กัน null"""
    start_date = plan.get("start_date")
    end_date = plan.get("end_date")
    if not start_date or not end_date:
        return plan

    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    total_days = (end - start).days + 1

    hotels = plan.get("recommended_hotels") or []
    hotel_price = 0
    if hotels and isinstance(hotels[0], dict):
        hotel_price = _safe_float(hotels[0].get("price_per_night", 0), 0)

    new_daily_budget: List[Dict[str, Any]] = []
    total_expense = {"transportation": 0, "accommodation": 0, "food": 0, "others": 0}

    for i in range(total_days):
        d = (start + timedelta(days=i)).strftime("%Y-%m-%d")
        transportation = 200
        accommodation = hotel_price if i < total_days - 1 else 0
        food = 600 if i < total_days - 1 else 400
        others = 150 if i < total_days - 1 else 100
        total = transportation + accommodation + food + others

        new_daily_budget.append(
            {
                "date": d,
                "transportation": transportation,
                "accommodation": accommodation,
                "food": food,
                "others": others,
                "total": total,
            }
        )

        total_expense["transportation"] += transportation
        total_expense["accommodation"] += accommodation
        total_expense["food"] += food
        total_expense["others"] += others

    plan["daily_budget"] = new_daily_budget
    plan["total_expense_breakdown"] = {**total_expense, "total": sum(total_expense.values())}
    plan["total_budget"] = plan["total_expense_breakdown"]["total"]
    return plan


# =========================
# Route
# =========================
@app.post("/api/plan/generate")
def generate_plan(payload: Dict[str, Any]):
    try:
        province = payload.get("province")
        if not province:
            raise HTTPException(status_code=422, detail="province is required")

        # ✅ รีใหม่: ข้าม cache
        force_refresh = bool(payload.get("force_refresh", False))

        # ✅ รีใหม่แบบคุมได้: seed (เปลี่ยน seed = เปลี่ยนผล)
        seed = payload.get("seed", None)

        start_date = _parse_date(payload.get("start_date"))
        end_date = _parse_date(payload.get("end_date"))

        themes = payload.get("themes", [])
        interests = payload.get("interests", themes)
        activities = payload.get("activities", [])

        budget = payload.get("budget", None)
        budget_amount = payload.get("budget_amount", budget)
        budget_amount = _safe_float(budget_amount, 0)

        num_plans = _safe_int(payload.get("num_plans", 1), 1)

        travel_with = payload.get("travel_with") or payload.get("group_type") or "ไม่ระบุ"
        num_people = _safe_int(payload.get("num_people", 1), 1)
        budget_type = payload.get("budget_type") or "ทั้งทริป"

        user_input = {
            "start_date": start_date,
            "end_date": end_date,
            "preferred_province": province,
            "group_type": travel_with,
            "interests": interests or [],
            "activities": activities or [],
            "budget_type": budget_type,
            "budget_amount": budget_amount,
            "num_plans": num_plans,
            "travel_with": travel_with,
            "num_people": num_people,
            "seed": seed,  # ✅ ทำให้ hash เปลี่ยนตาม seed
        }

        cache_key = hashlib.sha256(
            json.dumps(user_input, sort_keys=True, default=str).encode()
        ).hexdigest()
        redis_key = f"trip_result:{cache_key}"

        # ===== cache =====
        cached = None
        try:
            cached = r.get(redis_key)
        except Exception:
            cached = None

        if cached and not force_refresh:
            print("⚡ ใช้ผลลัพธ์จาก Redis Cache")
            return json.loads(cached)

        # ===== vector store =====
        vector_store = load_vector_store(province)

        query = province + " " + " ".join(user_input["interests"]) + " " + " ".join(user_input["activities"])
        docs = vector_store.similarity_search(query, k=15)
        context_text = "\n\n".join(doc.page_content for doc in docs)

        full_prompt = f"""
คุณคือผู้ช่วยวางแผนท่องเที่ยวประเทศไทย (Trip Planner)
ห้ามแต่งชื่อใหม่ ห้ามอ้างอิงสถานที่นอก context

Context (ใช้ได้เท่านี้เท่านั้น):
{context_text}

---

{build_prompt(user_input)}
""".strip()

        # ===== call typhoon (fallback if fail) =====
        try:
            raw_result = call_typhoon_api(full_prompt)

            cleaned = re.sub(r"^```(?:json)?|```$", "", raw_result.strip(), flags=re.MULTILINE)
            match = re.search(r"(\[[\s\S]*\])", cleaned)
            if not match:
                raise RuntimeError("Typhoon returned no valid JSON array")

            json_text = match.group(1).strip()

            try:
                plans = json.loads(json_text)
            except Exception:
                import json5
                plans = json5.loads(json_text)

            if not isinstance(plans, list):
                plans = [plans]

        except Exception as e:
            print("⚠️ Typhoon failed, fallback to build_itinerary():", e)
            plans = build_itinerary(
                province=province,
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
                themes=interests or [],
                activities=activities or [],
                budget=budget_amount,
                num_plans=num_plans,
                seed=seed,  # ✅ ส่ง seed เข้า build_itinerary
            )

        # ===== enrich + budget fill =====
        result_json = {"plans": plans}
        enriched_places = enrich_places_to_ui(result_json)
        final_trip_data = apply_enrichment_to_trip(result_json, enriched_places)

        if isinstance(final_trip_data, dict) and isinstance(final_trip_data.get("plans"), list):
            final_trip_data["plans"] = [fill_daily_budget_for_plan(p) for p in final_trip_data["plans"]]

        # ✅ สำคัญ: ล้าง NaN/Inf ก่อน serialize/return
        final_trip_data = clean_json_numbers(final_trip_data)

        # cache
        try:
            r.setex(redis_key, timedelta(days=1), json.dumps(final_trip_data, ensure_ascii=False))
        except Exception:
            pass

        return final_trip_data

    except HTTPException:
        raise
    except Exception as e:
        print("❌ ERROR:", e)
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
