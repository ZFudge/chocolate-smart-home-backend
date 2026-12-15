import logging
import traceback

from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import NoResultFound

from src import crud, schemas
from src.streams.device_update_handler import device_update_handler
from src.utils import is_online

logger = logging.getLogger(__name__)

device_router = APIRouter(prefix="/devices")


@device_router.get("/", response_model=tuple[schemas.DeviceFrontend, ...])
async def get_devices():
    try:
        devices = crud.get_devices()
        devices_list = []
        for d in devices:
            plugin = d.get("plugin")
            if plugin is not None:
                del plugin["id"]
                del plugin["mqtt_id"]

            tag_ids = d.get("tag_ids")
            if tag_ids:
                # tag_ids is JSON cast to string
                tag_ids = eval(tag_ids)

            last_seen = d.get("last_seen")
            last_update_sent = d.get("last_update_sent")
            online = await is_online(d)

            devices_list.append(
                schemas.DeviceFrontend(
                    mqtt_id=d["mqtt_id"],
                    name=d["name"],
                    remote_name=d["remote_name"],
                    device_type_name=d["device_type_name"],
                    tags=tag_ids,
                    reboots=d["reboots"],
                    last_seen=str(last_seen.astimezone()) if last_seen else None,
                    last_update_sent=(
                        str(last_update_sent.astimezone()) if last_update_sent else None
                    ),
                    plugin=plugin,
                    online=online,
                )
            )
        return tuple(devices_list)
    except Exception:
        logger.error("Failed to get devices.")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail="Failed to get devices.")


@device_router.get(
    "/with_plugin_data/{mqtt_id}", response_model=tuple[schemas.DeviceFrontend, ...]
)
async def get_device_with_plugin_data(mqtt_id: int):
    try:
        devices = crud.get_device_with_plugin_data(mqtt_id)
        logger.info(f"{devices=}")
        devices_list = []
        for d in devices:
            plugin = d.get("plugin")
            if plugin is not None:
                del plugin["id"]
                del plugin["mqtt_id"]

            tag_ids = d.get("tag_ids")
            if tag_ids:
                # tag_ids is JSON cast to string
                tag_ids = eval(tag_ids)

            last_seen = d.get("last_seen")
            last_update_sent = d.get("last_update_sent")
            online = await is_online(d)

            devices_list.append(
                schemas.DeviceFrontend(
                    mqtt_id=d["mqtt_id"],
                    name=d["name"],
                    remote_name=d["remote_name"],
                    device_type_name=d["device_type_name"],
                    tags=tag_ids,
                    reboots=d["reboots"],
                    last_seen=str(last_seen.astimezone()) if last_seen else None,
                    last_update_sent=(
                        str(last_update_sent.astimezone()) if last_update_sent else None
                    ),
                    plugin=plugin,
                    online=online,
                )
            )
        return tuple(devices_list)
    except Exception:
        logger.error(
            "Error getting device %s with plugin data: %s" % mqtt_id,
        )
        logger.error(
            traceback.format_exc(),
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get device of id {mqtt_id} with plugin data.",
        )


@device_router.get("/{mqtt_id}", response_model=schemas.DeviceFrontend | None)
async def get_device_by_id(mqtt_id: int):
    try:
        device = crud.get_device_by_id(mqtt_id)
        if device is None:
            return None
        fe_schema = schemas.device_mod_obj_to_frontend_schema(device)
        fe_schema.online = await is_online(device)
        return fe_schema
    except Exception:
        logger.error("Failed to get device with mqtt id %s." % mqtt_id)
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500, detail="Failed to get device with mqtt id %s." % mqtt_id
        )


@device_router.delete("/{mqtt_id}", response_model=None, status_code=204)
async def delete_device(mqtt_id: int):
    try:
        crud.delete_device(mqtt_id)
    except NoResultFound as e:
        raise HTTPException(status_code=500, detail=str(e.args[0]))
    except Exception:
        logger.error("Error deleting device with mqtt id %s" % mqtt_id)
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500, detail="Failed to delete device with mqtt id %s." % mqtt_id
        )


@device_router.patch("/{mqtt_id}", response_model=schemas.DeviceFrontend)
async def patch_device(mqtt_id: int, patch_device: schemas.DevicePatch):
    try:
        patched_device = crud.patch_device(mqtt_id, patch_device)
        if patched_device is None:
            raise ValueError
        fe_schema = schemas.device_mod_obj_to_frontend_schema(patched_device)
        fe_schema.online = await is_online(patched_device)
        return fe_schema
    except NoResultFound as e:
        raise HTTPException(status_code=500, detail=str(e.args[0]))
    except Exception:
        logger.error("Error patching device with mqtt id %s" % mqtt_id)
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail="Failed to patch device with mqtt id %s." % mqtt_id,
        )


@device_router.post("/")
async def post_device(post_device: schemas.WebsocketMessage):
    try:
        update_resp = await device_update_handler(
            post_device.model_dump(), is_http_request=True
        )
        if update_resp is not None:
            if isinstance(post_device.mqtt_id, list):
                fe_schemas = []
                for i, d in enumerate(crud.get_devices_by_ids(post_device.mqtt_id)):
                    fe_schema = schemas.device_mod_obj_to_frontend_schema(d)
                    fe_schema.plugin = update_resp[i]
                    fe_schemas.append(fe_schema)
                return fe_schemas
            device = crud.get_device_by_id(post_device.mqtt_id)
            device_schema = schemas.device_mod_obj_to_frontend_schema(device)
            device_schema.plugin = update_resp
            return device_schema
    except NoResultFound as e:
        raise HTTPException(status_code=500, detail=str(e.args[0]))
    except Exception:
        logger.error(
            "Error handling posted device update with mqtt id %s" % post_device.mqtt_id
        )
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail="Failed to patch device with mqtt id %s." % post_device.mqtt_id,
        )
