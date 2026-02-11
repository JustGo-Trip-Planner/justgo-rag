# typhoon.py
import os
import time
import requests

TYPHOON_API_URL = os.getenv("TYPHOON_API_URL", "https://api.opentyphoon.ai/v1/chat/completions")
TYPHOON_API_KEY = os.getenv("TYPHOON_API_KEY") or os.getenv("TYPHOON_KEY") or os.getenv("OPENTYPHOON_API_KEY")
TYPHOON_MODEL = os.getenv("TYPHOON_MODEL", "scb10x/llama3.2-typhoon2-1b-instruct")

def call_typhoon_api(prompt: str, timeout: int = 180, max_retries: int = 3) -> str:
    """
    Robust Typhoon call:
    - higher timeout (default 180s)
    - retry with exponential backoff on network/timeouts/5xx
    """
    if not TYPHOON_API_KEY:
        raise RuntimeError("Missing TYPHOON_API_KEY in environment (.env)")

    headers = {
        "Authorization": f"Bearer {TYPHOON_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": TYPHOON_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
        "max_tokens": 2048,
    }

    last_err = None
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.post(TYPHOON_API_URL, headers=headers, json=payload, timeout=timeout)
            if resp.status_code >= 500:
                raise RuntimeError(f"Typhoon 5xx: {resp.status_code} {resp.text[:200]}")
            if resp.status_code >= 400:
                raise RuntimeError(f"Typhoon 4xx: {resp.status_code} {resp.text[:200]}")

            data = resp.json()
            # รองรับรูปแบบ OpenAI-like
            return data["choices"][0]["message"]["content"]

        except (requests.Timeout, requests.ConnectionError) as e:
            last_err = e
            # backoff: 2s, 4s, 8s...
            sleep_s = 2 ** attempt
            time.sleep(sleep_s)
        except Exception as e:
            last_err = e
            # retry ได้เหมือนกัน
            sleep_s = 2 ** attempt
            time.sleep(sleep_s)

    raise RuntimeError(f"Typhoon API failed after {max_retries} retries: {last_err}")
