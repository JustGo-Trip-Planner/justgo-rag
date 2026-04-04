import json
import uuid
from datetime import timedelta
from api.cache import redis_client

JOB_TTL_SECONDS = 60 * 30  # 30 นาที

def create_job() -> str:
    job_id = str(uuid.uuid4())
    set_job_status(
        job_id,
        {
            "job_id": job_id,
            "status": "queued",
            "step": "queued",
            "message": "กำลังเตรียมงาน",
            "progress": 0,
            "result": None,
            "error": None,
        },
    )
    return job_id

def set_job_status(job_id: str, payload: dict):
    redis_client.setex(
        f"trip_job:{job_id}",
        timedelta(seconds=JOB_TTL_SECONDS),
        json.dumps(payload, ensure_ascii=False, default=str),
    )

def get_job_status(job_id: str):
    raw = redis_client.get(f"trip_job:{job_id}")
    if not raw:
        return None
    return json.loads(raw)