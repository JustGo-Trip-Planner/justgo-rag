import os
import json
import hashlib
import requests
import pandas as pd
import redis
from dotenv import load_dotenv

load_dotenv()

GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY")
API_URL = "https://maps.googleapis.com/maps/api/place/findplacefromtext/json"
DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")


def cache_key(prefix, text):
    hash_text = hashlib.md5(text.encode("utf-8")).hexdigest()
    return f"{prefix}:{hash_text}"


def cache_get(key):
    cached = redis_client.get(key)
    return json.loads(cached) if cached else None


def cache_set(key, data, ttl=60 * 60 * 24):
    redis_client.setex(key, ttl, json.dumps(data, ensure_ascii=False))


def safe_json_request(url, params):
    try:
        res = requests.get(url, params=params, timeout=10)
        res.raise_for_status()
        return res.json()
    except Exception as e:
        print(f"❌ Google API error: {e}")
        return {}


def get_photo_url(photo_reference, maxwidth=800):
    if not photo_reference or not GOOGLE_PLACES_API_KEY:
        return None
    return (
        f"https://maps.googleapis.com/maps/api/place/photo"
        f"?maxwidth={maxwidth}&photoreference={photo_reference}&key={GOOGLE_PLACES_API_KEY}"
    )


def find_place_by_name(name):
    if not name:
        return None

    key = cache_key("place_id", name)
    cached = cache_get(key)
    if cached:
        return cached

    if not GOOGLE_PLACES_API_KEY:
        return None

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
        "address": detail_result.get("formatted_address"),
        "rating": detail_result.get("rating"),
        "image": get_photo_url(
            detail_result.get("photos", [{}])[0].get("photo_reference")
        ) if detail_result.get("photos") else None,
        "category": "location",
    }

    cache_set(key, enriched)
    return enriched


def load_places_csv(filename):
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        return pd.DataFrame()
    return pd.read_csv(path, encoding="utf-8")


def get_places_for_province(province, themes=None, activities=None):
    themes = themes or []
    activities = activities or []

    hotels = load_places_csv("tourism_hotels_locations.csv")
    attractions = load_places_csv("tourism_attraction_locations.csv")
    restaurants = load_places_csv("tourism_restaurants_locations.csv")
    shops = load_places_csv("tourism_shops_locations.csv")

    def filter_df(df):
        if df.empty:
            return []
        df_filtered = df[df["province"] == province]
        return df_filtered.to_dict(orient="records")

    return {
        "hotels": filter_df(hotels),
        "attractions": filter_df(attractions),
        "restaurants": filter_df(restaurants),
        "shops": filter_df(shops),
    }


def enrich_places_to_ui(result: dict) -> dict:
    enriched = {}

    for plan in result.get("plans", []):
        names = set()

        for hotel in plan.get("recommended_hotels", []):
            hotel_name = hotel.get("hotel_name") or hotel.get("name")
            if hotel_name:
                names.add(hotel_name.strip())

        for day in plan.get("daily_itinerary", []):
            for activity in day.get("activities", []):
                place_name = activity.get("place_name", "").strip()
                if place_name:
                    names.add(place_name)

        for name in names:
            matched = find_place_by_name(name)
            if matched:
                enriched[name] = matched

    return enriched


def apply_enrichment_to_trip(result: dict, enriched_data: dict) -> dict:
    for plan in result.get("plans", []):
        for hotel in plan.get("recommended_hotels", []):
            hotel_name = hotel.get("hotel_name") or hotel.get("name")
            if hotel_name and hotel_name in enriched_data:
                enriched = enriched_data[hotel_name]
                hotel.update({
                    "lat": enriched.get("lat", hotel.get("lat")),
                    "lng": enriched.get("lng", hotel.get("lng")),
                    "image": enriched.get("image") or hotel.get("image"),
                    "address": enriched.get("address") or hotel.get("address"),
                    "rating": enriched.get("rating") or hotel.get("rating"),
                })

        for day in plan.get("daily_itinerary", []):
            for activity in day.get("activities", []):
                place_name = activity.get("place_name")
                if place_name and place_name in enriched_data:
                    enriched = enriched_data[place_name]
                    activity.update({
                        "lat": enriched.get("lat", activity.get("lat")),
                        "lng": enriched.get("lng", activity.get("lng")),
                        "image": enriched.get("image") or activity.get("image"),
                        "category": enriched.get("category") or activity.get("category"),
                        "rating": enriched.get("rating") or activity.get("rating"),
                    })

    return result