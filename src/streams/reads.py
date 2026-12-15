import asyncio
import logging
import traceback

from src import dependencies

from . import stream_names
from .device_update_handler import device_update_handler

logger = logging.getLogger(__name__)


def _get_handle_reads():
    last_id = "$"

    async def _handle_reads():
        nonlocal last_id
        messages = await dependencies.redis_session.get().xread(
            {stream_names.BACKEND_STREAM_NAME: last_id},
            count=1,
            block=1000,
        )
        if messages:
            logger.info(f"Received messages: {messages}")
            for stream_name, message_list in messages:
                logger.info(f"Stream name: {stream_name}")
                try:
                    for message_id, message_data in message_list:
                        logger.info(
                            f"Received message ID: {message_id}, Data: {message_data}"
                        )
                        last_id = message_id  # Update the last received ID
                        await device_update_handler(message_data)
                except Exception:
                    logger.error("Error handling messages: %s" % traceback.format_exc())
                    await asyncio.sleep(1)

    return _handle_reads


async def handle_reads():  # pragma: no cover
    _handle_reads = _get_handle_reads()
    while True:
        try:
            await _handle_reads()
        except KeyboardInterrupt:
            break
