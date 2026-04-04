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

            # กันแถว header ซ้ำใน csv
            if not province or not name:
                continue
            if province.lower() == "province" or name.lower() == "place_name":
                continue

            content = (
                f"{category}: {name} จังหวัด {province} "
                f"ที่อยู่ {row.get('address') or ''} "
                f"แท็ก {row.get('tags') or ''}"
            )

            documents.append(
                Document(
                    page_content=content,
                    metadata={
                        "province": province,
                        "category": category,
                        "name": name,
                        "address": (row.get("address") or "").strip(),
                        "lat": (row.get("latitude") or "").strip(),
                        "lng": (row.get("longitude") or "").strip(),
                        "image": (row.get("thumbnail_url") or "").strip(),
                        "tags": (row.get("tags") or "").strip(),
                        "destination": (row.get("destination") or "").strip(),
                        "category_description": (row.get("category_description") or "").strip(),
                    },
                )
            )

    print(f"✅ โหลดเอกสารทั้งหมด {len(documents)} รายการ")
    return documents
