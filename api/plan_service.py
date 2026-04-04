import json
import re
from datetime import datetime
from fastapi import HTTPException

from api.cache import make_cache_key, cache_get_json, cache_set_json
from api.label_maps import map_interest_ids_to_labels, map_activity_ids_to_labels
from prompt.builder import build_prompt
from rag.retriever import load_vector_store
from service.places import enrich_places_to_ui, apply_enrichment_to_trip, is_accommodation_category
from api.typhoon import call_typhoon_api

def _parse_dates(payload):
    start_date = payload.start_date if isinstance(payload.start_date, datetime) else datetime.strptime(payload.start_date, "%Y-%m-%d").date()
    end_date = payload.end_date if isinstance(payload.end_date, datetime) else datetime.strptime(payload.end_date, "%Y-%m-%d").date()

    if end_date < start_date:
        raise HTTPException(status_code=400, detail="end_date must be >= start_date")

    return start_date, end_date

def _extract_plans_from_llm(raw_result: str, expected_num_plans: int):
    cleaned = raw_result.strip()
    cleaned = re.sub(r"^```(?:json)?", "", cleaned)
    cleaned = re.sub(r"```$", "", cleaned)

    try:
        data = json.loads(cleaned)
        if isinstance(data, dict) and "plans" in data:
            plans = data["plans"]
        else:
            plans = data
    except Exception:
        match = re.search(r"(\[[\s\S]*\])", cleaned)
        if not match:
            raise HTTPException(status_code=500, detail="ไม่พบ JSON array ที่สมบูรณ์จาก Typhoon API")
        json_text = match.group(1).strip()

        try:
            plans = json.loads(json_text)
        except Exception:
            import json5
            plans = json5.loads(json_text)

    if not isinstance(plans, list):
        plans = [plans]

    return plans[:max(1, min(3, expected_num_plans))]

def _normalize_plan_count(plans, expected_num_plans):
    expected_num_plans = max(1, min(3, expected_num_plans))
    if not plans:
        raise HTTPException(status_code=500, detail="LLM ไม่ได้คืนแผนการเดินทาง")
    return plans[:expected_num_plans]

def normalize_plan_budget(plan: dict) -> dict:
    daily_budget = plan.get("daily_budget") or []

    transportation = sum(float(day.get("transportation", 0) or 0) for day in daily_budget)
    accommodation = sum(float(day.get("accommodation", 0) or 0) for day in daily_budget)
    food = sum(float(day.get("food", 0) or 0) for day in daily_budget)
    others = sum(float(day.get("others", 0) or 0) for day in daily_budget)

    total = transportation + accommodation + food + others

    plan["total_expense_breakdown"] = {
        "transportation": transportation,
        "accommodation": accommodation,
        "food": food,
        "others": others,
        "total": total,
    }
    plan["total_budget"] = total
    return plan

def _apply_trip_titles(plans, plan_name: str, expected_num_plans: int):
    base_name = (plan_name or "").strip() or "แผนการเดินทาง"
    total = max(1, min(3, expected_num_plans))

    for index, plan in enumerate(plans):
        if total > 1:
            plan["trip_title"] = f"{base_name} #{index + 1}"
        else:
            plan["trip_title"] = base_name

    return plans

def _enforce_single_hotel(plans):
    for plan in plans:
        hotels = plan.get("recommended_hotels") or []
        if isinstance(hotels, list):
            plan["recommended_hotels"] = hotels[:1]
        else:
            plan["recommended_hotels"] = []
    return plans

def _compact_doc(doc):
    meta = doc.metadata or {}
    return "\n".join([
        f"จังหวัด {meta.get('province', '')}",
        f"ประเภท {meta.get('category_description') or meta.get('category', '')}",
        f"ชื่อสถานที่ {meta.get('name', '')}",
        f"ที่อยู่ {meta.get('address', '')}",
        f"พิกัด lat {meta.get('lat', '')} lng {meta.get('lng', '')}",
        f"รูปภาพ {meta.get('image', '')}",
        f"แท็ก {meta.get('tags', '')}",
    ])

def _update_progress(job_id: str | None, step: str, message: str, progress: int, result=None, error=None):
    if not job_id:
        return

    from api.status import get_job_status, set_job_status

    current = get_job_status(job_id) or {}
    set_job_status(job_id, {
        "job_id": job_id,
        "status": "running" if progress < 100 else "completed",
        "step": step,
        "message": message,
        "progress": progress,
        "result": result if result is not None else current.get("result"),
        "error": error,
    })

def _is_restaurant_category(value: str) -> bool:
    text = (value or "").strip().lower()
    keywords = ["restaurant", "อาหาร", "cafe", "café", "ร้านอาหาร", "คาเฟ่"]
    return any(k in text for k in keywords)

def _is_accommodation_category(value: str) -> bool:
    text = (value or "").strip().lower()
    keywords = [
        "accommodation", "hotel", "resort", "hostel", "villa",
        "ที่พัก", "โรงแรม", "รีสอร์ท", "โฮสเทล", "วิลล่า"
    ]
    return any(k in text for k in keywords)

