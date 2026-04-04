import os
import requests
from fastapi import HTTPException

TYPHOON_API_KEY = os.getenv("TYPHOON_API_KEY")
TYPHOON_API_BASE = "https://api.opentyphoon.ai/v1/chat/completions"


def call_typhoon_api(prompt: str) -> str:
    headers = {
        "Authorization": f"Bearer {TYPHOON_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": "typhoon-v2.5-30b-a3b-instruct",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a Thailand travel planner. "
                    "Return only valid JSON array. "
                    "No markdown. No explanation. "
                    "Respect exact requested number of plans."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "max_tokens": 12000,
        "temperature": 0.05,
        "top_p": 0.9,
        "response_format": {"type": "json_object"},
    }

    resp = requests.post(TYPHOON_API_BASE, headers=headers, json=payload, timeout=(15, 300))

    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=f"Typhoon API error: {resp.text}")

    data = resp.json()

    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise HTTPException(status_code=500, detail=f"ไม่พบผลลัพธ์ที่สมบูรณ์จาก Typhoon API: {data}")