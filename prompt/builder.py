# prompt/builder.py
import os
import gc
import json
import random
from collections import defaultdict
from functools import lru_cache
from datetime import datetime, timedelta
from typing import List, Dict, Any

import torch
from tqdm import tqdm
from langchain_community.vectorstores import FAISS

from rag.loader import load_all_documents
from rag.embedder import get_embedding_model
from rag.retriever import save_vector_store, load_vector_store, vector_store_exists
from rag.utils import sanitize_folder_name


@lru_cache()
def get_all_documents_cached():
    # ✅ PDF-only (loader.py ต้อง return pdf docs อย่างเดียว)
    return load_all_documents()


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
VECTOR_STORE_DIR = os.path.join(PROJECT_ROOT, "embedding")


# -------------------------
# Vector store builders (PDF-only)
# -------------------------
def build_all_vector_stores():
    all_documents = get_all_documents_cached()

    docs_by_province = defaultdict(list)
    for doc in all_documents:
        province = (doc.metadata.get("province") or "").strip()
        if province:
            docs_by_province[sanitize_folder_name(province)].append(doc)

    print(f"📊 พบทั้งหมด {len(docs_by_province)} จังหวัด (จาก PDF เท่านั้น)")

    for safe_prov, docs in tqdm(docs_by_province.items(), desc="📦 สร้าง vector store (PDF-only)"):
        try:
            if vector_store_exists(safe_prov):
                print(f"✅ ข้าม {safe_prov} (มีอยู่แล้ว)")
                continue

            embeddings = get_embedding_model()
            vs = FAISS.from_documents(docs, embeddings)
            save_vector_store(vs, safe_prov)
            print(f"✅ สร้าง index ให้ {safe_prov} (docs={len(docs)})")

        except Exception as e:
            print(f"❌ Error {safe_prov}: {e}")

        try:
            del vs
        except Exception:
            pass
        del docs
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


def build_vector_store(province: str):
    safe_prov = sanitize_folder_name(province)

    if vector_store_exists(safe_prov):
        print(f"📥 โหลด vector store ของจังหวัด {province} -> {safe_prov}")
        return load_vector_store(safe_prov)

    print(f"🆕 ยังไม่มี index ของ {province} -> {safe_prov} (สร้างใหม่จาก PDF)")
    docs = [
        d for d in get_all_documents_cached()
        if sanitize_folder_name(d.metadata.get("province", "")) == safe_prov
    ]
    if not docs:
        raise ValueError(
            f"❌ ไม่พบ PDF docs ของจังหวัด: {province} (เช็คโฟลเดอร์ data/pdf/{safe_prov}/ )"
        )

    embeddings = get_embedding_model()
    vs = FAISS.from_documents(docs, embeddings)
    save_vector_store(vs, safe_prov)
    print(f"✅ สร้าง vector store ใหม่ของ {safe_prov} เรียบร้อยแล้ว (docs={len(docs)})")
    return vs


