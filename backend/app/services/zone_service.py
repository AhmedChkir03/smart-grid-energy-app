from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.zone import Zone


def list_zones(db: Session, user_id: int) -> list[Zone]:
    return list(db.scalars(select(Zone).where(Zone.user_id == user_id).order_by(Zone.priority.desc(), Zone.name.asc())))


def create_zone(db: Session, user_id: int, name: str, priority: int) -> Zone:
    zone = Zone(user_id=user_id, name=name, priority=priority)
    db.add(zone)
    db.commit()
    db.refresh(zone)
    return zone


def get_zone(db: Session, user_id: int, zone_id: int) -> Zone | None:
    return db.scalar(select(Zone).where(Zone.user_id == user_id, Zone.id == zone_id))


def update_zone(db: Session, zone: Zone, *, name: str | None, priority: int | None) -> Zone:
    if name is not None:
        zone.name = name
    if priority is not None:
        zone.priority = priority
    db.add(zone)
    db.commit()
    db.refresh(zone)
    return zone


def delete_zone(db: Session, zone: Zone) -> None:
    db.delete(zone)
    db.commit()
