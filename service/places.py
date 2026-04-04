import os
import json
import hashlib
import requests
import pandas as pd
from functools import lru_cache
from dotenv import load_dotenv
import re


load_dotenv()

GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY")
API_URL = "https://maps.googleapis.com/maps/api/place/findplacefromtext/json"
DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")

def _safe_str(v):
    if pd.isna(v):
        return ""
    return str(v).strip()

def _safe_float(v, default=0):
    try:
        if v is None or str(v).strip() == "":
            return default
        return float(v)
    except Exception:
        return default

def normalize_name(text: str) -> str:
    return re.sub(r"\s+", "", (text or "").strip().lower())

def is_accommodation_category(value: str) -> bool:
    text = (value or "").strip().lower()
    keywords = [
        "accommodation", "hotel", "resort", "hostel", "villa",
        "ที่พัก", "โรงแรม", "รีสอร์ท", "โฮสเทล", "วิลล่า"
    ]
    return any(k in text for k in keywords)

def is_valid_image_url(url: str) -> bool:
    if not url:
        return False
    text = str(url).strip().lower()
    invalid_values = {"", "nan", "none", "null", "n/a"}
    if text in invalid_values:
        return False
    return text.startswith("http://") or text.startswith("https://")

@lru_cache(maxsize=1)
def load_all_places_index():
    files = [
        ("tourism_hotels_locations.csv", "accommodation"),
        ("tourism_attraction_locations.csv", "attraction"),
        ("tourism_restaurants_locations.csv", "restaurant"),
        ("tourism_shops_locations.csv", "shop"),
    ]

    by_province = {}
    by_name = {}

    for filename, fallback_category in files:
        path = os.path.join(DATA_DIR, filename)
        df = pd.read_csv(path, encoding="utf-8")

        for _, row in df.iterrows():
            province = _safe_str(row.get("province"))
            name = _safe_str(row.get("place_name"))
            if not province or not name:
                continue

            item = {
                "name": name,
                "province": province,
                "category": _safe_str(row.get("category_description")) or fallback_category,
                "address": _safe_str(row.get("address")),
                "lat": _safe_float(row.get("latitude"), None),
                "lng": _safe_float(row.get("longitude"), None),
                "image": _safe_str(row.get("thumbnail_url")),
                "rating": _safe_float(row.get("rating"), 0),
                "price": _safe_float(row.get("price"), 0),
                "price_thai": _safe_float(row.get("price_thai"), 0),
                "price_foreigner": _safe_float(row.get("price_foreigner"), 0),
                "open_time": _safe_str(row.get("open_time")) or "08:00",
                "close_time": _safe_str(row.get("close_time")) or "18:00",
                "stars": _safe_float(row.get("stars"), 3),
                "type": _safe_str(row.get("type")) or fallback_category,
                "tags": _safe_str(row.get("tags")),
                "destination": _safe_str(row.get("destination")),
            }

            by_province.setdefault(province, []).append(item)
            by_name.setdefault((province.lower(), normalize_name(name)), item)

    return by_province, by_name


def get_places_for_province(province, themes=None, activities=None):
    themes = themes or []
    activities = activities or []

    by_province, _ = load_all_places_index()
    rows = by_province.get(province, [])

    hotels = []
    attractions = []
    restaurants = []
    shops = []

    for item in rows:
        category = (item.get("category") or "").strip().lower()
        item_type = (item.get("type") or "").strip().lower()
        combined = f"{category} {item_type}"

        if is_accommodation_category(combined):
            hotels.append(item)
        elif any(k in combined for k in ["restaurant", "อาหาร", "cafe", "ร้านอาหาร"]):
            restaurants.append(item)
        elif any(k in combined for k in ["shop", "ร้านค้า", "shopping"]):
            shops.append(item)
        else:
            attractions.append(item)

    return {
        "hotels": hotels,
        "attractions": attractions,
        "restaurants": restaurants,
        "shops": shops,
    }

def find_local_place_by_name(name: str, province: str = None):
    if not name:
        return None

    by_province, by_name = load_all_places_index()
    normalized = normalize_name(name)

    if province:
        item = by_name.get((province.lower(), normalized))
        if item:
            return item

    for (_p, n), item in by_name.items():
        if n == normalized:
            return item

    def _clean_alias(text: str) -> str:
        text = normalize_name(text)
        for token in ["จังหวัด", "จ.", "อำเภอ", "เขต", "แขวง", "ตำบล", "ต.", "อ.", "เขา", "วัด"]:
            text = text.replace(token, "")
        return text

    normalized_alias = _clean_alias(name)

    if province:
        rows = by_province.get(province, [])
        for item in rows:
            item_name_norm = normalize_name(item.get("name", ""))
            item_alias = _clean_alias(item.get("name", ""))
            if (
                normalized in item_name_norm
                or item_name_norm in normalized
                or normalized_alias in item_alias
                or item_alias in normalized_alias
            ):
                return item

    for (_p, _n), item in by_name.items():
        item_name_norm = normalize_name(item.get("name", ""))
        item_alias = _clean_alias(item.get("name", ""))
        if (
            normalized in item_name_norm
            or item_name_norm in normalized
            or normalized_alias in item_alias
            or item_alias in normalized_alias
        ):
            return item

    return None

