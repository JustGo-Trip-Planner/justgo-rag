import os
from collections import defaultdict
from langchain_community.vectorstores import FAISS
from tqdm import tqdm
import torch, gc
import random
from datetime import timedelta, datetime

from rag.loader import load_csv_documents
from rag.embedder import get_embedding_model
from service.places import get_places_for_province
from rag.retriever import save_vector_store, load_vector_store, vector_store_exists
from rag.utils import sanitize_folder_name
from functools import lru_cache

@lru_cache()
def get_all_documents_cached():
    return load_csv_documents()

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
VECTOR_STORE_DIR = os.path.join(PROJECT_ROOT, "embedding")

def get_all_provinces(documents):
    return sorted(
        set(doc.metadata.get("province") for doc in documents if doc.metadata.get("province"))
    )


def build_all_vector_stores():
    all_documents = load_csv_documents()
    docs_by_province = defaultdict(list)

    for doc in all_documents:
        province = doc.metadata.get("province", "").strip()
        if province:
            docs_by_province[province].append(doc)

    print(f"📊 พบทั้งหมด {len(docs_by_province)} จังหวัดใน dataset")

    for province, docs in tqdm(docs_by_province.items(), desc="📦 สร้าง vector store"):
        try:
            safe_name = sanitize_folder_name(province)
            if vector_store_exists(safe_name):
                print(f"✅ ข้าม {province} (มีอยู่แล้ว)")
                continue

            embeddings = get_embedding_model()
            vector_store = FAISS.from_documents(docs, embeddings)
            save_vector_store(vector_store, province)
            print(f"✅ สร้าง index ให้ {province}")

        except Exception as e:
            print(f"❌ เกิดข้อผิดพลาดกับ {province}: {e}")

        del vector_store
        del docs
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


def build_vector_store(province_th: str):
    safe_name = sanitize_folder_name(province_th)
    if vector_store_exists(safe_name):
        print(f"📥 โหลด vector store ของจังหวัด {province_th}")
        return load_vector_store(safe_name)

    print(f"🆕 ยังไม่มี index ของ {province_th} — สร้างใหม่")
    docs = [doc for doc in get_all_documents_cached() if sanitize_folder_name(doc.metadata.get("province", "")) == safe_name]

    if not docs:
        raise ValueError(f"❌ ไม่พบข้อมูลในจังหวัด: {province_th}")

    embeddings = get_embedding_model()
    vector_store = FAISS.from_documents(docs, embeddings)
    save_vector_store(vector_store, safe_name)
    print(f"✅ สร้าง vector store ใหม่ของ {province_th} เรียบร้อยแล้ว")
    return vector_store

