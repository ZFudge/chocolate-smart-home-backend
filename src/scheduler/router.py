import logging
import traceback

from apscheduler.job import Job
from fastapi import APIRouter, HTTPException

from . import crud, model, schemas

scheduler_router = APIRouter(prefix="/scheduler")

logger = logging.getLogger("scheduler")


@scheduler_router.get("/")
def get_jobs():
    try:
        jobs: list[model.ApschedulerJobsNonSerializable | Job] = crud.get_jobs()
        return tuple(map(crud.serialize_job, jobs))
    except Exception:
        logger.error("Failed to get jobs.", traceback.format_exc())
        raise HTTPException(status_code=500, detail="Failed to get jobs.")


@scheduler_router.get("/{job_id}")
def get_job(job_id: str):
    try:
        job: model.ApschedulerJobsNonSerializable | Job | None = crud.get_job_by_id(
            job_id
        )
    except Exception:
        logger.error("Error getting scheduled job with id %s." % job_id)
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500, detail="Error getting scheduled job with id %s." % job_id
        )
    if job is None:
        raise HTTPException(
            status_code=404, detail="Job with id %s not found." % job_id
        )
    return crud.serialize_job(job)


@scheduler_router.post("/", response_model=schemas.JobResponse)
def create_job(new_job: schemas.JobToSchedule):
    try:
        job: model.ApschedulerJobsNonSerializable = crud.create_job(new_job)
        return crud.serialize_job(job)
    except Exception:
        logger.error("Error creating scheduled job %s." % new_job)
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail="Error creating scheduled job %s." % new_job,
        )


@scheduler_router.delete("/{job_id}", response_model=None, status_code=204)
def delete_job(job_id: str):
    try:
        crud.delete_job_by_id(job_id)
    except Exception:
        logger.error("Error deleting scheduled job with id %s." % job_id)
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500, detail="Error deleting scheduled job with id %s." % job_id
        )


@scheduler_router.put("/", response_model=schemas.JobResponse)
def update_job(updated_job: schemas.UpdateJob):
    try:
        job: model.ApschedulerJobsNonSerializable | None = crud.update_job_by_id(
            updated_job.job_id, updated_job
        )
    except Exception:
        logger.error("Error modifying scheduled job with id %s." % updated_job.job_id)
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail="Error modifying scheduled job with id %s." % updated_job.job_id,
        )
    if job is None:
        raise HTTPException(
            status_code=404, detail="Job with id %s not found." % updated_job.job_id
        )
    return crud.serialize_job(job)