def _clean_and_retime_plan(plan: dict) -> dict:
    desired_slots = ["08:00", "10:30", "12:00", "15:00", "18:30"]

    for day in plan.get("daily_itinerary", []):
        activities = day.get("activities") or []

        cleaned = []
        for a in activities:
            cat_text = str(a.get("category") or "")
            place_text = str(a.get("place_name") or "")
            if _is_accommodation_category(cat_text) or _is_accommodation_category(place_text):
                continue
            cleaned.append(a)

        if len(cleaned) > 5:
            cleaned = cleaned[:5]

        for idx, a in enumerate(cleaned):
            a["time"] = desired_slots[idx]

        day["activities"] = cleaned

    return plan

def _recalculate_total_places(plan: dict) -> dict:
    total_places = 0
    for day in plan.get("daily_itinerary", []):
        total_places += len(day.get("activities") or [])
    plan["total_places"] = total_places
    return plan

def _remove_accommodation_from_itinerary(plans):
    for plan in plans:
        for day in plan.get("daily_itinerary", []):
            activities = day.get("activities") or []
            cleaned = []

            for activity in activities:
                cat_text = str(activity.get("category") or "").strip()
                place_text = str(activity.get("place_name") or "").strip()

                if is_accommodation_category(cat_text) or is_accommodation_category(place_text):
                    continue

                cleaned.append(activity)

            day["activities"] = cleaned
    return plans



# Main service function
def generate_plan_service(payload, job_id: str | None = None):
    province = payload.province
    _update_progress(job_id, "validating", "กำลังตรวจสอบข้อมูลการเดินทาง", 10)

    start_date, end_date = _parse_dates(payload)

    user_input = payload.to_user_input(start_date, end_date)
    user_input["interests"] = map_interest_ids_to_labels(user_input.get("interests"))
    user_input["activities"] = map_activity_ids_to_labels(user_input.get("activities"))

    cache_payload = {
        **user_input,
        "province": province,
        "image_enrich_version": "google_v2",
    }

    redis_key = make_cache_key("trip_result", cache_payload)
    cached = cache_get_json(redis_key)
    if cached:
        _update_progress(job_id, "completed", "ใช้ผลลัพธ์จาก cache สำเร็จ", 100, result=cached)
        return cached

    _update_progress(job_id, "loading_vector_store", "กำลังโหลดข้อมูลจังหวัด", 30)
    vector_store = load_vector_store(province)
    if not vector_store:
        raise HTTPException(status_code=404, detail=f"ไม่พบข้อมูลเวกเตอร์ของจังหวัด {province}")

    query_parts = [
        province,
        " ".join(user_input.get("interests", [])),
        " ".join(user_input.get("activities", [])),
        user_input.get("budget_type") or "",
        user_input.get("group_type") or "",
    ]
    query = " ".join([p for p in query_parts if p]).strip()

    _update_progress(job_id, "retrieving_context", "กำลังค้นหาสถานที่ที่เกี่ยวข้อง", 45)
    docs = vector_store.similarity_search(query, k=12)
    if not docs:
        raise HTTPException(status_code=404, detail=f"ไม่พบ context สำหรับจังหวัด {province}")

    # ดึงโรงแรมเพิ่มโดยตรงจาก local index
    from service.places import get_places_for_province

    province_places = get_places_for_province(province)
    hotel_rows = province_places.get("hotels", [])[:8]

    hotel_context_lines = []
    for hotel in hotel_rows:
        hotel_context_lines.append("\n".join([
            f"จังหวัด {hotel.get('province', '')}",
            f"ประเภท accommodation",
            f"ชื่อสถานที่ {hotel.get('name', '')}",
            f"ที่อยู่ {hotel.get('address', '')}",
            f"พิกัด lat {hotel.get('lat', '')} lng {hotel.get('lng', '')}",
            f"รูปภาพ {hotel.get('image', '')}",
            f"ราคา {hotel.get('price', '')}",
            f"ดาว {hotel.get('stars', '')}",
            f"แท็ก {hotel.get('tags', '')}",
        ]))

    _update_progress(job_id, "building_prompt", "กำลังจัดโครงสร้างแผนการเดินทาง", 60)
    context_text = "\n\n".join(_compact_doc(doc) for doc in docs)

    if hotel_context_lines:
        context_text = context_text + "\n\n" + "\n\n".join(hotel_context_lines)

    full_prompt = build_prompt(context_text, user_input)

    _update_progress(job_id, "calling_llm", "AI กำลังสร้างแผนการเดินทาง", 80)
    raw_result = call_typhoon_api(full_prompt)

    plans = _extract_plans_from_llm(raw_result, payload.num_plans)
    plans = _normalize_plan_count(plans, payload.num_plans)
    plans = _apply_trip_titles(plans, user_input.get("plan_name"), payload.num_plans)
    plans = _enforce_single_hotel(plans)
    plans = _remove_accommodation_from_itinerary(plans)

    result_json = {"plans": plans}

    _update_progress(job_id, "enriching", "กำลังเติมข้อมูลโรงแรมและสถานที่", 92)
    enriched_places = enrich_places_to_ui(result_json, province=province)
    final_trip_data = apply_enrichment_to_trip(result_json, enriched_places, province=province)

    for plan in final_trip_data.get("plans", []):
        _clean_and_retime_plan(plan)
        _recalculate_total_places(plan)

    cache_set_json(redis_key, final_trip_data, ttl_days=1)
    _update_progress(job_id, "completed", "สร้างแผนสำเร็จ", 100, result=final_trip_data)

    return final_trip_data