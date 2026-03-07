import os
import pandas as pd
from langchain_core.documents import Document

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_DATA_DIR = os.path.join(PROJECT_ROOT, "data")

def load_csv_documents(folder_path=DEFAULT_DATA_DIR):
    files = [
        ("tourism_hotels_locations.csv", "accommodation"),
        ("tourism_attraction_locations.csv", "attraction"),
        ("tourism_restaurants_locations.csv", "restaurant"),
        ("tourism_shops_locations.csv", "shop")
    ]

    documents = []

    for filename, category in files:
        filepath = os.path.join(folder_path, filename)
        print(f"📂 Reading file: {filepath}")

        try:
            df = pd.read_csv(filepath, encoding="utf-8", dtype=str)
        except Exception as e:
            print(f"❌ Failed to read {filename}: {e}")
            continue

        print(f"✅ Columns: {df.columns.tolist()}")

        for _, row in df.iterrows():
            province = (row.get("province") or "").strip()
            name = (row.get("place_name") or "").strip()

            if not province or not name:
                continue

            address = row.get("address") or ""
            lat = row.get("latitude") or ""
            lng = row.get("longitude") or ""
            rating = row.get("rating") or ""
            stars = row.get("stars") or ""
            open_time = row.get("open_time") or ""
            close_time = row.get("close_time") or ""
            price_thai = row.get("price_thai") or ""
            price_foreigner = row.get("price_foreigner") or ""
            thumbnail_url = row.get("thumbnail_url") or ""
            tags = row.get("tags") or ""
            destination = row.get("destination") or ""

            content = f"""
category: {category}
place_name: {name}
province: {province}
address: {address}
latitude: {lat}
longitude: {lng}
rating: {rating}
stars: {stars}
open_time: {open_time}
close_time: {close_time}
price_thai: {price_thai}
price_foreigner: {price_foreigner}
thumbnail_url: {thumbnail_url}
tags: {tags}
destination: {destination}
""".strip()

            documents.append(
                Document(
                    page_content=content,
                    metadata={
                        "province": province,
                        "category": category,
                        "name": name,
                        "address": address,
                        "location": {"lat": lat, "lng": lng},
                        "image_url": thumbnail_url,
                        "tags": tags,
                        "destination": destination,
                    },
                )
            )

    print(f"✅ โหลดเอกสารทั้งหมด {len(documents)} รายการ")
    return documents