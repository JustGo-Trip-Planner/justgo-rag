def map_interest_ids_to_labels(values):
    return [INTEREST_LABEL_MAP.get(v, v) for v in (values or [])]

def map_activity_ids_to_labels(values):
    return [ACTIVITY_LABEL_MAP.get(v, v) for v in (values or [])]

INTEREST_LABEL_MAP = {
    "beach": "ชายหาดทราย",
    "island": "เกาะกลางทะเล",
    "bay": "อ่าวน้ำใส",
    "coral": "แนวปะการัง",
    "sea_viewpoint": "จุดชมวิวทะเล",

    "peak": "ยอดเขา",
    "mist_view": "จุดชมวิวทะเลหมอก",
    "cliff": "หน้าผาสูง",
    "valley": "หุบเขาลึก",
    "mountain_trail": "เส้นทางขึ้นเขา",

    "rainforest": "ป่าดิบชื้น",
    "waterfall": "น้ำตกธรรมชาติ",
    "national_park": "อุทยานแห่งชาติ",
    "nature_trail": "เส้นทางศึกษาธรรมชาติ",
    "wildlife_zone": "พื้นที่อนุรักษ์สัตว์ป่า",

    "temple": "วัดสำคัญ",
    "heritage": "โบราณสถาน",
    "old_town": "เมืองเก่า",
    "cultural_site": "แหล่งมรดก",
    "architecture": "สถาปัตยกรรม",

    "landmark": "แลนด์มาร์กเมือง",
    "business_area": "ย่านธุรกิจ",
    "walking_street": "ถนนคนเดิน",
    "cafe": "ย่านคาเฟ่",
    "shopping_center": "ศูนย์การค้า",

    "food_market": "ตลาดอาหาร",
    "local_restaurant": "ร้านอาหารท้องถิ่น",
    "seafood": "ร้านอาหารทะเล",
    "dessert": "ร้านของหวาน",
    "famous_food": "ร้านอาหารชื่อดัง",

    "wellness_resort": "รีสอร์ทสุขภาพ",
    "hot_spring": "บ่อน้ำพุร้อน",
    "meditation": "สถานปฏิบัติธรรม",
    "spa": "สปาธรรมชาติ",
    "peaceful_place": "สถานที่เงียบสงบ",

    "night_market": "ตลาดกลางคืน",
    "night_walking_street": "ถนนคนเดินกลางคืน",
    "bar_area": "ย่านบาร์",
    "club_area": "ย่านคลับ",
    "live_music": "แหล่งแสดงดนตรีสด",

    "art_museum": "พิพิธภัณฑ์ศิลปะ",
    "gallery": "แกลเลอรี่",
    "street_art": "งาน street art",
    "design_center": "ศูนย์ออกแบบ",
    "exhibition": "นิทรรศการ",

    "village": "หมู่บ้านชุมชน",
    "farm": "ฟาร์มเกษตร",
    "local_market": "ตลาดพื้นบ้าน",
    "local_life": "วิถีชาวบ้าน",
    "community_tourism": "แหล่งท่องเที่ยวชุมชน",
}

ACTIVITY_LABEL_MAP = {
    "deep_diving": "ดำน้ำลึก",
    "snorkeling": "ดำน้ำตื้น",
    "kayaking": "พายคายัค",
    "jet_ski": "เจ็ตสกี",
    "rafting": "ล่องแพ",

    "trekking": "เดินป่า",
    "camping": "ตั้งแคมป์",
    "tent": "กางเต็นท์",
    "trail_explore": "สำรวจเส้นทาง",
    "wildlife": "ดูสัตว์ป่า",

    "landscape_photo": "ถ่ายภาพวิว",
    "portrait_photo": "ถ่ายภาพบุคคล",
    "night_photo": "ถ่ายภาพกลางคืน",
    "day_photo": "ถ่ายภาพกลางวัน",
    "nature_photo": "ถ่ายภาพธรรมชาติ",

    "zipline": "โหนสลิง",
    "bungee": "บันจี้จัมพ์",
    "rock_climb": "ปีนหน้าผา",
    "skywalk": "เดิน skywalk",
    "rope_course": "rope course",

    "market_walk": "เดินตลาด",
    "souvenir": "ซื้อของฝาก",
    "mall": "เดินห้างสรรพสินค้า",
    "night_market_walk": "เดินตลาดกลางคืน",
    "otop": "เลือกซื้อสินค้า OTOP",

    "workshop": "เข้าร่วมเวิร์กชอป",
    "cooking_class": "เรียนทำอาหาร",
    "art_class": "เรียนศิลปะ",
    "culture_class": "เรียนวัฒนธรรม",
    "local_skill": "เรียนทักษะท้องถิ่น",
}