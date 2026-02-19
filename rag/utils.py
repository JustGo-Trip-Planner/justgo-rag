# rag/utils.py
import re

THAI_TO_EN_PROVINCE = {
    "ชลบุรี": "chonburi",
    # ถ้ามีจังหวัดอื่นค่อยเติมเพิ่มได้
}

def sanitize_folder_name(name: str) -> str:
    """
    ทำให้ชื่อจังหวัดกลายเป็นชื่อโฟลเดอร์ที่คงที่:
    - รองรับไทย -> map เป็นอังกฤษ (เท่าที่กำหนด)
    - lower
    - replace space/underscore
    - ลบอักขระแปลก
    """
    if not name:
        return ""

    name = str(name).strip()

    # map ไทย -> อังกฤษ (ถ้ามี)
    if name in THAI_TO_EN_PROVINCE:
        name = THAI_TO_EN_PROVINCE[name]

    name = name.strip().lower()
    name = name.replace(" ", "_").replace("-", "_")
    name = re.sub(r"[^a-z0-9_ก-๙]", "", name)  # เผื่อมีไทยหลุดมา
    name = re.sub(r"_+", "_", name).strip("_")
    return name
