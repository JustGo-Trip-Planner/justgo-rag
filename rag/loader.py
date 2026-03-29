import os
from typing import List, Dict, Any, Optional

import pandas as pd
from langchain_core.documents import Document


def _safe_str(value: Any) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()


def _first_existing(row: pd.Series, candidates: List[str], default: str = "") -> str:
    row_dict = row.to_dict()
    lowered = {str(k).strip().lower(): v for k, v in row_dict.items()}

    for key in candidates:
        value = lowered.get(key.lower())
        if value is not None and not pd.isna(value):
            text = str(value).strip()
            if text:
                return text

    return default


def _normalize_province_name(province: str) -> str:
    province = _safe_str(province)
    province = province.replace("จังหวัด", "").strip()
    return province


def _build_page_content(
    *,
    category: str,
    name: str,
    province: str,
    address: str,
    description: str,
    tags: str,
    price: str,
    open_time: str,
    close_time: str,
    extra_fields: Optional[Dict[str, str]] = None,
) -> str:
    parts = [
        f"หมวดหมู่: {category}",
        f"ชื่อสถานที่: {name}",
        f"จังหวัด: {province}",
    ]

    if address:
        parts.append(f"ที่อยู่: {address}")
    if description:
        parts.append(f"รายละเอียด: {description}")
    if tags:
        parts.append(f"แท็ก: {tags}")
    if price:
        parts.append(f"ราคา: {price}")
    if open_time:
        parts.append(f"เวลาเปิด: {open_time}")
    if close_time:
        parts.append(f"เวลาปิด: {close_time}")

    if extra_fields:
        for key, value in extra_fields.items():
            if value:
                parts.append(f"{key}: {value}")

    return "\n".join(parts)


def _extract_standard_fields(row: pd.Series) -> Dict[str, str]:
    province = _normalize_province_name(
        _first_existing(row, ["province", "จังหวัด", "province_th", "changwat"])
    )
    name = _first_existing(
        row,
        [
            "name",
            "ชื่อ",
            "ชื่อสถานที่",
            "place_name",
            "attraction_name",
            "hotel_name",
            "restaurant_name",
            "shop_name",
            "destination",
            "title",
        ],
    )
    address = _first_existing(row, ["address", "ที่อยู่", "location", "full_address"])
    description = _first_existing(
        row,
        ["description", "รายละเอียด", "detail", "desc", "about", "introduction"],
    )
    tags = _first_existing(row, ["tags", "tag", "ประเภท", "keywords", "keyword"])
    image = _first_existing(row, ["image", "image_url", "img", "photo", "picture"])
    lat = _first_existing(row, ["lat", "latitude", "ละติจูด"])
    lng = _first_existing(row, ["lng", "lon", "long", "longitude", "ลองจิจูด"])
    price = _first_existing(
        row,
        [
            "price",
            "ราคา",
            "entry_fee",
            "price_per_night",
            "average_price",
            "ค่าใช้จ่าย",
        ],
    )
    open_time = _first_existing(row, ["open_time", "เวลาเปิด", "opening_time"])
    close_time = _first_existing(row, ["close_time", "เวลาปิด", "closing_time"])
    rating = _first_existing(row, ["rating", "คะแนนรีวิว", "review_score", "stars", "star"])
    phone = _first_existing(row, ["phone", "tel", "telephone", "เบอร์โทร"])
    website = _first_existing(row, ["website", "url", "link"])

    return {
        "province": province,
        "name": name,
        "address": address,
        "description": description,
        "tags": tags,
        "image": image,
        "lat": lat,
        "lng": lng,
        "price": price,
        "open_time": open_time,
        "close_time": close_time,
        "rating": rating,
        "phone": phone,
        "website": website,
    }


def load_csv_documents(csv_path: str, category: str) -> List[Document]:
    """
    โหลด CSV แล้วแปลงแต่ละแถวเป็น LangChain Document

    Parameters
    ----------
    csv_path : str
        path ของไฟล์ CSV
    category : str
        หมวดหมู่ เช่น attraction / hotel / restaurant / shop

    Returns
    -------
    List[Document]
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    df = pd.read_csv(csv_path)
    documents: List[Document] = []

    for idx, row in df.iterrows():
        fields = _extract_standard_fields(row)

        province = fields["province"]
        name = fields["name"]

        # ข้ามแถวที่ข้อมูลหลักไม่พอ
        if not province or not name:
            continue

        extra_fields = {
            "คะแนนรีวิว": fields["rating"],
            "เบอร์โทร": fields["phone"],
            "เว็บไซต์": fields["website"],
        }

        page_content = _build_page_content(
            category=category,
            name=name,
            province=province,
            address=fields["address"],
            description=fields["description"],
            tags=fields["tags"],
            price=fields["price"],
            open_time=fields["open_time"],
            close_time=fields["close_time"],
            extra_fields=extra_fields,
        )

        metadata = {
            "source_file": os.path.basename(csv_path),
            "row_index": int(idx),
            "category": category,
            "province": province,
            "name": name,
            "address": fields["address"],
            "description": fields["description"],
            "tags": fields["tags"],
            "image": fields["image"],
            "lat": fields["lat"],
            "lng": fields["lng"],
            "price": fields["price"],
            "open_time": fields["open_time"],
            "close_time": fields["close_time"],
            "rating": fields["rating"],
            "phone": fields["phone"],
            "website": fields["website"],
        }

        documents.append(
            Document(
                page_content=page_content,
                metadata=metadata,
            )
        )

    return documents


def load_multiple_csv_documents(file_configs: List[Dict[str, str]]) -> List[Document]:
    """
    รับ list ของ config เช่น:
    [
        {"path": "data/tourism_attraction_locations.csv", "category": "attraction"},
        {"path": "data/tourism_hotels_locations.csv", "category": "hotel"},
    ]
    """
    all_documents: List[Document] = []

    for config in file_configs:
        csv_path = config["path"]
        category = config["category"]
        docs = load_csv_documents(csv_path, category)
        all_documents.extend(docs)

    return all_documents