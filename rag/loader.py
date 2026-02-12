# rag/loader.py
import os
import pandas as pd
from langchain.schema import Document
from rag.pdf_loader import load_pdf_documents

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_DATA_DIR = os.path.join(PROJECT_ROOT, "data")
DEFAULT_PDF_DIR = os.path.join(DEFAULT_DATA_DIR, "pdf")

def load_csv_documents(folder_path=DEFAULT_DATA_DIR):
    files = [
        ("tourism_hotels_locations.csv", "accommodation"),
        ("tourism_attraction_locations.csv", "attraction"),
        ("tourism_restaurants_locations.csv", "restaurant"),
        ("tourism_shops_locations.csv", "shop"),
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

            content = f"{category}: {name} จังหวัด {province}"

            documents.append(
                Document(
                    page_content=content,
                    metadata={
                        # --- common keys ---
                        "province": province,
                        "category": category,
                        "name": name,

                        # --- source tracing ---
                        "source_type": "csv",
                        "source": f"csv:{filename}",
                        "source_file": filename,
                        "file_path": filepath,

                        # --- extra fields ---
                        "address": row.get("address"),
                        "location": {
                            "lat": row.get("latitude"),
                            "lng": row.get("longitude"),
                        },
                        "image_url": row.get("thumbnail_url"),
                        "tags": row.get("tags"),
                        "destination": row.get("destination"),
                    },
                )
            )

    print(f"✅ โหลดเอกสาร CSV ทั้งหมด {len(documents)} รายการ")
    return documents

def load_all_documents():
    csv_docs = load_csv_documents(DEFAULT_DATA_DIR)
    pdf_docs = load_pdf_documents(DEFAULT_PDF_DIR)
    print(f"📚 Total docs = CSV({len(csv_docs)}) + PDF({len(pdf_docs)}) = {len(csv_docs) + len(pdf_docs)}")
    return csv_docs + pdf_docs
