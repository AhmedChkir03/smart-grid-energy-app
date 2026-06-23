from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.routes.deps import get_current_user_id
from app.core.database import get_db
from app.schemas.device import DeviceCreate, DeviceOut, DeviceUpdate
from app.services.device_service import create_device, delete_device, get_device, list_devices, update_device
from app.services.zone_service import get_zone

router = APIRouter(prefix="/devices", tags=["devices"])


@router.get("", response_model=list[DeviceOut])
def devices_list(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[DeviceOut]:
    return list_devices(db, user_id)


@router.post("", response_model=DeviceOut, status_code=status.HTTP_201_CREATED)
def devices_create(
    payload: DeviceCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> DeviceOut:
    zone = get_zone(db, user_id, payload.zone_id)
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    return create_device(
        db,
        user_id,
        zone=zone,
        name=payload.name,
        quantity=payload.quantity,
        unit_power_w=payload.unit_power_w,
        hours_per_day=payload.hours_per_day,
    )


@router.put("/{device_id}", response_model=DeviceOut)
def devices_update(
    device_id: int,
    payload: DeviceUpdate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> DeviceOut:
    device = get_device(db, user_id, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    zone = None
    if payload.zone_id is not None:
        zone = get_zone(db, user_id, payload.zone_id)
        if not zone:
            raise HTTPException(status_code=404, detail="Zone not found")

    return update_device(
        db,
        device,
        zone=zone,
        name=payload.name,
        quantity=payload.quantity,
        unit_power_w=payload.unit_power_w,
        hours_per_day=payload.hours_per_day,
    )


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def devices_delete(
    device_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    device = get_device(db, user_id, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    delete_device(db, device)
    return None