def safe_json_request(url, params):
    try:
        res = requests.get(url, params=params, timeout=8)
        res.raise_for_status()
        return res.json()
    except Exception as e:
        print(f"❌ Google API error: {e}")
        return {}

def get_photo_url(photo_reference, maxwidth=800):
    return f"https://maps.googleapis.com/maps/api/place/photo?maxwidth={maxwidth}&photo_reference={photo_reference}&key={GOOGLE_PLACES_API_KEY}"


def find_place_by_name_google(name, province=None, place_type_hint=None):
    if not GOOGLE_PLACES_API_KEY or not name:
        return None

    search_text = name.strip()
    if province:
        search_text = f"{search_text} {province}"

    google_type = None
    if place_type_hint == "restaurant":
        google_type = "restaurant"
    elif place_type_hint == "attraction":
        google_type = "tourist_attraction"
    elif place_type_hint == "accommodation":
        google_type = "lodging"

    # 1) find place from text
    params = {
        "input": search_text,
        "inputtype": "textquery",
        "fields": "place_id,name,formatted_address",
        "language": "th",
        "key": GOOGLE_PLACES_API_KEY,
    }
    result = safe_json_request(API_URL, params)
    candidates = result.get("candidates", [])
    place_id = candidates[0].get("place_id") if candidates else None

    # 2) fallback text search แบบมี type hint
    if not place_id:
        text_search_url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
        text_params = {
            "query": search_text,
            "language": "th",
            "region": "th",
            "key": GOOGLE_PLACES_API_KEY,
        }
        if google_type:
            text_params["type"] = google_type

        text_result = safe_json_request(text_search_url, text_params)
        results = text_result.get("results", [])
        if results:
            place_id = results[0].get("place_id")

    if not place_id:
        return None

    # 3) details
    detail_params = {
        "place_id": place_id,
        "fields": "name,rating,formatted_address,geometry,photos,types",
        "language": "th",
        "key": GOOGLE_PLACES_API_KEY,
    }
    detail_result = safe_json_request(DETAILS_URL, detail_params).get("result", {})

    photo_ref = None
    photos = detail_result.get("photos") or []
    if photos:
        photo_ref = photos[0].get("photo_reference")

    google_types = detail_result.get("types", []) or []
    google_category = "location"

    if any(t in google_types for t in ["restaurant", "cafe", "food", "bakery"]):
        google_category = "restaurant"
    elif any(
        t in google_types
        for t in ["tourist_attraction", "museum", "park", "zoo", "aquarium", "amusement_park"]
    ):
        google_category = "attraction"
    elif any(t in google_types for t in ["lodging", "hotel", "resort"]):
        google_category = "accommodation"
    elif place_type_hint:
        google_category = place_type_hint

    return {
        "name": detail_result.get("name"),
        "lat": detail_result.get("geometry", {}).get("location", {}).get("lat"),
        "lng": detail_result.get("geometry", {}).get("location", {}).get("lng"),
        "image": get_photo_url(photo_ref) if photo_ref else "",
        "category": google_category,
        "address": detail_result.get("formatted_address"),
        "rating": detail_result.get("rating"),
        "types": google_types,
    }


