import os
import time
import random
import requests
from fastapi import HTTPException

TYPHOON_API_KEY = os.getenv("TYPHOON_API_KEY")
TYPHOON_API_BASE = "https://api.opentyphoon.ai/v1/chat/completions"

session = requests.Session()

def call_typhoon_api(prompt: str) -> str:
    if not TYPHOON_API_KEY:
        raise HTTPException(status_code=500, detail="Missing TYPHOON_API_KEY")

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
                    "You are a travel planner. "
                    "Return ONLY valid JSON array. "
                    "No explanation. No markdown."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        # 🔥 ลดจาก 8192 → 3072
        "max_tokens": 3072,
        "temperature": 0.4,
        "top_p": 0.9,
    }

    timeout = (10, 60)  # connect 10s, read 60s
    max_attempts = 3

    for attempt in range(1, max_attempts + 1):
        try:
            resp = session.post(
                TYPHOON_API_BASE,
                headers=headers,
                json=payload,
                timeout=timeout,
            )

            if resp.status_code in (429, 500, 502, 503, 504):
                if attempt == max_attempts:
                    raise HTTPException(status_code=resp.status_code, detail=resp.text)
                time.sleep(2 ** attempt + random.random())
                continue

            if resp.status_code != 200:
                raise HTTPException(status_code=resp.status_code, detail=resp.text)

            data = resp.json()
            return data["choices"][0]["message"]["content"]

        except (requests.Timeout, requests.ConnectionError) as e:
            if attempt == max_attempts:
                raise HTTPException(status_code=504, detail=f"Typhoon timeout: {str(e)}")
            time.sleep(2 ** attempt + random.random())

    raise HTTPException(status_code=504, detail="Typhoon failed after retries")