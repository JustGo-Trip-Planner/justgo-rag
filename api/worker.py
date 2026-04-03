from fastapi import HTTPException
from api.status import set_job_status
from api.plan_service import generate_plan_service

def run_generate_plan_job(job_id: str, payload):
    try:
        set_job_status(job_id, {
            "job_id": job_id,
            "status": "running",
            "step": "validating",
            "message": "กำลังตรวจสอบข้อมูลการเดินทาง",
            "progress": 5,
            "result": None,
            "error": None,
        })

        result = generate_plan_service(payload, job_id=job_id)

        set_job_status(job_id, {
            "job_id": job_id,
            "status": "completed",
            "step": "completed",
            "message": "สร้างแผนสำเร็จ",
            "progress": 100,
            "result": result,
            "error": None,
        })

    except HTTPException as e:
        set_job_status(job_id, {
            "job_id": job_id,
            "status": "failed",
            "step": "failed",
            "message": "เกิดข้อผิดพลาดระหว่างสร้างแผน",
            "progress": 100,
            "result": None,
            "error": str(e.detail),
        })
    except Exception as e:
        set_job_status(job_id, {
            "job_id": job_id,
            "status": "failed",
            "step": "failed",
            "message": "เกิดข้อผิดพลาดระหว่างสร้างแผน",
            "progress": 100,
            "result": None,
            "error": str(e),
        })