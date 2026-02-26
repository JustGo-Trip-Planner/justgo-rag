from dotenv import load_dotenv
import os
import sys
import json
import re
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any
import json5

load_dotenv()

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(PROJECT_ROOT)

from prompt.builder import build_prompt
from api.typhoon import call_typhoon_api
from service.places import enrich_trip_from_csv

app = FastAPI(title="JustGo Travel API (Strict Mode)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/plan/generate")
def generate_plan(payload: Dict[str, Any]):
    try:
        province = payload.get("province")
        budget_amount = payload.get("budget_amount")

        start_date = datetime.strptime(payload["start_date"], "%Y-%m-%d").date()
        end_date = datetime.strptime(payload["end_date"], "%Y-%m-%d").date()

        user_input = {
            "start_date": start_date,
            "end_date": end_date,
            "group_type": payload.get("group_type"),
            "budget_amount": budget_amount,
            "budget_type": payload.get("budget_type"),
            "num_plans": payload.get("num_plans", 1),
            "preferred_province": province,
        }

        full_prompt = build_prompt(user_input)
        raw_result = call_typhoon_api(full_prompt)

        cleaned = re.sub(r"^```(?:json)?|```$", "", raw_result.strip())
        match = re.search(r"(\[\s*\{[\s\S]*\}\s*\])", cleaned)

        if not match:
            raise HTTPException(status_code=500, detail="Invalid JSON")

        plans = json.loads(match.group(1))
        if not isinstance(plans, list):
            plans = [plans]

        result_json = {"plans": plans}

        # Enrich lat/lng
        result_json = enrich_trip_from_csv(result_json, province)

        # 🔥 STRICT FORMAT CONTROL
        for plan in result_json["plans"]:

            # จำกัดโรงแรม 1 แห่ง
            if isinstance(plan.get("recommended_hotels"), list):
                plan["recommended_hotels"] = plan["recommended_hotels"][:1]
            else:
                plan["recommended_hotels"] = []

            # จำกัด total_places
            total_places = 0
            for day in plan.get("daily_itinerary", []):
                total_places += len(day.get("activities", []))

            plan["total_places"] = total_places

            # 🔥 Recalculate Budget
            total_transport = 0
            total_accommodation = 0
            total_food = 0
            total_others = 0

            for day in plan.get("daily_budget", []):
                total_transport += day.get("transportation", 0) or 0
                total_accommodation += day.get("accommodation", 0) or 0
                total_food += day.get("food", 0) or 0
                total_others += day.get("others", 0) or 0

            real_total = total_transport + total_accommodation + total_food + total_others

            # บังคับงบให้ตรง
            plan["total_expense_breakdown"] = {
                "transportation": total_transport,
                "accommodation": total_accommodation,
                "food": total_food,
                "others": total_others,
                "total": budget_amount
            }

            plan["total_budget"] = budget_amount

        return result_json

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))