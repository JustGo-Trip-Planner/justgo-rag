# api/typhoon.py
import os
import time
import requests

TYPHOON_URL = os.getenv("TYPHOON_URL", "").strip()
TYPHOON_KEY = os.getenv("TYPHOON_API_KEY", "").strip()
TYPHOON_TIMEOUT = int(os.getenv("TYPHOON_TIMEOUT", "240"))

def call_typhoon_api(prompt: str) -> str:
    if not TYPHOON_URL or not TYPHOON_KEY:
        raise RuntimeError("Missing TYPHOON_URL or TYPHOON_API_KEY in .env")

    headers = {
        "Authorization": f"Bearer {TYPHOON_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "prompt": prompt,
    }

    last_err = None
    for attempt in range(1, 4):
        try:
            r = requests.post(
                TYPHOON_URL,
                headers=headers,
                json=payload,
                timeout=(15, TYPHOON_TIMEOUT),
            )
            r.raise_for_status()
            data = r.json()
            return data.get("text") or data.get("result") or str(data)
        except Exception as e:
            last_err = e
            time.sleep(2 * attempt)

    raise RuntimeError(f"Typhoon failed after retries: {last_err}")