# -------------------------
# Fallback itinerary (PDF-only / no CSV)
# -------------------------
def build_itinerary(
    province: str,
    start_date: str,
    end_date: str,
    themes: List[str],
    activities: List[str],
    budget: float,
    num_plans: int = 1,
) -> List[Dict[str, Any]]:
    """
    fallback แบบง่าย: สุ่มจากชื่อสถานที่ใน PDF context เท่านั้น
    (ไม่อิง csv/enrich)
    """
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    total_days = (end - start).days + 1

    # ดึงข้อความจาก pdf docs ของจังหวัดนั้นมาใช้เป็น pool
    safe_prov = sanitize_folder_name(province)
    pdf_docs = [
        d for d in get_all_documents_cached()
        if sanitize_folder_name(d.metadata.get("province", "")) == safe_prov
    ]
    text_pool = [d.page_content.strip() for d in pdf_docs if d.page_content and d.page_content.strip()]

    def pick_place():
        if not text_pool:
            return f"สถานที่ใน {province}"
        return random.choice(text_pool)[:80].replace("\n", " ").strip()

    plans = []
    for plan_index in range(num_plans):
        daily_itinerary = []
        daily_budget_list = []
        route_description = {}

        total_expense = {
            "transportation": 0,
            "accommodation": 0,
            "food": 0,
            "others": 0,
        }

        for i in range(total_days):
            current_date = (start + timedelta(days=i)).strftime("%Y-%m-%d")

            # สุ่ม 4 รายการ/วันจาก pool
            time_slots = ["09:00", "12:00", "14:00", "18:00"]
            acts = []
            for j in range(4):
                acts.append(
                    {
                        "time": time_slots[j],
                        "place_name": pick_place(),
                        "category": "pdf_place",
                        "rating": 4.2,
                        "entry_fee": {"thai": 0, "foreigner": 0},
                        "open_time": "08:00",
                        "close_time": "17:00",
                        "activity": random.choice(activities) if activities else "เที่ยวชม",
                        "lat": None,
                        "lng": None,
                        "image": "",
                    }
                )

            daily_budget = {
                "date": current_date,
                "transportation": 200,
                "accommodation": 0,
                "food": 500,
                "others": 150,
            }
            daily_budget["total"] = (
                (daily_budget["transportation"] or 0)
                + (daily_budget["accommodation"] or 0)
                + (daily_budget["food"] or 0)
                + (daily_budget["others"] or 0)
            )

            daily_budget_list.append(daily_budget)
            route_description[current_date] = f"วันที่ {i+1} ไปยัง: " + ", ".join([a["place_name"] for a in acts])

            total_expense["transportation"] += daily_budget["transportation"]
            total_expense["accommodation"] += daily_budget["accommodation"]
            total_expense["food"] += daily_budget["food"]
            total_expense["others"] += daily_budget["others"]

            daily_itinerary.append({"date": current_date, "activities": acts})

        plan_data = {
            "trip_title": f"ทริป{province} (PDF-only) #{plan_index + 1}",
            "start_date": start_date,
            "end_date": end_date,
            "total_budget": float(sum(total_expense.values())),
            "total_places": total_days * 4,
            "recommended_hotels": [],
            "daily_itinerary": daily_itinerary,
            "daily_budget": daily_budget_list,
            "total_expense_breakdown": {**total_expense, "total": float(sum(total_expense.values()))},
            "route_description": route_description,
        }
        plans.append(plan_data)

    return plans


