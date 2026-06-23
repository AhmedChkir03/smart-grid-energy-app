from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class UserSettings(Base):
    __tablename__ = "user_settings"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)

    # Tarifs & Soleil
    price_eur_kwh: Mapped[float] = mapped_column(default=0.20)
    sun_hours: Mapped[float] = mapped_column(default=5.0)
    k_loss: Mapped[float] = mapped_column(default=0.75)

    # Panneaux
    panel_type: Mapped[str] = mapped_column(String(64), default="Monocristallin")
    panel_power_w: Mapped[float] = mapped_column(default=400.0)
    panels_installed: Mapped[int] = mapped_column(default=2)

    # Batterie
    battery_type: Mapped[str] = mapped_column(String(64), default="LiFePO4")
    battery_voltage_v: Mapped[float] = mapped_column(default=12.0)
    battery_capacity_ah: Mapped[float] = mapped_column(default=200.0)
    batteries_installed: Mapped[int] = mapped_column(default=2)
    dod: Mapped[float] = mapped_column(default=0.8)
    efficiency: Mapped[float] = mapped_column(default=0.9)
    battery_soc_percent: Mapped[int] = mapped_column(default=80)
