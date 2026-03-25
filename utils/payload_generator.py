import random
from datetime import datetime, timedelta

PROVINCES = {
    "เชียงใหม่": {
        "interests": ["ธรรมชาติ", "วัด", "จุดเช็คอิน", "ช็อปปิ้ง", "แหล่งประวัติศาสตร์"],
        "activity_map": {
            "ธรรมชาติ": ["เดินป่า", "ถ่ายภาพ", "เชิงการเรียนรู้"],
            "วัด": ["ถ่ายภาพ", "เชิงการเรียนรู้"],
            "จุดเช็คอิน": ["ถ่ายภาพ"],
            "ช็อปปิ้ง": ["ซื้อของฝาก"],
            "แหล่งประวัติศาสตร์": ["เชิงการเรียนรู้", "ถ่ายภาพ"],
        },
    },
    "กรุงเทพ": {
        "interests": ["แหล่งประวัติศาสตร์", "วัด", "สวนสาธารณะ", "จุดเช็คอิน", "ช็อปปิ้ง"],
        "activity_map": {
            "แหล่งประวัติศาสตร์": ["เชิงการเรียนรู้", "ถ่ายภาพ"],
            "วัด": ["เชิงการเรียนรู้", "ถ่ายภาพ"],
            "สวนสาธารณะ": ["ถ่ายภาพ"],
            "จุดเช็คอิน": ["ถ่ายภาพ"],
            "ช็อปปิ้ง": ["ซื้อของฝาก"],
        },
    },
    "ขอนแก่น": {
        "interests": ["วัด", "แหล่งประวัติศาสตร์", "สวนสาธารณะ", "จุดเช็คอิน", "ช็อปปิ้ง"],
        "activity_map": {
            "วัด": ["เชิงการเรียนรู้", "ถ่ายภาพ"],
            "แหล่งประวัติศาสตร์": ["เชิงการเรียนรู้", "ถ่ายภาพ"],
            "สวนสาธารณะ": ["ถ่ายภาพ"],
            "จุดเช็คอิน": ["ถ่ายภาพ"],
            "ช็อปปิ้ง": ["ซื้อของฝาก"],
        },
    },
    "ชลบุรี": {
        "interests": ["ธรรมชาติ", "จุดเช็คอิน", "วัด", "ช็อปปิ้ง", "สวนสาธารณะ"],
        "activity_map": {
            "ธรรมชาติ": ["กิจกรรมทางน้ำ", "ถ่ายภาพ"],
            "จุดเช็คอิน": ["ถ่ายภาพ"],
            "วัด": ["เชิงการเรียนรู้", "ถ่ายภาพ"],
            "ช็อปปิ้ง": ["ซื้อของฝาก"],
            "สวนสาธารณะ": ["ถ่ายภาพ"],
        },
    },
    "กาญจนบุรี": {
        "interests": ["ธรรมชาติ", "แหล่งประวัติศาสตร์", "วัด", "จุดเช็คอิน", "สวนสาธารณะ"],
        "activity_map": {
            "ธรรมชาติ": ["เดินป่า", "ผจญภัย", "ถ่ายภาพ"],
            "แหล่งประวัติศาสตร์": ["เชิงการเรียนรู้", "ถ่ายภาพ"],
            "วัด": ["เชิงการเรียนรู้", "ถ่ายภาพ"],
            "จุดเช็คอิน": ["ถ่ายภาพ"],
            "สวนสาธารณะ": ["ถ่ายภาพ"],
        },
    },
    "ภูเก็ต": {
        "interests": ["ธรรมชาติ", "จุดเช็คอิน", "ช็อปปิ้ง", "วัด", "สวนสาธารณะ"],
        "activity_map": {
            "ธรรมชาติ": ["กิจกรรมทางน้ำ", "ถ่ายภาพ"],
            "จุดเช็คอิน": ["ถ่ายภาพ"],
            "ช็อปปิ้ง": ["ซื้อของฝาก"],
            "วัด": ["เชิงการเรียนรู้", "ถ่ายภาพ"],
            "สวนสาธารณะ": ["ถ่ายภาพ"],
        },
    },
}

GROUP_TYPES = ["เที่ยวคนเดียว", "เพื่อน"]

BUDGET_OPTIONS = [
    {"budget_type": "ประหยัด", "budget_amount": 5000},
    {"budget_type": "หรูหรา", "budget_amount": 10000},
]


def get_random_3day_range(start_date_str: str = "2025-12-01"):
    start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
    end_date = start_date + timedelta(days=2)
    return start_date.isoformat(), end_date.isoformat()


def pick_two_interests(province: str):
    interests = PROVINCES[province]["interests"]
    return random.sample(interests, 2)


def pick_two_activities(province: str, selected_interests: list[str]):
    activity_map = PROVINCES[province]["activity_map"]

    candidate_activities = []
    for interest in selected_interests:
        candidate_activities.extend(activity_map.get(interest, []))

    candidate_activities = list(set(candidate_activities))

    if len(candidate_activities) >= 2:
        return random.sample(candidate_activities, 2)

    if len(candidate_activities) == 1:
        return candidate_activities + [candidate_activities[0]]

    fallback = ["ถ่ายภาพ", "เชิงการเรียนรู้"]
    return fallback


def generate_payload(
    province: str | None = None,
    group_type: str | None = None,
    budget_type: str | None = None,
    start_date: str = "2025-12-01",
):
    if province is None:
        province = random.choice(list(PROVINCES.keys()))

    if group_type is None:
        group_type = random.choice(GROUP_TYPES)

    if budget_type is None:
        budget = random.choice(BUDGET_OPTIONS)
    else:
        budget = next(
            b for b in BUDGET_OPTIONS
            if b["budget_type"] == budget_type
        )

    start_date_final, end_date_final = get_random_3day_range(start_date)
    interests = pick_two_interests(province)
    activities = pick_two_activities(province, interests)

    payload = {
        "province": province,
        "start_date": start_date_final,
        "end_date": end_date_final,
        "group_type": group_type,
        "interests": interests,
        "activities": activities,
        "budget_type": budget["budget_type"],
        "budget_amount": budget["budget_amount"],
    }
    return payload


def generate_all_cases(start_date: str = "2025-12-01"):
    all_payloads = []

    for province in PROVINCES.keys():
        for group_type in GROUP_TYPES:
            for budget in BUDGET_OPTIONS:
                interests = pick_two_interests(province)
                activities = pick_two_activities(province, interests)
                start_date_final, end_date_final = get_random_3day_range(start_date)

                payload = {
                    "province": province,
                    "start_date": start_date_final,
                    "end_date": end_date_final,
                    "group_type": group_type,
                    "interests": interests,
                    "activities": activities,
                    "budget_type": budget["budget_type"],
                    "budget_amount": budget["budget_amount"],
                }
                all_payloads.append(payload)

    return all_payloads