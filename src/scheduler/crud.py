import asyncio
import datetime as dt
import logging
import os

from apscheduler.job import Job
from apscheduler.jobstores.base import JobLookupError

from src import models
from src.crud.device_types import get_device_type_by_id, get_device_type_by_name
from src.crud.utils import commit_db_object
from src.dependencies import asyncio_event_loop, db_session, redis_session

from . import model, schemas
from .scheduler import scheduler as sched
from .utils import prepare_scheduler_kwargs, sanitize_scheduler_kwargs

logger = logging.getLogger("scheduler")


BACKEND_STREAM_NAME = os.getenv("BACKEND_STREAM_NAME")


def serialize_job(job: model.ApschedulerJobsNonSerializable) -> dict:
    """Serialize the job for API response"""
    if isinstance(job, model.ApschedulerJobsNonSerializable):
        # 'start_date' is used by 'interval' trigger
        if "start_date" in job.scheduler_kwargs:
            # start_date is only used on the backend
            # transform to 'interval' format expected by frontend
            interval = (
                job.scheduler_kwargs["start_date"].split(" ").pop().rpartition(":")[0]
            )
            job.scheduler_kwargs["interval"] = interval
            try:
                del job.scheduler_kwargs["start_date"]
                del job.scheduler_kwargs["days"]
            except KeyError:
                pass
        return schemas.JobResponse(
            job_id=job.job_id,
            name=job.name,
            device_type_id=job.device_type_id,
            mqtt_ids=[device.mqtt_id for device in job.devices],
            message_kvp=schemas.KVP(
                key=job.message_kvp["key"], value=job.message_kvp["value"]
            ),
            scheduler_kwargs=job.scheduler_kwargs,
            active=job.active,
        )


def schedule_memory_job(job: schemas.JobToSchedule) -> Job:
    if not job.scheduler_kwargs:
        return None
    message_data = {
        "device_type_name": job.device_type_name,
        "mqtt_id": str(job.mqtt_ids),
        "name": job.message_kvp.key,
        "value": str(job.message_kvp.value),
    }

    def func():
        asyncio.run_coroutine_threadsafe(
            redis_session.get().xadd(
                BACKEND_STREAM_NAME,
                message_data,
            ),
            asyncio_event_loop.get(),
        )

    prepared_scheduler_kwargs = prepare_scheduler_kwargs(job.scheduler_kwargs)
    scheduled_job = sched.add_job(
        func,
        id=job.job_id,
        jobstore="default",
        replace_existing=True,
        **prepared_scheduler_kwargs,  # type: ignore
    )
    if not job.active:
        sched.pause_job(scheduled_job.id)

    return scheduled_job


def schedule_job_from_db_obj(db_job: model.ApschedulerJobsNonSerializable) -> None:
    device_type = get_device_type_by_id(db_job.device_type_id)
    # 'start_date' is used by 'interval' trigger
    if "start_date" in db_job.scheduler_kwargs:
        start_date = dt.datetime.fromisoformat(db_job.scheduler_kwargs["start_date"])
        if start_date < dt.datetime.now():
            start_date += dt.timedelta(days=1)
        db_job.scheduler_kwargs["start_date"]
    job_data = schemas.JobToSchedule(
        job_id=db_job.job_id,
        device_type_name=device_type.name,
        mqtt_ids=[d.mqtt_id for d in db_job.devices],
        message_kvp=schemas.KVP(
            key=db_job.message_kvp["key"],
            value=db_job.message_kvp["value"],
        ),
        scheduler_kwargs=db_job.scheduler_kwargs,
        active=db_job.active,
    )
    schedule_memory_job(job_data)


def load_jobs_from_db():
    jobs = db_session.get().query(model.ApschedulerJobsNonSerializable).all()
    for job in jobs:
        schedule_job_from_db_obj(job)


