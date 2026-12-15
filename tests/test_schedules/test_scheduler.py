import datetime as dt
from unittest.mock import call, patch

import pytest

from src.scheduler import crud, schemas


def test_create_cron_job_creates_and_returns_new_job(populated_test_db):
    schema = schemas.JobToSchedule(
        job_id="cron-test",
        device_type_name="TEST_DEVICE_TYPE_NAME_1",
        mqtt_ids=[123],
        message_kvp=schemas.KVP(
            key="test",
            value=True,
        ),
        trigger_kwargs={
            "minute": "*/3",
            "trigger": "cron",
        },
    )
    job = crud.create_job(schema)
    assert job is not None
    assert job.job_id == "cron-test"
    assert job.device_type_id == 1
    assert len(job.devices) == 1
    assert job.devices[0].mqtt_id == 123
    assert job.message_kvp == {
        "key": "test",
        "value": True,
    }
    assert job.trigger_kwargs == {
        "minute": "*/3",
        "trigger": "cron",
    }
    assert job.active is True


def test_create_date_job_creates_and_returns_new_job(populated_test_db):
    schema = schemas.JobToSchedule(
        job_id="date-test",
        device_type_name="TEST_DEVICE_TYPE_NAME_1",
        mqtt_ids=[123],
        message_kvp=schemas.KVP(
            key="test",
            value=True,
        ),
        trigger_kwargs={
            "trigger": "date",
            "run_date": "2027-01-01 00:00:00",
        },
    )
    job = crud.create_job(schema)
    assert job is not None
    assert job.job_id == "date-test"
    assert job.device_type_id == 1
    assert len(job.devices) == 1
    assert job.devices[0].mqtt_id == 123
    assert job.message_kvp == {
        "key": "test",
        "value": True,
    }
    assert job.trigger_kwargs == {
        "trigger": "date",
        "run_date": "2027-01-01 00:00:00",
    }
    assert job.active is True


def test_create_job_invalid_device_type_name_raises_error(populated_test_db):
    schema = schemas.JobToSchedule(
        job_id="test",
        name="Test Job",
        device_type_name="INVALID_DEVICE_TYPE_NAME",
        mqtt_ids=[123],
        message_kvp=schemas.KVP(
            key="test",
            value=True,
        ),
        trigger_kwargs={
            "minute": "*/3",
            "trigger": "cron",
        },
        active=True,
    )
    with pytest.raises(ValueError):
        crud.create_job(schema)


def test_create_job_invalid_mqtt_ids_raises_error(populated_test_db):
    schema = schemas.JobToSchedule(
        job_id="test",
        device_type_name="TEST_DEVICE_TYPE_NAME_1",
        mqtt_ids=[123, 456],
        message_kvp=schemas.KVP(
            key="test",
            value=True,
        ),
        trigger_kwargs={
            "trigger": "date",
            "run_date": "2027-01-01 00:00:00",
        },
        active=True,
    )
    with pytest.raises(ValueError):
        crud.create_job(schema)


def test_get_jobs_returns_job(populated_test_db):
    jobs = crud.get_jobs()
    assert jobs is not None
    assert len(jobs) == 2
    assert jobs[0].job_id == "test_job_id_cron"
    assert jobs[0].name == "Test Job Cron"
    assert jobs[0].active is True
    assert jobs[0].trigger_kwargs == {
        "minute": "*/3",
        "trigger": "cron",
    }
    assert jobs[0].message_kvp == {
        "key": "test_key",
        "value": True,
    }
    assert jobs[1].job_id == "test_job_id_interval"
    assert jobs[1].name == "Test Job Interval"
    assert jobs[1].active is True
    assert jobs[1].trigger_kwargs == {
        "days": 1,
        "start_date": "2026-01-01 04:20:00",
        "trigger": "interval",
    }
    assert jobs[1].message_kvp == {
        "key": "test_key",
        "value": True,
    }


def test_load_jobs_from_db_schedules_jobs_from_db(
    populated_test_db, job_loaded_scheduler
):
    job = job_loaded_scheduler.get_job("test_job_id_cron")
    assert job is not None
    assert job.id == "test_job_id_cron"


def test_get_job_by_id_returns_job(populated_test_db):
    job = crud.get_job_by_id("test_job_id_cron")
    assert job is not None
    assert job.job_id == "test_job_id_cron"
    assert job.name == "Test Job Cron"


def test_delete_job_by_id_deletes_job(populated_test_db, job_loaded_scheduler):
    crud.delete_job_by_id("test_job_id_cron")
    assert crud.get_job_by_id("test_job_id_cron") is None
    assert len(crud.get_jobs()) == 1


def test_delete_job_by_id_invalid_id_does_not_raise_error(populated_test_db):
    with patch("src.scheduler.crud.logger.warning") as mock_logger:
        crud.delete_job_by_id("INVALID_JOB_ID")
        mock_logger.assert_has_calls(
            [
                call(
                    "Job INVALID_JOB_ID not found in scheduler: 'No job by the id of INVALID_JOB_ID was found'"
                ),
                call("Job INVALID_JOB_ID not found in database"),
            ]
        )


def test_update_job_by_id_updates_cron_job(populated_test_db, job_loaded_scheduler):
    updated_job = schemas.UpdateJob(
        job_id="test_job_id_cron",
        name="New Test Job Name",
        device_type_name="TEST_DEVICE_TYPE_NAME_1",
        mqtt_ids=[234, 345],
        message_kvp=schemas.KVP(
            key="test_key_2",
            value=5,
        ),
        trigger_kwargs={
            "minute": "*",
            "trigger": "cron",
        },
        active=False,
    )
    job = crud.update_job_by_id("test_job_id_cron", updated_job)
    assert job is not None
    assert job.name == "New Test Job Name"
    assert job.device_type_id == 1
    assert [d.mqtt_id for d in job.devices] == [345, 234]
    assert job.message_kvp == {
        "key": "test_key_2",
        "value": 5,
    }
    assert job.trigger_kwargs == {
        "minute": "*",
        "trigger": "cron",
    }
    assert job.active is False


def test_update_job_by_id_updates_interval_job(populated_test_db, job_loaded_scheduler):
    updated_job = schemas.UpdateJob(
        job_id="test_job_id_interval",
        name="New Test Job Interval Name",
        device_type_name="TEST_DEVICE_TYPE_NAME_1",
        mqtt_ids=[234, 345],
        message_kvp=schemas.KVP(
            key="test_key_2",
            value=5,
        ),
        trigger_kwargs={
            "interval": "12:34",
            "trigger": "interval",
        },
        active=False,
    )
    job = crud.update_job_by_id("test_job_id_interval", updated_job)
    assert job is not None
    assert job.name == "New Test Job Interval Name"
    assert job.device_type_id == 1
    assert [d.mqtt_id for d in job.devices] == [345, 234]
    assert job.message_kvp == {
        "key": "test_key_2",
        "value": 5,
    }
    start_date = dt.datetime.fromisoformat(dt.date.today().isoformat() + " 12:34")
    if start_date < dt.datetime.now():
        start_date += dt.timedelta(days=1)
    assert job.trigger_kwargs == {
        "days": 1,
        "start_date": str(start_date),
        "trigger": "interval",
    }
    assert job.active is False