# -------------------------
# ✅ FULL PROMPT (schema-locked)
# -------------------------
def build_prompt(user_input: dict) -> str:
    """
    Prompt แบบ "ล็อก schema" เพื่อบังคับให้โมเดลตอบ JSON ได้ตรงรูปแบบ
    และบังคับใช้เฉพาะ context จาก PDF เท่านั้น
    """
    province = user_input.get("preferred_province") or user_input.get("province") or ""
    start_date = user_input.get("start_date")
    end_date = user_input.get("end_date")

    # รองรับทั้ง date/datetime/string
    def _to_datestr(x):
        if hasattr(x, "strftime"):
            return x.strftime("%Y-%m-%d")
        return str(x)

    start = _to_datestr(start_date)
    end = _to_datestr(end_date)

    # days
    try:
        d1 = datetime.strptime(start, "%Y-%m-%d")
        d2 = datetime.strptime(end, "%Y-%m-%d")
        days = (d2 - d1).days + 1
    except Exception:
        days = None

    num_plans = int(user_input.get("num_plans", 1))
    travel_with = user_input.get("travel_with") or user_input.get("group_type") or "เพื่อน"
    num_people = user_input.get("num_people") or ""
    themes = user_input.get("interests") or []
    acts = user_input.get("activities") or []

    budget = user_input.get("budget_amount") or 0
    budget_type = user_input.get("budget_type") or "per_person"

    themes_txt = ", ".join([str(x) for x in themes]) if themes else "-"
    acts_txt = ", ".join([str(x) for x in acts]) if acts else "-"

    # คำสั่ง “ห้ามแต่งชื่อใหม่” แบบเข้ม
    rules = """
ข้อกำหนดสำคัญ (ต้องทำตาม 100%):
1) ใช้เฉพาะ “ชื่อสถานที่/โรงแรม/ร้านอาหาร” ที่ปรากฏใน Context เท่านั้น
2) ห้ามสร้างชื่อใหม่ ห้ามเดา ห้ามใช้ความรู้ทั่วไปนอก Context
3) ถ้า Context ไม่พอ ให้เลือกสถานที่อื่นใน Context แทน (อย่าประดิษฐ์)
4) ตอบเป็น JSON array เท่านั้น ห้ามมีข้อความอธิบาย ห้ามมี ```json
5) แผนแต่ละวันต้องมีสถานที่อย่างน้อย 4 จุด และมีเวลาชัดเจน เช่น 09:00, 12:00, 14:00, 18:00
6) ถ้าไม่มี lat/lng หรือรูป ให้ใส่ null หรือ "" ตามชนิดข้อมูล ห้ามใส่ NaN/Infinity
""".strip()

    schema = f"""
รูปแบบ JSON ที่ต้องส่งกลับ (ตอบให้ครบทุก field):
[
  {{
    "trip_title": "string",
    "start_date": "{start}",
    "end_date": "{end}",
    "total_budget": number,
    "total_places": number,

    "recommended_hotels": [
      {{
        "name": "string",
        "type": "string",
        "stars": number,
        "price_per_night": number,
        "rating": number,
        "address": "string",
        "lat": number|null,
        "lng": number|null,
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
            "rating": number,
            "entry_fee": {{ "thai": number, "foreigner": number }},
            "open_time": "string",
            "close_time": "string",
            "activity": "string",
            "lat": number|null,
            "lng": number|null,
            "image": "string"
          }}
        ]
      }}
    ],

    "daily_budget": [
      {{
        "date": "YYYY-MM-DD",
        "transportation": number,
        "accommodation": number,
        "food": number,
        "others": number,
        "total": number
      }}
    ],

    "total_expense_breakdown": {{
      "transportation": number,
      "accommodation": number,
      "food": number,
      "others": number,
      "total": number
    }},

    "route_description": {{
      "YYYY-MM-DD": "string"
    }}
  }}
]
""".strip()

    # ตัวอย่าง “format” ที่ช่วยให้โมเดลไม่หลุด
    example = f"""
ตัวอย่าง (โครงเท่านั้น ห้ามคัดลอกชื่อสถานที่ถ้าไม่มีใน Context):
[
  {{
    "trip_title": "ทริป {province} {travel_with} #{1}",
    "start_date": "{start}",
    "end_date": "{end}",
    "total_budget": 0,
    "total_places": 0,
    "recommended_hotels": [],
    "daily_itinerary": [
      {{
        "date": "{start}",
        "activities": [
          {{
            "time": "09:00",
            "place_name": "ชื่อสถานที่จาก Context",
            "category": "attraction|restaurant|shop|accommodation|pdf_place",
            "rating": 4.2,
            "entry_fee": {{ "thai": 0, "foreigner": 0 }},
            "open_time": "",
            "close_time": "",
            "activity": "{acts[0] if acts else "เที่ยวชม"}",
            "lat": null,
            "lng": null,
            "image": ""
          }}
        ]
      }}
    ],
    "daily_budget": [
      {{
        "date": "{start}",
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
      "{start}": "วันที่ 1 ไปยัง ..."
    }}
  }}
]
""".strip()

    request = f"""
โจทย์:
- สร้าง {num_plans} แผนท่องเที่ยวจังหวัด {province}
- ช่วงวันที่ {start} ถึง {end} ({days if days is not None else "-"} วัน)
- ไปกับ: {travel_with} {f"(จำนวน {num_people} คน)" if num_people else ""}
- ธีม: {themes_txt}
- กิจกรรม: {acts_txt}
- งบ: {budget} บาท ({budget_type})

ข้อกำหนดรายวัน:
- อย่างน้อย 4 จุด/วัน
- เวลาต้องเรียงเช้า->เย็น
- รวมค่าใช้จ่ายเป็นตัวเลขทั้งหมด ห้าม NaN/Infinity
""".strip()

    return "\n\n".join([rules, request, schema, example])
