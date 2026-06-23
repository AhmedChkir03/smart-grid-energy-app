from pydantic import BaseModel, Field


class DeviceCreate(BaseModel):
    zone_id: int
    name: str = Field(min_length=1, max_length=120)
    quantity: int = Field(ge=1)
    unit_power_w: float = Field(gt=0)
    hours_per_day: float = Field(gt=0)


class DeviceUpdate(BaseModel):
    zone_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    quantity: int | None = Field(default=None, ge=1)
    unit_power_w: float | None = Field(default=None, gt=0)
    hours_per_day: float | None = Field(default=None, gt=0)


class DeviceOut(BaseModel):
    id: int
    zone_id: int
    name: str
    quantity: int
    unit_power_w: float
    hours_per_day: float

    class Config:
        from_attributes = True