def enrich_places_to_ui(result: dict, province: str) -> dict:
    enriched = {}

    for plan in result.get("plans", []):
        place_items = []

        for hotel in plan.get("recommended_hotels", []):
            name = (hotel.get("name") or "").strip()
            if name:
                place_items.append({
                    "name": name,
                    "type_hint": "accommodation",
                })

        for day in plan.get("daily_itinerary", []):
            for activity in day.get("activities", []):
                name = (activity.get("place_name") or "").strip()
                category = str(activity.get("category") or "").strip().lower()
                if name:
                    if any(k in category for k in ["restaurant", "อาหาร", "cafe", "คาเฟ่"]):
                        type_hint = "restaurant"
                    else:
                        type_hint = "attraction"

                    place_items.append({
                        "name": name,
                        "type_hint": type_hint,
                    })

        seen = set()
        unique_items = []
        for item in place_items:
            key = item["name"].strip().lower()
            if key and key not in seen:
                seen.add(key)
                unique_items.append(item)

        for item in unique_items:
            name = item["name"]
            type_hint = item["type_hint"]

            local_match = find_local_place_by_name(name, province=province)
            google_match = find_place_by_name_google(
                name=name,
                province=province,
                place_type_hint=type_hint,
            )

            print(
                "PLACE ENRICH:",
                name,
                "LOCAL:", bool(local_match),
                "GOOGLE:", bool(google_match),
                "GOOGLE_IMAGE:", google_match.get("image") if google_match else None,
            )

            # priority:
            # attraction / restaurant => ใช้รูปจาก Google ก่อน
            # accommodation => ใช้ local ก่อน แล้ว fallback Google
            if local_match:
                local_data = dict(local_match)

                if type_hint in ["attraction", "restaurant"]:
                    if google_match and is_valid_image_url(google_match.get("image")):
                        local_data["image"] = google_match.get("image")

                    local_data["lat"] = local_data.get("lat") or (google_match or {}).get("lat")
                    local_data["lng"] = local_data.get("lng") or (google_match or {}).get("lng")
                    local_data["address"] = local_data.get("address") or (google_match or {}).get("address")
                    local_data["rating"] = local_data.get("rating") or (google_match or {}).get("rating")
                    local_data["category"] = local_data.get("category") or (google_match or {}).get("category") or type_hint
                else:
                    if not is_valid_image_url(local_data.get("image")):
                        if google_match and is_valid_image_url(google_match.get("image")):
                            local_data["image"] = google_match.get("image")

                    local_data["lat"] = local_data.get("lat") or (google_match or {}).get("lat")
                    local_data["lng"] = local_data.get("lng") or (google_match or {}).get("lng")
                    local_data["address"] = local_data.get("address") or (google_match or {}).get("address")
                    local_data["rating"] = local_data.get("rating") or (google_match or {}).get("rating")
                    local_data["category"] = local_data.get("category") or (google_match or {}).get("category") or type_hint

                enriched[name] = local_data
                continue

            if google_match:
                enriched[name] = google_match

    return enriched


def apply_enrichment_to_trip(result: dict, enriched_data: dict, province: str) -> dict:
    for plan in result.get("plans", []):
        filtered_hotels = []

        for hotel in plan.get("recommended_hotels", []):
            name = (hotel.get("name") or "").strip()
            enriched = enriched_data.get(name)

            if enriched:
                if enriched.get("province") and enriched.get("province") != province:
                    continue

                hotel.update({
                    "type": hotel.get("type") or enriched.get("type") or enriched.get("category") or "hotel",
                    "stars": hotel.get("stars") or enriched.get("stars") or 3,
                    "price_per_night": hotel.get("price_per_night") or enriched.get("price") or 1000,
                    "rating": hotel.get("rating") or enriched.get("rating") or 4.0,
                    "address": hotel.get("address") or enriched.get("address") or "",
                    "lat": enriched.get("lat") if enriched.get("lat") is not None else hotel.get("lat"),
                    "lng": enriched.get("lng") if enriched.get("lng") is not None else hotel.get("lng"),
                    "image": enriched.get("image") if is_valid_image_url(enriched.get("image")) else (hotel.get("image") or ""),
                    "category": hotel.get("category") or enriched.get("category") or "accommodation",
                })

            hotel_cat = str(hotel.get("category") or hotel.get("type") or "")
            hotel_name = str(hotel.get("name") or "")

            if (
                is_accommodation_category(hotel_cat)
                or is_accommodation_category(hotel_name)
                or name
            ):
                hotel.setdefault("category", "accommodation")
                hotel.setdefault("type", "hotel")
                hotel.setdefault("stars", 3)
                hotel.setdefault("price_per_night", 1000)
                hotel.setdefault("rating", 4.0)
                hotel.setdefault("address", "")
                hotel.setdefault("image", "")
                filtered_hotels.append(hotel)

        plan["recommended_hotels"] = filtered_hotels[:1]

        for day in plan.get("daily_itinerary", []):
            filtered_activities = []

            for activity in day.get("activities", []):
                name = (activity.get("place_name") or "").strip()
                enriched = enriched_data.get(name)

                if enriched:
                    if enriched.get("province") and enriched.get("province") != province:
                        continue

                    activity.update({
                        "category": activity.get("category") or enriched.get("category") or "location",
                        "rating": activity.get("rating") or enriched.get("rating") or 4.0,
                        "lat": enriched.get("lat") if enriched.get("lat") is not None else activity.get("lat"),
                        "lng": enriched.get("lng") if enriched.get("lng") is not None else activity.get("lng"),
                        "image": enriched.get("image") if is_valid_image_url(enriched.get("image")) else (activity.get("image") or ""),
                        "open_time": activity.get("open_time") or enriched.get("open_time") or "08:00",
                        "close_time": activity.get("close_time") or enriched.get("close_time") or "18:00",
                        "address": activity.get("address") or enriched.get("address") or "",
                    })

                if not activity.get("entry_fee") or not isinstance(activity.get("entry_fee"), dict):
                    activity["entry_fee"] = {"thai": 0, "foreigner": 0}

                cat_text = str(activity.get("category") or "")
                place_text = str(activity.get("place_name") or "")

                if is_accommodation_category(cat_text) or is_accommodation_category(place_text):
                    continue

                filtered_activities.append(activity)

            day["activities"] = filtered_activities

    return result