def build_itinerary(province: str, start_date: str, end_date: str, themes: list, activities: list, budget: float, num_plans: int = 2, plan_name: str | None = None):
    plans = []
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    total_days = (end - start).days + 1

    all_places = get_places_for_province(province, themes, activities)
    base_plan_name = (plan_name or f"แผน {province}").strip()

    for plan_index in range(num_plans):
        selected_hotel = random.choice(all_places["hotels"]) if all_places["hotels"] else None

        formatted_hotels = []
        if selected_hotel:
            formatted_hotels.append({
                "name": selected_hotel["name"],
                "type": selected_hotel.get("type", "โรงแรม"),
                "stars": selected_hotel.get("stars", 3),
                "price_per_night": selected_hotel.get("price", 1000),
                "rating": selected_hotel.get("rating", 4.0),
                "address": selected_hotel.get("address", "N/A"),
                "lat": selected_hotel["lat"],
                "lng": selected_hotel["lng"],
                "image": selected_hotel.get("image", ""),
                "category": "accommodation",
            })

        daily_itinerary = []
        daily_budget_list = []
        route_description = {}

        total_expense = {
            "transportation": 0,
            "accommodation": 0,
            "food": 0,
            "others": 0
        }

        attraction_pool = all_places["attractions"] or []
        shop_pool = all_places["shops"] or []
        restaurant_pool = all_places["restaurants"] or []

        scenic_pool = attraction_pool + shop_pool

        for i in range(total_days):
            current_date = (start + timedelta(days=i)).strftime("%Y-%m-%d")

            picked_scenic = random.sample(scenic_pool, k=min(3, len(scenic_pool))) if scenic_pool else []
            picked_restaurants = random.sample(restaurant_pool, k=min(2, len(restaurant_pool))) if restaurant_pool else []

            activities_per_day = []

            time_plan = [
                ("08:30", picked_scenic[0] if len(picked_scenic) > 0 else None, "เที่ยวช่วงเช้า"),
                ("12:00", picked_restaurants[0] if len(picked_restaurants) > 0 else None, "พักกลางวัน / รับประทานอาหาร"),
                ("14:00", picked_scenic[1] if len(picked_scenic) > 1 else None, "เที่ยวช่วงบ่าย"),
                ("17:30", picked_scenic[2] if len(picked_scenic) > 2 else None, "เที่ยวช่วงเย็น"),
                ("19:00", picked_restaurants[1] if len(picked_restaurants) > 1 else None, "มื้อค่ำ / ร้านอาหารช่วงหัวค่ำ"),
            ]

            for time_slot, place, activity_label in time_plan:
                if not place:
                    continue

                place_category = str(place.get("category") or place.get("type") or "")

                # กันที่พักหลุดเข้า itinerary
                if is_accommodation_category(place_category) or is_accommodation_category(place.get("name", "")):
                    continue

                # บังคับช่วงเที่ยงและหัวค่ำให้เป็นร้านอาหาร
                if time_slot in ["12:00", "19:00"]:
                    place_category = "restaurant"

                activities_per_day.append({
                    "time": time_slot,
                    "place_name": place["name"],
                    "category": place_category,
                    "rating": place.get("rating", 4.5),
                    "entry_fee": {
                        "thai": place.get("price_thai", 0),
                        "foreigner": place.get("price_foreigner", 0)
                    },
                    "open_time": place.get("open_time", "08:00"),
                    "close_time": place.get("close_time", "22:00" if time_slot in ["12:00", "19:00"] else "18:00"),
                    "activity": activity_label,
                    "lat": place["lat"],
                    "lng": place["lng"],
                    "image": place.get("image", "")
                })

            accommodation_cost = (
                formatted_hotels[0]["price_per_night"]
                if formatted_hotels and i < total_days - 1
                else 0
            )

            daily_budget = {
                "date": current_date,
                "transportation": 250,
                "accommodation": accommodation_cost,
                "food": 600 if i < total_days - 1 else 400,
                "others": 150 if i < total_days - 1 else 100
            }
            daily_budget["total"] = (
                daily_budget["transportation"]
                + daily_budget["accommodation"]
                + daily_budget["food"]
                + daily_budget["others"]
            )
            daily_budget_list.append(daily_budget)

            route_description[current_date] = (
                f"วันที่ {i+1} ไปยัง: " + ", ".join([p["place_name"] for p in activities_per_day])
                if activities_per_day else f"วันที่ {i+1}"
            )

            total_expense["transportation"] += daily_budget["transportation"]
            total_expense["accommodation"] += daily_budget["accommodation"]
            total_expense["food"] += daily_budget["food"]
            total_expense["others"] += daily_budget["others"]

            daily_itinerary.append({
                "date": current_date,
                "activities": activities_per_day
            })

        trip_title = f"{base_plan_name} #{plan_index + 1}" if num_plans > 1 else base_plan_name

        plan_data = {
            "trip_title": trip_title,
            "start_date": start_date,
            "end_date": end_date,
            "total_budget": (
                total_expense["transportation"]
                + total_expense["accommodation"]
                + total_expense["food"]
                + total_expense["others"]
            ),
            "total_places": sum(len(day["activities"]) for day in daily_itinerary),
            "recommended_hotels": formatted_hotels[:1],
            "daily_itinerary": daily_itinerary,
            "daily_budget": daily_budget_list,
            "total_expense_breakdown": {
                **total_expense,
                "total": (
                    total_expense["transportation"]
                    + total_expense["accommodation"]
                    + total_expense["food"]
                    + total_expense["others"]
                )
            },
            "route_description": route_description
        }

        plans.append(plan_data)

    return plans


