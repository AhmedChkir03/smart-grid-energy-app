from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.device import Device
from app.models.zone import Zone


K_LOSS_DEFAULT = 0.75
# Academic convention used by the OFFICIAL formulas:
# Irradiation is expressed in kWh/m²/day (numerically equal to Peak Sun Hours under 1 kW/m²).
IRRADIATION_DEFAULT_KWH_M2_DAY = 5.0

# OFFICIAL constraint: k must be between 0.55 and 0.75.
K_LOSS_MIN = 0.55
K_LOSS_MAX = 0.75


@dataclass(frozen=True)
class ZoneAgg:
    zone_id: int
    name: str
    priority: int
    p_zone_w: float
    e_zone_wh_day: float


def _device_power_w(d: Device) -> float:
    # P_device = quantity × unitPower
    return float(d.quantity) * float(d.unit_power_w)


def _device_energy_wh_day(d: Device) -> float:
    # E_device = P_device × hours_per_day
    return _device_power_w(d) * float(d.hours_per_day)


def aggregate_by_zone(db: Session, user_id: int) -> list[ZoneAgg]:
    zones = list(db.scalars(select(Zone).where(Zone.user_id == user_id).order_by(Zone.priority.desc(), Zone.name.asc())))
    if not zones:
        return []

    devices = list(db.scalars(select(Device).where(Device.user_id == user_id)))
    by_zone: dict[int, list[Device]] = {}
    for d in devices:
        by_zone.setdefault(int(d.zone_id), []).append(d)

    out: list[ZoneAgg] = []
    for z in zones:
        ds = by_zone.get(int(z.id), [])
        p_zone = sum(_device_power_w(d) for d in ds)
        e_zone = sum(_device_energy_wh_day(d) for d in ds)
        out.append(
            ZoneAgg(
                zone_id=int(z.id),
                name=z.name,
                priority=int(z.priority),
                p_zone_w=float(p_zone),
                e_zone_wh_day=float(e_zone),
            )
        )
    return out


def house_totals(zones: list[ZoneAgg]) -> tuple[float, float]:
    # P_total = Σ P_zone ; E_total = Σ E_zone
    p_total = sum(z.p_zone_w for z in zones)
    e_total = sum(z.e_zone_wh_day for z in zones)
    return float(p_total), float(e_total)


def monthly_yearly_energy(e_total_wh_day: float) -> tuple[float, float]:
    # E_month = E_total × 30 ; E_year = E_total × 365
    return float(e_total_wh_day * 30.0), float(e_total_wh_day * 365.0)


def monthly_cost(e_month_wh: float, t_per_kwh: float) -> float:
    # Cost_month = (E_month/1000) × T
    return float((e_month_wh / 1000.0) * t_per_kwh)


def solar_sizing(
    e_total_wh_day: float,
    panel_power_w: float,
    *,
    k_loss: float = K_LOSS_DEFAULT,
    irradiation_kwh_m2_day: float = IRRADIATION_DEFAULT_KWH_M2_DAY,
    sun_hours: float | None = None,
) -> tuple[float, float, float]:
    """Solar PV sizing.

    IMPORTANT: This function was corrected to strictly follow the user's OFFICIAL formulas:
    - #8  Daily produced energy with losses: P_produced = E_total / k  (k in [0.55, 0.75])
    - #9  PV peak power: P_peak = (P_produced × 1000) / Irradiation
    - #10 Number of panels: N_panels = P_peak / Panel_max_power

    Notes on units in this codebase:
    - The app's load energy is computed as Wh/day (e_total_wh_day).
    - The OFFICIAL formulas are typically written with energy in kWh/day, hence the explicit ×1000.
      We implement them exactly by converting Wh→kWh for #8, then converting back.

    Backwards compatibility:
    - The UI historically stored daily irradiation as `sun_hours` (Peak Sun Hours).
      If `sun_hours` is provided, it is treated as irradiation in kWh/m²/day.
    """

    k = float(k_loss)
    if not (K_LOSS_MIN <= k <= K_LOSS_MAX):
        raise ValueError(f"k_loss must be between {K_LOSS_MIN} and {K_LOSS_MAX} (got {k}).")

    irradiation = float(irradiation_kwh_m2_day)
    if sun_hours is not None:
        irradiation = float(sun_hours)

    if e_total_wh_day <= 0 or irradiation <= 0 or panel_power_w <= 0:
        return 0.0, 0.0, 0.0

    # OFFICIAL #8 (implemented exactly; E_total is handled in kWh/day)
    e_total_kwh_day = float(e_total_wh_day) / 1000.0
    p_produced_kwh_day = float(e_total_kwh_day / k)
    p_produced_wh_day = float(p_produced_kwh_day * 1000.0)

    # OFFICIAL #9
    p_peak_w = float((p_produced_kwh_day * 1000.0) / irradiation)

    # OFFICIAL #10
    n_panels = float(p_peak_w / float(panel_power_w))
    return p_produced_wh_day, p_peak_w, n_panels


