from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.routes.deps import get_current_user_id
from app.core.database import get_db
from app.schemas.zone import ZoneCreate, ZoneOut, ZoneUpdate
from app.services.zone_service import create_zone, delete_zone, get_zone, list_zones, update_zone

router = APIRouter(prefix="/zones", tags=["zones"])


@router.get("", response_model=list[ZoneOut])
def zones_list(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[ZoneOut]:
    return list_zones(db, user_id)


@router.post("", response_model=ZoneOut, status_code=status.HTTP_201_CREATED)
def zones_create(
    payload: ZoneCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> ZoneOut:
    return create_zone(db, user_id, payload.name, payload.priority)


@router.put("/{zone_id}", response_model=ZoneOut)
def zones_update(
    zone_id: int,
    payload: ZoneUpdate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> ZoneOut:
    zone = get_zone(db, user_id, zone_id)
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    return update_zone(db, zone, name=payload.name, priority=payload.priority)


@router.delete("/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
def zones_delete(
    zone_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    zone = get_zone(db, user_id, zone_id)
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    delete_zone(db, zone)
    return None
