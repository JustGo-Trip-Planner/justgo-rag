# prompt/builder.py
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
    docs = [
        doc for doc in get_all_documents_cached()
        if sanitize_folder_name(doc.metadata.get("province", "")) == safe_name
    ]

    if not docs:
        raise ValueError(f"❌ ไม่พบข้อมูลในจังหวัด: {province_th}")

    embeddings = get_embedding_model()
    vector_store = FAISS.from_documents(docs, embeddings)
    save_vector_store(vector_store, safe_name)
    print(f"✅ สร้าง vector store ใหม่ของ {province_th} เรียบร้อยแล้ว")
    return vector_store

def build_itinerary(
    province: str,
    start_date: str,
    end_date: str,
    themes: list,
    activities: list,
    budget: float,
    num_plans: int = 2,
    seed: int | None = None,   # ✅ เพิ่ม seed
):
    if seed is not None:
        try:
            random.seed(int(seed))
        except Exception:
            pass

    plans = []
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    total_days = (end - start).days + 1

    all_places = get_places_for_province(province, themes, activities)

    for plan_index in range(num_plans):
        # เลือกโรงแรมแนะนำ
        hotels = all_places.get("hotels", [])
        selected_hotels = random.sample(hotels, min(3, len(hotels))) if hotels else []
        formatted_hotels = []
        for hotel in selected_hotels:
            formatted_hotels.append({
                "name": hotel.get("place_name", ""),
                "type": hotel.get("category_description", "โรงแรม"),
                "stars": hotel.get("stars", 3),
                "price_per_night": hotel.get("price", 1000),
                "rating": hotel.get("rating", 4.0),
                "address": hotel.get("address", "N/A"),
                "lat": hotel.get("latitude"),
                "lng": hotel.get("longitude"),
                "image": hotel.get("thumbnail_url", "")
            })

        # สร้างกิจกรรมรายวัน
        daily_itinerary = []
        daily_budget_list = []
        route_description = {}

        total_expense = {
            "transportation": 0,
            "accommodation": 0,
            "food": 0,
            "others": 0
        }

        attractions = all_places.get("attractions", [])

        for i in range(total_days):
            current_date = (start + timedelta(days=i)).strftime("%Y-%m-%d")

            k = min(4, len(attractions))
            if k == 0:
                raise ValueError(f"❌ ไม่พบสถานที่ท่องเที่ยวในจังหวัด: {province}")

            day_places = random.sample(attractions, k=k)
            time_slots = ["09:00", "12:00", "14:00", "18:00"]
            activities_per_day = []

            for j, place in enumerate(day_places):
                activities_per_day.append({
                    "time": time_slots[j] if j < len(time_slots) else "10:00",
                    "place_name": place.get("place_name", ""),
                    "category": place.get("category_description", "location"),
                    "rating": place.get("rating", 4.5),
                    "entry_fee": {
                        "thai": place.get("price_thai", 0),
                        "foreigner": place.get("price_foreigner", 0)
                    },
                    "open_time": place.get("open_time", "08:00"),
                    "close_time": place.get("close_time", "17:00"),
                    "activity": random.choice(activities) if activities else "เดินเที่ยว",
                    "lat": place.get("latitude"),
                    "lng": place.get("longitude"),
                    "image": place.get("thumbnail_url", "")
                })

            # คำนวณ budget รายวัน
            first_hotel_price = formatted_hotels[0]["price_per_night"] if formatted_hotels else 0
            daily_budget = {
                "date": current_date,
                "transportation": 200,
                "accommodation": first_hotel_price if i < total_days - 1 else 0,
                "food": 600 if i < total_days - 1 else 400,
                "others": 150 if i < total_days - 1 else 100
            }
            # ✅ แก้ total ไม่ให้รวม string date
            daily_budget["total"] = (
                daily_budget["transportation"]
                + daily_budget["accommodation"]
                + daily_budget["food"]
                + daily_budget["others"]
            )
            daily_budget_list.append(daily_budget)

            route_description[current_date] = f"วันที่ {i+1} ไปยัง: " + ", ".join([p.get("place_name","") for p in day_places])

            total_expense["transportation"] += daily_budget["transportation"]
            total_expense["accommodation"] += daily_budget["accommodation"]
            total_expense["food"] += daily_budget["food"]
            total_expense["others"] += daily_budget["others"]

            daily_itinerary.append({
                "date": current_date,
                "activities": activities_per_day
            })

        plan_data = {
            "trip_title": f"ทริป{province}กับกลุ่มเพื่อน #{plan_index + 1}",
            "start_date": start_date,
            "end_date": end_date,
            "total_budget": sum(total_expense.values()),
            "total_places": total_days * 4,
            "recommended_hotels": formatted_hotels,
            "daily_itinerary": daily_itinerary,
            "daily_budget": daily_budget_list,
            "total_expense_breakdown": {
                **total_expense,
                "total": sum(total_expense.values())
            },
            "route_description": route_description
        }

        plans.append(plan_data)

    return plans

