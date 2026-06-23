from pydantic import BaseModel, Field


class ZoneCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    priority: int = Field(ge=1, le=5)


class ZoneUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    priority: int | None = Field(default=None, ge=1, le=5)


class ZoneOut(BaseModel):
    id: int
    name: str
    priority: int

    class Config:
        from_attributes = True
