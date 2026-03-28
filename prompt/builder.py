# prompt/builder.py
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any


def build_prompt(user_input: Dict[str, Any]) -> str:
    province = user_input.get("preferred_province", "")
    start_date = str(user_input.get("start_date"))
    end_date = str(user_input.get("end_date"))
    group_type = user_input.get("group_type") or ""
    travel_with = user_input.get("travel_with") or ""
    num_people = user_input.get("num_people") or 1
    interests = user_input.get("interests", []) or []
    activities = user_input.get("activities", []) or []
    budget_type = user_input.get("budget_type") or "per_person"
    budget_amount = user_input.get("budget_amount") or 0
    num_plans = int(user_input.get("num_plans", 1) or 1)

    return f"""
คุณคือผู้ช่วยวางแผนท่องเที่ยวประเทศไทย

งานของคุณ:
- สร้างแผนท่องเที่ยวในจังหวัดที่ผู้ใช้ระบุเท่านั้น
- ตอบกลับเป็น JSON array เท่านั้น
- ห้ามมีข้อความอธิบายก่อนหรือหลัง JSON
- ห้ามใส่ markdown
- ห้ามใส่ ```json
- ห้ามสร้าง key เกินจาก schema ที่กำหนด
- ห้ามใส่ค่า null
- ห้ามอ้างอิงจังหวัดอื่น
- ถ้าไม่แน่ใจชื่อสถานที่ ให้เลือกสถานที่ท่องเที่ยวที่มีความเป็นไปได้สูงในจังหวัดนั้น
- แผนต้องสมเหตุสมผลตามวัน เวลา งบประมาณ และความสนใจของผู้ใช้

ข้อมูลผู้ใช้:
- จังหวัด: {province}
- วันเริ่ม: {start_date}
- วันสิ้นสุด: {end_date}
- ประเภทกลุ่ม: {group_type}
- เดินทางกับ: {travel_with}
- จำนวนคน: {num_people}
- ความสนใจ: {json.dumps(interests, ensure_ascii=False)}
- กิจกรรม: {json.dumps(activities, ensure_ascii=False)}
- ประเภทงบ: {budget_type}
- งบประมาณ: {budget_amount}
- จำนวนแผนที่ต้องการ: {num_plans}

ข้อกำหนดแผน:
- ต้องสร้างทั้งหมด {num_plans} แผน
- แต่ละแผนต้องเป็น object ภายใน JSON array
- ใช้วันที่ตามที่ผู้ใช้ระบุ
- กำหนดกิจกรรมรายวันให้สัมพันธ์กับความสนใจและกิจกรรมที่เลือก
- เวลาต้องเรียงตามลำดับจริงใน 1 วัน
- งบรวมต้องไม่เกินงบที่ผู้ใช้ให้มาแบบเกินจริง
- ถ้าเป็นงบประหยัด ให้เลือกตัวเลือกประหยัด
- ถ้าเป็นงบปานกลาง ให้เลือกตัวเลือกสมดุล
- ถ้าเป็นงบหรูหรา ให้เลือกตัวเลือกคุณภาพสูงขึ้น
- จำนวนสถานที่ต่อวันควรอยู่ประมาณ 4-6 จุด
- โรงแรมแนะนำอย่างน้อย 2 แห่งต่อแผน

ให้ตอบตาม schema นี้เท่านั้น:

[
  {{
    "trip_title": "string",
    "start_date": "YYYY-MM-DD",
    "end_date": "YYYY-MM-DD",
    "total_budget": 0,
    "total_places": 0,
    "recommended_hotels": [
      {{
        "name": "string",
        "type": "string",
        "stars": 0,
        "price_per_night": 0,
        "rating": 0,
        "address": "string",
        "lat": 0,
        "lng": 0,
        "image": "string"
      }}
    ],
    "daily_itinerary": [
      {{
        "date": "YYYY-MM-DD",
        "activities": [
          {{
            "time": "HH:MM",
            "place_name": "string",
            "category": "string",
            "rating": 0,
            "entry_fee": {{
              "thai": 0,
              "foreigner": 0
            }},
            "open_time": "HH:MM",
            "close_time": "HH:MM",
            "activity": "string",
            "lat": 0,
            "lng": 0,
            "image": "string"
          }}
        ]
      }}
    ],
    "daily_budget": [
      {{
        "date": "YYYY-MM-DD",
        "transportation": 0,
        "accommodation": 0,
        "food": 0,
        "others": 0,
        "total": 0
      }}
    ],
    "total_expense_breakdown": {{
      "transportation": 0,
      "accommodation": 0,
      "food": 0,
      "others": 0,
      "total": 0
    }},
    "route_description": [
      {{
        "date": "YYYY-MM-DD",
        "description": "string"
      }}
    ]
  }}
]

ตอบเป็น JSON array อย่างเดียวเท่านั้น
""".strip()