def build_prompt(context: str, user_input: dict) -> str:
    start = user_input["start_date"].strftime("%Y-%m-%d")
    end = user_input["end_date"].strftime("%Y-%m-%d")
    days = (user_input["end_date"] - user_input["start_date"]).days + 1
    province = user_input["preferred_province"]
    group = user_input.get("group_type") or "-"
    themes = ", ".join(user_input.get("interests", [])) or "-"
    activities = ", ".join(user_input.get("activities", [])) or "-"
    budget = user_input.get("budget_amount") or 0
    budget_type = user_input.get("budget_type") or "-"
    num_plans = max(1, min(3, int(user_input.get("num_plans", 1))))
    plan_name = (user_input.get("plan_name") or f"แผน {province}").strip()

    return f"""
คุณคือผู้ช่วยวางแผนท่องเที่ยวประเทศไทย

กฎสำคัญมาก:
1. ต้องตอบเป็น JSON ARRAY เท่านั้น ห้ามมี markdown ห้ามมีคำอธิบาย
2. ต้องสร้างทั้งหมด {num_plans} แผนเท่านั้น
3. ใช้เฉพาะสถานที่/โรงแรม/ร้านอาหารที่มีอยู่ใน CONTEXT นี้เท่านั้น
4. ห้ามใช้สถานที่ต่างจังหวัด ต้องอยู่ในจังหวัด {province} เท่านั้น
5. ในแต่ละวันให้จัดเส้นทางแบบสมเหตุสมผล สถานที่ควรอยู่ใกล้กัน
6. ต้องสะท้อนความสนใจและกิจกรรมที่ผู้ใช้เลือกให้ชัดเจน
7. งบประมาณรวมทั้งทริปต้องสมเหตุสมผลกับ budget_type={budget_type} และ budget_amount={budget}
8. แต่ละแผนต้องแตกต่างกันอย่างชัดเจน
9. แต่ละวันต้องมี 5 ช่วงเวลาเท่านั้น ได้แก่ 08:30, 12:00, 14:00, 17:30, 19:00
10. เวลา 12:00 และ 19:00 ต้องเป็นร้านอาหารหรือคาเฟ่เท่านั้น
11. recommended_hotels ต้องมีเพียง 1 แห่งเท่านั้น และต้องเป็นที่พักเท่านั้น
12. ห้ามนำโรงแรมหรือที่พักใด ๆ ไปใส่ใน daily_itinerary.activities
13. daily_itinerary.activities ต้องเป็นสถานที่ท่องเที่ยว ร้านอาหาร ร้านค้า หรือจุดแวะเที่ยวเท่านั้น
14. ช่วง 08:30, 14:00, 17:30 ให้เลือกเป็นสถานที่ท่องเที่ยว ร้านค้า หรือจุดกิจกรรมที่เหมาะสม
15. total_budget ต้องใกล้เคียงงบจริง
16. อย่าใส่ field เกินจาก schema
17. ให้ตั้งค่า trip_title จากชื่อแผนหลักนี้: "{plan_name}"
18. ถ้ามีหลายแผน ให้ต่อท้ายชื่อแผนด้วย #1, #2, #3
19. ถ้ามีแผนเดียว ให้ใช้ชื่อเป็น "{plan_name}"

CONTEXT:
{context}

ข้อมูลผู้ใช้:
- ชื่อแผนหลัก: {plan_name}
- จังหวัด: {province}
- วันที่เริ่ม: {start}
- วันที่สิ้นสุด: {end}
- จำนวนวัน: {days} วัน {days - 1} คืน
- กลุ่มผู้เดินทาง: {group}
- ความสนใจ: {themes}
- กิจกรรม: {activities}
- งบประมาณ: {budget} บาท
- ระดับงบ: {budget_type}

JSON schema ที่ต้องคืน:
[
  {{
    "trip_title": "string",
    "start_date": "{start}",
    "end_date": "{end}",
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
        "image": "string",
        "category": "string"
      }}
    ],
    "daily_itinerary": [
      {{
        "date": "YYYY-MM-DD",
        "activities": [
          {{
            "time": "08:30",
            "place_name": "string",
            "category": "string",
            "rating": 0,
            "entry_fee": {{"thai": 0, "foreigner": 0}},
            "open_time": "string",
            "close_time": "string",
            "activity": "string",
            "lat": 0,
            "lng": 0,
            "image": "string"
          }},
          {{
            "time": "12:00",
            "place_name": "string",
            "category": "restaurant",
            "rating": 0,
            "entry_fee": {{"thai": 0, "foreigner": 0}},
            "open_time": "string",
            "close_time": "string",
            "activity": "พักกลางวัน / รับประทานอาหาร",
            "lat": 0,
            "lng": 0,
            "image": "string"
          }},
          {{
            "time": "14:00",
            "place_name": "string",
            "category": "string",
            "rating": 0,
            "entry_fee": {{"thai": 0, "foreigner": 0}},
            "open_time": "string",
            "close_time": "string",
            "activity": "string",
            "lat": 0,
            "lng": 0,
            "image": "string"
          }},
          {{
            "time": "17:30",
            "place_name": "string",
            "category": "string",
            "rating": 0,
            "entry_fee": {{"thai": 0, "foreigner": 0}},
            "open_time": "string",
            "close_time": "string",
            "activity": "string",
            "lat": 0,
            "lng": 0,
            "image": "string"
          }},
          {{
            "time": "19:00",
            "place_name": "string",
            "category": "restaurant",
            "rating": 0,
            "entry_fee": {{"thai": 0, "foreigner": 0}},
            "open_time": "string",
            "close_time": "string",
            "activity": "มื้อค่ำ / ร้านอาหารช่วงหัวค่ำ",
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
    "route_description": {{
      "YYYY-MM-DD": "string"
    }}
  }}
]
""".strip()