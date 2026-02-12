# api/typhoon.py
import os
import time
import requests

BASE_URL = os.getenv("TYPHOON_BASE_URL", "https://api.opentyphoon.ai/v1").rstrip("/")
API_KEY = os.getenv("OPENTYPHOON_API_KEY") or os.getenv("TYPHOON_API_KEY", "")
MODEL = os.getenv("TYPHOON_MODEL", "typhoon-v2.1-12b-instruct")
TIMEOUT = int(os.getenv("TYPHOON_TIMEOUT", "240"))

CHAT_URL = f"{BASE_URL}/chat/completions"

def call_typhoon_api(prompt: str) -> str:
    if not API_KEY:
        raise RuntimeError("Missing OPENTYPHOON_API_KEY (or TYPHOON_API_KEY) in .env")

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.4,
    }

    last_err = None
    for attempt in range(1, 4):
        try:
            resp = requests.post(
                CHAT_URL,
                headers=headers,
                json=payload,
                timeout=(15, TIMEOUT),
            )
            resp.raise_for_status()
            data = resp.json()

            # OpenAI-style response:
            # data["choices"][0]["message"]["content"]
            return data["choices"][0]["message"]["content"]

        except Exception as e:
            last_err = e
            time.sleep(2 * attempt)

    raise RuntimeError(f"Typhoon timeout/failed after retries: {last_err}")
