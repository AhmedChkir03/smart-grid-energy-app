from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.device import Device
from app.models.zone import Zone


def list_devices(db: Session, user_id: int) -> list[Device]:
    return list(db.scalars(select(Device).where(Device.user_id == user_id).order_by(Device.name.asc())))


def create_device(
    db: Session,
    user_id: int,
    *,
    zone: Zone,
    name: str,
    quantity: int,
    unit_power_w: float,
    hours_per_day: float,
) -> Device:
    device = Device(
        user_id=user_id,
        zone_id=zone.id,
        name=name,
        quantity=quantity,
        unit_power_w=unit_power_w,
        hours_per_day=hours_per_day,
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def get_device(db: Session, user_id: int, device_id: int) -> Device | None:
    return db.scalar(select(Device).where(Device.user_id == user_id, Device.id == device_id))


def update_device(db: Session, device: Device, *, zone: Zone | None, name: str | None, quantity: int | None, unit_power_w: float | None, hours_per_day: float | None) -> Device:
    if zone is not None:
        device.zone_id = zone.id
    if name is not None:
        device.name = name
    if quantity is not None:
        device.quantity = quantity
    if unit_power_w is not None:
        device.unit_power_w = unit_power_w
    if hours_per_day is not None:
        device.hours_per_day = hours_per_day
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def delete_device(db: Session, device: Device) -> None:
    db.delete(device)
    db.commit()