def create_job(new_job: schemas.JobToSchedule) -> model.ApschedulerJobsNonSerializable:
    device_type = get_device_type_by_name(new_job.device_type_name)
    if device_type is None:
        raise ValueError(f"Device type {new_job.device_type_name} not found")
    devices = (
        db_session.get()
        .query(models.Device)
        .where(models.Device.mqtt_id.in_(new_job.mqtt_ids))
        .all()
    )
    if len(devices) != len(new_job.mqtt_ids):
        unknown_mqtt_ids = set(new_job.mqtt_ids) - {
            device.mqtt_id for device in devices
        }
        raise ValueError(f"Devices {unknown_mqtt_ids} not found")

    # Validate and sanitize scheduler kwargs
    new_job.scheduler_kwargs = sanitize_scheduler_kwargs(new_job.scheduler_kwargs)
    created_job = schedule_memory_job(new_job)
    if new_job.active is False:
        sched.pause_job(created_job.id)
    # 'start_date' is used by 'interval' trigger
    if "start_date" in new_job.scheduler_kwargs:
        # datetime objects are not serializable. store as string
        new_job.scheduler_kwargs["start_date"] = str(
            new_job.scheduler_kwargs["start_date"]
        )
    new_db_job = model.ApschedulerJobsNonSerializable(
        job_id=created_job.id,
        name=new_job.name,
        device_type_id=device_type.id,
        devices=devices,
        message_kvp={
            "key": new_job.message_kvp.key,
            "value": new_job.message_kvp.value,
        },
        scheduler_kwargs=new_job.scheduler_kwargs,
        active=new_job.active,
    )
    committed_new_db_job = commit_db_object(new_db_job)
    return committed_new_db_job


def get_job_by_id_from_db(job_id: str) -> model.ApschedulerJobsNonSerializable | None:
    job = (
        db_session.get()
        .query(model.ApschedulerJobsNonSerializable)
        .where(model.ApschedulerJobsNonSerializable.job_id == job_id)
        .one_or_none()
    )
    return job


def get_job_by_id(job_id: str) -> model.ApschedulerJobsNonSerializable | Job | None:
    job = get_job_by_id_from_db(job_id)
    if job is None:
        try:
            job = sched.get_job(job_id)
        except JobLookupError as e:
            logger.warning(f"Job {job_id} not found in scheduler: {e}")
            return None
    return job


def get_jobs() -> list[model.ApschedulerJobsNonSerializable | Job]:
    jobs = db_session.get().query(model.ApschedulerJobsNonSerializable).all()
    return jobs


def delete_job_by_id(job_id: str) -> None:
    try:
        sched.remove_job(job_id)
    except JobLookupError as e:
        logger.warning(f"Job {job_id} not found in scheduler: {e}")
    job = get_job_by_id_from_db(job_id)
    if job is None:
        logger.warning(f"Job {job_id} not found in database")
        return
    db = db_session.get()
    db.delete(job)
    db.commit()


def update_job_by_id(
    job_id: str, updated_job: schemas.UpdateJob
) -> model.ApschedulerJobsNonSerializable | None:
    job = get_job_by_id_from_db(job_id)
    if job is None:
        logger.warning(f"Job {job_id} not found in database")
        return
    job.active = updated_job.active
    job.name = updated_job.name
    job.message_kvp = {
        "key": updated_job.message_kvp.key,
        "value": updated_job.message_kvp.value,
    }
    job.scheduler_kwargs = updated_job.scheduler_kwargs
    device_type = get_device_type_by_id(job.device_type_id)
    job.devices = (
        db_session.get()
        .query(models.Device)
        .where(models.Device.mqtt_id.in_(updated_job.mqtt_ids))
        .all()
    )
    job_to_schedule = schemas.JobToSchedule(
        job_id=job_id,
        device_type_name=device_type.name,
        name=updated_job.name,
        active=updated_job.active,
        mqtt_ids=updated_job.mqtt_ids or [d.mqtt_id for d in job.devices],
        message_kvp=schemas.KVP(
            key=(
                updated_job.message_kvp.key
                if updated_job.message_kvp is not None
                else job.message_kvp["key"]
            ),
            value=(
                updated_job.message_kvp.value
                if updated_job.message_kvp is not None
                else job.message_kvp["value"]
            ),
        ),
        scheduler_kwargs=(
            updated_job.scheduler_kwargs
            if updated_job.scheduler_kwargs is not None
            else job.scheduler_kwargs
        ),
    )
    schedule_memory_job(job_to_schedule)
    committed_job = commit_db_object(job)
    return committed_job
