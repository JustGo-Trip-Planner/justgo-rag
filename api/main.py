from dotenv import load_dotenv
import os
import sys
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.append(PROJECT_ROOT)

from api.status import create_job, get_job_status
from api.worker import run_generate_plan_job
from api.plan_service import generate_plan_service
from api.schemas import GeneratePlanRequest

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

print("✅ FastAPI app initialized.")

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.post("/api/plan/generate")
def generate_plan(payload: GeneratePlanRequest):
    try:
        return generate_plan_service(payload)
    except HTTPException:
        raise
    except Exception as e:
        print("❌ ERROR:", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/plan/generate/start")
def start_generate_plan(payload: GeneratePlanRequest, background_tasks: BackgroundTasks):
    job_id = create_job()
    background_tasks.add_task(run_generate_plan_job, job_id, payload)
    return {
        "job_id": job_id,
        "status": "queued",
        "progress": 0,
        "message": "เริ่มสร้างแผนการเดินทาง",
    }

@app.get("/api/plan/generate/status/{job_id}")
def get_generate_plan_status(job_id: str):
    job = get_job_status(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="ไม่พบ job นี้")
    return job

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
