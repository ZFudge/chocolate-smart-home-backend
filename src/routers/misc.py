import datetime as dt
import logging
import traceback

from fastapi import APIRouter, HTTPException

from src.dependencies import (
    db_session,
    mqtt_client_session,
)
from src.pubsub import request_all_devices_data
from src.utils import get_request_all_device_data_last_sent_as_dt

misc_router = APIRouter()

logger = logging.getLogger(__name__)


@misc_router.head(
    "/broadcast_request_devices_state/", response_model=None, status_code=204
)
async def broadcast_request_devices_state():
    try:
        request_all_devices_data()
    except Exception:
        logger.error("Error broadcasting request for all device data.")
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500, detail="Error broadcasting request for all device data."
        )


@misc_router.get(
    "/request_all_device_data_last_sent/",
)
async def request_all_device_data_last_sent():
    try:
        last_sent_dt = await get_request_all_device_data_last_sent_as_dt()
        return (
            last_sent_dt.astimezone() if isinstance(last_sent_dt, dt.datetime) else None
        )
    except Exception:
        logger.error("Error getting last sent time for request all device data.")
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail="Error getting last sent time for request all device data.",
        )


@misc_router.get("/healthcheck")
def health_check():
    if (
        not mqtt_client_session.get().is_connected()
        # TODO: add redis healthcheck
        or not db_session.get().is_active
    ):
        raise HTTPException(status_code=500)
