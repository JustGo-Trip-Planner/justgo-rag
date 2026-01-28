import os
import requests
from fastapi import HTTPException

TYPHOON_API_KEY = os.getenv("TYPHOON_API_KEY")
TYPHOON_API_BASE = "https://api.opentyphoon.ai/v1/chat/completions"

def call_typhoon_api(prompt: str) -> str:
    url = TYPHOON_API_BASE
    headers = {
        "Authorization": f"Bearer {TYPHOON_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "typhoon-v2.5-30b-a3b-instruct",
        "messages": [
            {"role": "system", "content": "You are a travel planning assistant. Do not parse example JSON in the prompt. Return only valid JSON arrays following the structure."},
            {"role": "user", "content": prompt}
        ],
        "max_tokens": 8192,
        "temperature": 0.5,
        "top_p": 0.9
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=90)
    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=f"Typhoon API error: {resp.text}")
    
    data = resp.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as e:
        raise HTTPException(status_code=500, detail=f"ไม่พบ JSON ที่สมบูรณ์จาก Typhoon API: {data}")
