from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.deps import get_current_user_id
from app.core.database import get_db
from app.schemas.simulation import SimulationInputs, SimulationSummaryOut, SimulationZoneInputs, ZoneSimulationOut
from app.services.simulation_service import (
    aggregate_by_zone,
    autonomy_est_days,
    battery_sizing,
    house_totals,
    monthly_cost,
    monthly_yearly_energy,
    smart_grid_status,
    solar_production_wh_day,
    solar_sizing,
    weekly_series,
)

router = APIRouter(prefix="/simulation", tags=["simulation"])


@router.post("/summary", response_model=SimulationSummaryOut)
def simulation_summary(
    payload: SimulationInputs,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> SimulationSummaryOut:
    zones = aggregate_by_zone(db, user_id)
    p_total, e_total = house_totals(zones)
    e_month, e_year = monthly_yearly_energy(e_total)
    cost_month = monthly_cost(e_month, payload.electricity_price_per_kwh)

    e_p, p_c, n_panels = solar_sizing(
        e_total,
        payload.panel_power_w,
        k_loss=payload.k_loss,
        irradiation_kwh_m2_day=payload.irradiation_kwh_m2_day,
    )
    cap_ah, n_batt = battery_sizing(
        e_total_wh_day=e_total,
        autonomy_days=payload.autonomy_days,
        dod=payload.dod,
        efficiency=payload.battery_efficiency,
        voltage_v=payload.battery_voltage_v,
        single_battery_capacity_ah=payload.single_battery_capacity_ah,
    )

    zones_status = smart_grid_status(zones, payload.battery_soc_percent)

    solar_prod = solar_production_wh_day(p_c, irradiation_kwh_m2_day=payload.irradiation_kwh_m2_day)
    autonomy_est = autonomy_est_days(
        capacity_ah_required=cap_ah,
        voltage_v=payload.battery_voltage_v,
        dod=payload.dod,
        efficiency=payload.battery_efficiency,
        e_total_wh_day=e_total,
    )

    return SimulationSummaryOut(
        battery_soc_percent=payload.battery_soc_percent,
        p_total_w=p_total,
        e_total_wh_day=e_total,
        e_month_wh=e_month,
        e_year_wh=e_year,
        cost_month=cost_month,
        e_p_wh_day=e_p,
        p_c_w=p_c,
        n_panels=n_panels,
        battery_capacity_ah_required=cap_ah,
        n_batteries=n_batt,
        solar_production_wh_day=solar_prod,
        autonomy_days_est=autonomy_est,
        weekly=weekly_series(e_total),
        zones=zones_status,
    )


@router.post("/zone", response_model=ZoneSimulationOut)
def simulation_zone(
    payload: SimulationZoneInputs,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> ZoneSimulationOut:
    zones = aggregate_by_zone(db, user_id)
    z = next((x for x in zones if x.zone_id == payload.zone_id), None)
    if not z:
        raise HTTPException(status_code=404, detail="Zone not found")

    e_month, _ = monthly_yearly_energy(z.e_zone_wh_day)
    cost_month = monthly_cost(e_month, payload.electricity_price_per_kwh)

    # Solar share: how much of the zone energy could be covered by produced solar energy (capped at 100%)
    _, p_c, _ = solar_sizing(
        sum(x.e_zone_wh_day for x in zones),
        payload.panel_power_w,
        k_loss=payload.k_loss,
        irradiation_kwh_m2_day=payload.irradiation_kwh_m2_day,
    )
    solar_prod = solar_production_wh_day(p_c, irradiation_kwh_m2_day=payload.irradiation_kwh_m2_day)
    solar_share = min(100.0, (solar_prod / z.e_zone_wh_day) * 100.0) if z.e_zone_wh_day > 0 else 0.0

    return ZoneSimulationOut(
        zone_id=z.zone_id,
        name=z.name,
        priority=z.priority,
        p_zone_w=z.p_zone_w,
        e_zone_wh_day=z.e_zone_wh_day,
        cost_month=cost_month,
        solar_share_percent=float(solar_share),
        weekly=weekly_series(z.e_zone_wh_day),
    )