def build_prompt(user_input: dict) -> str:
    start = user_input["start_date"].strftime("%Y-%m-%d")
    end = user_input["end_date"].strftime("%Y-%m-%d")
    days = (user_input["end_date"] - user_input["start_date"]).days + 1
    province = user_input["preferred_province"]

    # ✅ เพิ่ม “ไปกับใคร” + “จำนวนคน”
    travel_with = user_input.get("travel_with") or user_input.get("group_type") or "ไม่ระบุ"
    num_people = user_input.get("num_people") or 1

    group = user_input.get("group_type")
    themes = ", ".join(user_input["interests"])
    activities = ", ".join(user_input["activities"])
    budget = user_input["budget_amount"]
    budget_type = user_input["budget_type"]
    num_plans = user_input.get("num_plans", 2)

    return f"""
คุณคือผู้ช่วยวางแผนท่องเที่ยวประเทศไทย (Trip Planner)

ข้อกำหนดสำคัญ:
- ให้ใช้ “เฉพาะสถานที่ โรงแรม และร้านอาหารใน context” เท่านั้น
- ห้ามแต่งเพิ่ม ห้ามสมมุติชื่อใหม่ที่ไม่มีอยู่จริง
- ห้ามตอบข้อความอธิบายใดๆ ให้ตอบ **เฉพาะ JSON array** เท่านั้น

ข้อมูลทริป:
- ไปเที่ยวกับ: {travel_with}
- จำนวนคน: {num_people} คน

สร้าง {num_plans} แผนท่องเที่ยวในจังหวัด {province}
ระหว่างวันที่ {start} ถึง {end} ({days} วัน {days - 1} คืน)
กลุ่มเป้าหมาย: {group}
ธีม: {themes}
กิจกรรม: {activities}
งบประมาณ: {budget} บาททั้งทริป ({budget_type})
แผนแต่ละวันต้องมีสถานที่อย่างน้อย 4 แห่ง พร้อมระบุเวลา เช่น 09:00, 12:00, 14:00

รูปแบบที่ต้องการ:
[ {{
  "trip_title": "...",
  "start_date": "{start}",
  "end_date": "{end}",
  "total_budget": ...,
  "total_places": ...,
  "recommended_hotels": [
    {{
      "name": "...",
      "type": "...",
      "stars": ...,
      "price_per_night": ...,
      "rating": ...,
      "address": "...",
      "lat": ...,
      "lng": ...,
      "image": "..."
    }}
  ],
  "daily_itinerary": [
    {{
      "date": "YYYY-MM-DD",
      "activities": [
        {{
          "time": "HH:MM",
          "place_name": "...",
          "category": "...",
          "rating": ...,
          "entry_fee": {{ "thai": ..., "foreigner": ... }},
          "open_time": "...",
          "close_time": "...",
          "activity": "...",
          "lat": ...,
          "lng": ...,
          "image": "..."
        }}
      ]
    }}
  ],
  "daily_budget": [
    {{
      "date": "YYYY-MM-DD",
      "transportation": ...,
      "accommodation": ...,
      "food": ...,
      "others": ...,
      "total": ...
    }}
  ],
  "total_expense_breakdown": {{
    "transportation": ...,
    "accommodation": ...,
    "food": ...,
    "others": ...,
    "total": ...
  }},
  "route_description": {{
    "YYYY-MM-DD": "คำอธิบายเส้นทาง...."
  }}
}} ]
"""
