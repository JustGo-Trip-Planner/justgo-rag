import os
import json
import redis
import hashlib
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY")
API_URL = "https://maps.googleapis.com/maps/api/place/findplacefromtext/json"
DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
redis_client = redis.from_url(REDIS_URL)

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")

def cache_key(prefix, text):
    hash_text = hashlib.md5(text.encode()).hexdigest()
    return f"{prefix}:{hash_text}"

def cache_get(key):
    cached = redis_client.get(key)
    return json.loads(cached) if cached else None

def cache_set(key, data, ttl=60 * 60 * 24):
    redis_client.setex(key, ttl, json.dumps(data))

def safe_json_request(url, params):
    try:
        res = requests.get(url, params=params, timeout=10)
        res.raise_for_status()
        return res.json()
    except Exception as e:
        print(f"❌ Google API error: {e}")
        return {}

def find_place_by_name(name):
    key = cache_key("place_id", name)
    if cached := cache_get(key):
        return cached

    params = {
        "input": name,
        "inputtype": "textquery",
        "fields": "place_id",
        "key": GOOGLE_PLACES_API_KEY,
    }
    result = safe_json_request(API_URL, params)
    candidates = result.get("candidates", [])
    place_id = candidates[0]["place_id"] if candidates else None

    if not place_id:
        return None

    detail_params = {
        "place_id": place_id,
        "fields": "name,rating,formatted_address,geometry,photos",
        "key": GOOGLE_PLACES_API_KEY,
    }
    detail_result = safe_json_request(DETAILS_URL, detail_params).get("result", {})

    enriched = {
        "name": detail_result.get("name"),
        "lat": detail_result.get("geometry", {}).get("location", {}).get("lat"),
        "lng": detail_result.get("geometry", {}).get("location", {}).get("lng"),
        "image": get_photo_url(detail_result.get("photos", [{}])[0].get("photo_reference")) if detail_result.get("photos") else None,
        "category": "location"
    }

    cache_set(key, enriched)
    return enriched

def get_photo_url(photo_reference, maxwidth=800):
    return f"https://maps.googleapis.com/maps/api/place/photo?maxwidth={maxwidth}&photoreference={photo_reference}&key={GOOGLE_PLACES_API_KEY}"

def load_places_csv(filename):
    path = os.path.join(DATA_DIR, filename)
    df = pd.read_csv(path, encoding="utf-8")
    return df

def get_places_for_province(province, themes=[], activities=[]):
    hotels = load_places_csv("tourism_hotels_locations.csv")
    attractions = load_places_csv("tourism_attraction_locations.csv")
    restaurants = load_places_csv("tourism_restaurants_locations.csv")
    shops = load_places_csv("tourism_shops_locations.csv")

    def filter_df(df):
        df_filtered = df[df["province"] == province]
        # เพิ่มฟิลเตอร์ด้วย themes หรือ activities ถ้ามี logic
        return df_filtered.to_dict(orient="records")

    return {
        "hotels": filter_df(hotels),
        "attractions": filter_df(attractions),
        "restaurants": filter_df(restaurants),
        "shops": filter_df(shops)
    }

def enrich_places_to_ui(result: dict) -> dict:
    enriched = {}
    for plan in result.get("plans", []):
        hotel_names = []
        for hotel in plan.get("recommended_hotels", []):
            hotel_name = hotel.get("hotel_name") or hotel.get("name")
            if hotel_name:
                hotel_names.append(hotel_name.strip())

        for item in plan.get("daily_itinerary", []):
            location_name = item.get("location", "").strip()
            if location_name:
                hotel_names.append(location_name)

        for name in set(hotel_names):
            matched = find_place_by_name(name)
            if matched:
                enriched[name] = matched

    return enriched

def apply_enrichment_to_trip(result: dict, enriched_data: dict) -> dict:
    for plan in result.get("plans", []):
        for hotel in plan.get("recommended_hotels", []):
            hotel_name = hotel.get("hotel_name") or hotel.get("name")
            if enriched := enriched_data.get(hotel_name):
                hotel.update({
                    "lat": enriched.get("lat"),
                    "lng": enriched.get("lng"),
                    "image": enriched.get("image"),
                    "category": enriched.get("category"),
                })

        for item in plan.get("daily_itinerary", []):
            loc = item.get("location")
            if enriched := enriched_data.get(loc):
                item.update({
                    "lat": enriched.get("lat"),
                    "lng": enriched.get("lng"),
                    "image": enriched.get("image") or item.get("image"),
                    "category": enriched.get("category"),
                    "entrance_fee": item.get("entrance_fee", 0),
                    "open_time": item.get("open_time", "00:00"),
                    "close_time": item.get("close_time", "23:59"),
                })
            item["hour"] = f"{item.get('open_time', '08:00')}-{item.get('close_time', '18:00')}"

    return result
