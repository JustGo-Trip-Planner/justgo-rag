import json
import hashlib
import os
import redis
from datetime import timedelta
from typing import Any, Optional
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

def make_cache_key(prefix: str, payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"{prefix}:{digest}"

def cache_get_json(key: str) -> Optional[Any]:
    value = redis_client.get(key)
    if not value:
        return None
    return json.loads(value)

def cache_set_json(key: str, value: Any, ttl_days: int = 1) -> None:
    redis_client.setex(key, timedelta(days=ttl_days), json.dumps(value, ensure_ascii=False, default=str))