def battery_sizing(
    *,
    e_total_wh_day: float,
    autonomy_days: float,
    dod: float,
    efficiency: float,
    voltage_v: float,
    single_battery_capacity_ah: float,
) -> tuple[float, float]:
    # C = (E_total × autonomyDays) / (DOD × efficiency × voltage)
    denom = float(dod) * float(efficiency) * float(voltage_v)
    capacity_ah = float((e_total_wh_day * float(autonomy_days)) / denom) if denom > 0 else 0.0
    n_batteries = float(capacity_ah / float(single_battery_capacity_ah)) if single_battery_capacity_ah > 0 else 0.0
    return capacity_ah, n_batteries


def smart_grid_status(zones: list[ZoneAgg], battery_soc_percent: float) -> list[dict]:
    # Wi = Pi / Ei ; Ri = Wi / ΣW ; SOC_zone_i = Ri × 100 ; ACTIVE if SOC >= threshold
    # Handle Ei=0 by using a tiny epsilon.
    eps = 1e-9
    weights = []
    for z in zones:
        ei = float(z.e_zone_wh_day)
        wi = float(z.priority) / (ei if ei > 0 else eps)
        weights.append(wi)

    sum_w = sum(weights)
    out: list[dict] = []
    for z, wi in zip(zones, weights, strict=False):
        ratio = float(wi / sum_w) if sum_w > 0 else 0.0
        soc_threshold = float(ratio * 100.0)
        is_active = float(battery_soc_percent) >= soc_threshold
        out.append(
            {
                "zone_id": z.zone_id,
                "name": z.name,
                "priority": z.priority,
                "p_zone_w": z.p_zone_w,
                "e_zone_wh_day": z.e_zone_wh_day,
                "weight": float(wi),
                "ratio": float(ratio),
                "soc_threshold_percent": soc_threshold,
                "is_active": bool(is_active),
            }
        )

    # If battery full -> all active
    if float(battery_soc_percent) >= 100.0:
        for item in out:
            item["is_active"] = True

    return out


def weekly_series(e_total_wh_day: float) -> dict:
    # Simple deterministic weekly variation (no sensors). This is a simulation based on the computed daily total.
    # Kept small to avoid "fake" random; it is a reproducible shaping.
    days = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
    factors = [0.92, 0.98, 1.05, 1.00, 1.08, 1.12, 0.95]
    e_wh = [float(e_total_wh_day * f) for f in factors]
    return {"days": days, "e_wh": e_wh}


def solar_production_wh_day(
    p_peak_w: float,
    *,
    irradiation_kwh_m2_day: float = IRRADIATION_DEFAULT_KWH_M2_DAY,
    sun_hours: float | None = None,
) -> float:
    """Daily produced energy (Wh/day) derived from OFFICIAL #9.

    OFFICIAL #9 is: P_peak = (P_produced × 1000) / Irradiation
    Rearranged (same equation, not a new one):
        P_produced = (P_peak × Irradiation) / 1000

    We return Wh/day, so the /1000 and *1000 cancel out:
        P_produced_Wh/day = P_peak_W × Irradiation_(kWh/m²/day)

    Backwards compatibility: `sun_hours` is treated as irradiation (kWh/m²/day).
    """

    irradiation = float(irradiation_kwh_m2_day)
    if sun_hours is not None:
        irradiation = float(sun_hours)

    return float(p_peak_w) * irradiation if float(p_peak_w) > 0 and irradiation > 0 else 0.0


def autonomy_est_days(
    *,
    capacity_ah_required: float,
    voltage_v: float,
    dod: float,
    efficiency: float,
    e_total_wh_day: float,
) -> float:
    # Estimate days = usable battery energy / daily energy
    usable_wh = float(capacity_ah_required) * float(voltage_v) * float(dod) * float(efficiency)
    return float(usable_wh / e_total_wh_day) if e_total_wh_day > 0 else 0.0