def build_itinerary(
    province: str,
    start_date: str,
    end_date: str,
    themes: List[str],
    activities: List[str],
    budget: float,
    num_plans: int = 1,
):
    """
    fallback แบบง่าย กรณี LLM ใช้งานไม่ได้
    """
    start = datetime.strptime(start_date, "%Y-%m-%d").date()
    end = datetime.strptime(end_date, "%Y-%m-%d").date()
    total_days = (end - start).days + 1

    if total_days <= 0:
        total_days = 1

    plans = []

    for plan_index in range(num_plans):
        daily_itinerary = []
        daily_budget = []
        route_description = []

        total_transport = 0
        total_accommodation = 0
        total_food = 0
        total_others = 0

        for i in range(total_days):
            current_date = start + timedelta(days=i)

            day_transport = 300
            day_accommodation = 800 if i < total_days - 1 else 0
            day_food = 500
            day_others = 200
            day_total = day_transport + day_accommodation + day_food + day_others

            total_transport += day_transport
            total_accommodation += day_accommodation
            total_food += day_food
            total_others += day_others

            daily_itinerary.append({
                "date": str(current_date),
                "activities": [
                    {
                        "time": "09:00",
                        "place_name": f"จุดท่องเที่ยวเด่นใน{province} 1",
                        "category": themes[0] if themes else "ท่องเที่ยว",
                        "rating": 4.2,
                        "entry_fee": {"thai": 0, "foreigner": 0},
                        "open_time": "08:00",
                        "close_time": "18:00",
                        "activity": activities[0] if activities else "เที่ยวชม",
                        "lat": 0,
                        "lng": 0,
                        "image": ""
                    },
                    {
                        "time": "12:00",
                        "place_name": f"ร้านอาหารแนะนำใน{province}",
                        "category": "อาหาร",
                        "rating": 4.3,
                        "entry_fee": {"thai": 0, "foreigner": 0},
                        "open_time": "10:00",
                        "close_time": "21:00",
                        "activity": "รับประทานอาหาร",
                        "lat": 0,
                        "lng": 0,
                        "image": ""
                    },
                    {
                        "time": "14:00",
                        "place_name": f"จุดท่องเที่ยวเด่นใน{province} 2",
                        "category": themes[1] if len(themes) > 1 else (themes[0] if themes else "ท่องเที่ยว"),
                        "rating": 4.1,
                        "entry_fee": {"thai": 50, "foreigner": 100},
                        "open_time": "08:00",
                        "close_time": "17:00",
                        "activity": activities[1] if len(activities) > 1 else (activities[0] if activities else "พักผ่อน"),
                        "lat": 0,
                        "lng": 0,
                        "image": ""
                    },
                    {
                        "time": "17:30",
                        "place_name": f"จุดชมวิวใน{province}",
                        "category": "จุดชมวิว",
                        "rating": 4.4,
                        "entry_fee": {"thai": 0, "foreigner": 0},
                        "open_time": "06:00",
                        "close_time": "19:00",
                        "activity": "ชมวิวและถ่ายภาพ",
                        "lat": 0,
                        "lng": 0,
                        "image": ""
                    }
                ]
            })

            daily_budget.append({
                "date": str(current_date),
                "transportation": day_transport,
                "accommodation": day_accommodation,
                "food": day_food,
                "others": day_others,
                "total": day_total
            })

            route_description.append({
                "date": str(current_date),
                "description": f"เริ่มเที่ยวในจังหวัด{province} ตามลำดับสถานที่ที่เดินทางสะดวกและเหมาะกับธีม {', '.join(themes) if themes else 'ท่องเที่ยวทั่วไป'}"
            })

        total_budget = total_transport + total_accommodation + total_food + total_others

        plans.append({
            "trip_title": f"แผนเที่ยว{province} แบบที่ {plan_index + 1}",
            "start_date": start_date,
            "end_date": end_date,
            "total_budget": total_budget,
            "total_places": total_days * 4,
            "recommended_hotels": [
                {
                    "name": f"โรงแรมแนะนำใน{province} 1",
                    "type": "hotel",
                    "stars": 3,
                    "price_per_night": 900,
                    "rating": 4.2,
                    "address": f"อำเภอเมือง {province}",
                    "lat": 0,
                    "lng": 0,
                    "image": ""
                },
                {
                    "name": f"โรงแรมแนะนำใน{province} 2",
                    "type": "resort",
                    "stars": 4,
                    "price_per_night": 1400,
                    "rating": 4.4,
                    "address": f"อำเภอท่องเที่ยว {province}",
                    "lat": 0,
                    "lng": 0,
                    "image": ""
                }
            ],
            "daily_itinerary": daily_itinerary,
            "daily_budget": daily_budget,
            "total_expense_breakdown": {
                "transportation": total_transport,
                "accommodation": total_accommodation,
                "food": total_food,
                "others": total_others,
                "total": total_budget
            },
            "route_description": route_description
        })

    return plans