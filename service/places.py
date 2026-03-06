import os
import pandas as pd
from functools import lru_cache

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")


@lru_cache(maxsize=4)
def load_places_csv(filename):
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        return pd.DataFrame()
    return pd.read_csv(path, encoding="utf-8")


def get_places_for_province(province):
    hotels = load_places_csv("tourism_hotels_locations.csv")
    attractions = load_places_csv("tourism_attraction_locations.csv")

    hotels = hotels[hotels["province"] == province]
    attractions = attractions[attractions["province"] == province]

    return {
        "hotels": hotels.to_dict(orient="records"),
        "attractions": attractions.to_dict(orient="records"),
    }


def enrich_trip_from_csv(result: dict, province: str) -> dict:
    places_data = get_places_for_province(province)
    hotel_lookup = {h["place_name"]: h for h in places_data["hotels"]}
    attraction_lookup = {a["place_name"]: a for a in places_data["attractions"]}

    for plan in result.get("plans", []):
        if not isinstance(plan, dict): continue # ป้องกัน plan เป็นแค่ String

        # ส่วนของ Hotel
        for hotel in plan.get("recommended_hotels", []):
            if isinstance(hotel, dict): # 🔥 เพิ่มบรรทัดนี้เพื่อป้องกัน Error!
                name = hotel.get("name")
                if name in hotel_lookup:
                    real = hotel_lookup[name]
                    hotel.update({
                        "lat": real.get("lat"),
                        "lng": real.get("lng"),
                        "price_per_night": real.get("price"),
                        "stars": real.get("stars"),
                        "image": real.get("image_url"),
                    })

        # ส่วนของ Activities
        for day in plan.get("daily_itinerary", []):
            if isinstance(day, dict): # 🔥 ป้องกัน day ไม่ใช่ dict
                for activity in day.get("activities", []):
                    if isinstance(activity, dict): # 🔥 ป้องกัน activity ไม่ใช่ dict
                        name = activity.get("place_name")
                        if name in attraction_lookup:
                            real = attraction_lookup[name]
                            activity.update({
                                "lat": real.get("lat"),
                                "lng": real.get("lng"),
                                "rating": real.get("rating"),
                                "entry_fee": {
                                    "thai": real.get("price_thai", 0),
                                    "foreigner": real.get("price_foreigner", 0),
                                },
                                "open_time": real.get("open_time"),
                                "close_time": real.get("close_time"),
                                "image": real.get("image_url"),
                            })

    return result