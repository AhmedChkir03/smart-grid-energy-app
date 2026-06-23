from sqlalchemy.orm import Session

from app.models.settings import UserSettings


K_LOSS_MIN = 0.55
K_LOSS_MAX = 0.75


def get_or_create_settings(db: Session, user_id: int) -> UserSettings:
    settings = db.get(UserSettings, user_id)
    if settings is None:
        settings = UserSettings(user_id=int(user_id))
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def update_settings(
    db: Session,
    user_id: int,
    *,
    price_eur_kwh: float | None = None,
    sun_hours: float | None = None,
    k_loss: float | None = None,
    panel_type: str | None = None,
    panel_power_w: float | None = None,
    panels_installed: int | None = None,
    battery_type: str | None = None,
    battery_voltage_v: float | None = None,
    battery_capacity_ah: float | None = None,
    batteries_installed: int | None = None,
    dod: float | None = None,
    efficiency: float | None = None,
    battery_soc_percent: int | None = None,
) -> UserSettings:
    s = get_or_create_settings(db, user_id)

    if price_eur_kwh is not None:
        s.price_eur_kwh = float(price_eur_kwh)
    if sun_hours is not None:
        s.sun_hours = float(sun_hours)
    if k_loss is not None:
        # OFFICIAL constraint: k must be between 0.55 and 0.75.
        k = float(k_loss)
        if not (K_LOSS_MIN <= k <= K_LOSS_MAX):
            raise ValueError(f"k_loss must be between {K_LOSS_MIN} and {K_LOSS_MAX} (got {k}).")
        s.k_loss = k

    if panel_type is not None:
        s.panel_type = str(panel_type)
    if panel_power_w is not None:
        s.panel_power_w = float(panel_power_w)
    if panels_installed is not None:
        s.panels_installed = int(panels_installed)

    if battery_type is not None:
        s.battery_type = str(battery_type)
    if battery_voltage_v is not None:
        s.battery_voltage_v = float(battery_voltage_v)
    if battery_capacity_ah is not None:
        s.battery_capacity_ah = float(battery_capacity_ah)
    if batteries_installed is not None:
        s.batteries_installed = int(batteries_installed)
    if dod is not None:
        s.dod = float(dod)
    if efficiency is not None:
        s.efficiency = float(efficiency)
    if battery_soc_percent is not None:
        s.battery_soc_percent = int(battery_soc_percent)

    db.add(s)
    db.commit()
    db.refresh(s)
    return s
