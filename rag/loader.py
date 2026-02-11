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
            province = row.get("province")
            name = row.get("place_name")

            if not province or not name:
                continue

            content = f"{category}: {name} จังหวัด {province}"
            documents.append(Document(
                page_content=content,
                metadata={
                    "province": province.strip(),
                    "category": category,
                    "name": name,
                    "address": row.get("address"),
                    "location": {
                        "lat": row.get("latitude"),
                        "lng": row.get("longitude"),
                    },
                    "image_url": row.get("thumbnail_url"),
                    "tags": row.get("tags"),
                    "destination": row.get("destination"),
                }
            ))

    print(f"✅ โหลดเอกสารทั้งหมด {len(documents)} รายการ")
    return documents
