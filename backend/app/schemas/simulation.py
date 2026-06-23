from pydantic import BaseModel, Field


class SimulationInputs(BaseModel):
    electricity_price_per_kwh: float = Field(ge=0)
    # OFFICIAL formula inputs
    # Irradiation in kWh/m²/day (often called Peak Sun Hours). Kept as a simple scalar.
    irradiation_kwh_m2_day: float = Field(default=5.0, gt=0)
    # OFFICIAL constraint: k must be between 0.55 and 0.75.
    k_loss: float = Field(default=0.75, ge=0.55, le=0.75)
    panel_power_w: float = Field(gt=0)

    autonomy_days: float = Field(gt=0)
    dod: float = Field(gt=0, le=1)
    battery_efficiency: float = Field(gt=0, le=1)
    battery_voltage_v: float = Field(gt=0)
    single_battery_capacity_ah: float = Field(gt=0)

    battery_soc_percent: float = Field(ge=0, le=100)


class SimulationZoneInputs(SimulationInputs):
    zone_id: int


class WeeklySeries(BaseModel):
    days: list[str]
    e_wh: list[float]


class ZoneSimulationOut(BaseModel):
    zone_id: int
    name: str
    priority: int
    p_zone_w: float
    e_zone_wh_day: float
    cost_month: float
    solar_share_percent: float
    weekly: WeeklySeries


class ZoneStatusOut(BaseModel):
    zone_id: int
    name: str
    priority: int
    p_zone_w: float
    e_zone_wh_day: float
    weight: float
    ratio: float
    soc_threshold_percent: float
    is_active: bool


class SimulationSummaryOut(BaseModel):
    battery_soc_percent: float

    p_total_w: float
    e_total_wh_day: float
    e_month_wh: float
    e_year_wh: float

    cost_month: float

    e_p_wh_day: float
    p_c_w: float
    n_panels: float

    battery_capacity_ah_required: float
    n_batteries: float

    solar_production_wh_day: float
    autonomy_days_est: float

    weekly: WeeklySeries
    zones: list[ZoneStatusOut]
