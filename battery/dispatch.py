from battery.models import SolarReading, LoadReading, GridPrice, DispatchResult

BATTERY_CAPACITY_KWH = 400
BATTERY_MAX_KW = 200
SOC_MIN = 0.10
SOC_MAX = 0.95
ROUND_TRIP_EFF = 0.88
INTERVAL_H = 0.25

def run_dispatch():
    print("Running dispatch...")

    DispatchResult.objects.all().delete()

    solar = {r.timestamp: r.solar_kw for r in SolarReading.objects.order_by("timestamp")}
    load  = {r.timestamp: r.load_kw  for r in LoadReading.objects.order_by("timestamp")}
    price = {r.timestamp: r.price_eur_per_kwh for r in GridPrice.objects.order_by("timestamp")}

    timestamps = sorted(solar.keys())
    soc = 0.50
    results = []

    for ts in timestamps:
        solar_kw = solar[ts]
        load_kw  = load[ts]
        price_eur = price[ts]

        net_kw = solar_kw - load_kw  # positive = surplus solar, negative = deficit

        battery_kw   = 0.0
        curtailed_kw = 0.0
        grid_kw      = 0.0

        if net_kw >= 0:
            # ── Surplus solar: charge battery ──────────────────────────────
            headroom_kw = (SOC_MAX - soc) * BATTERY_CAPACITY_KWH / INTERVAL_H
            charge_kw = min(BATTERY_MAX_KW, net_kw, headroom_kw)
            charge_kw = max(0, charge_kw)

            battery_kw   = charge_kw
            curtailed_kw = max(0, net_kw - charge_kw)
            grid_kw      = 0.0

            soc += (charge_kw * INTERVAL_H * ROUND_TRIP_EFF) / BATTERY_CAPACITY_KWH

        else:
            # ── Deficit: solar can't cover load ────────────────────────────
            deficit_kw = abs(net_kw)

            if price_eur >= 0.30:
                # Day rate — discharge battery to cover deficit
                available_kw = (soc - SOC_MIN) * BATTERY_CAPACITY_KWH / INTERVAL_H
                discharge_kw = min(BATTERY_MAX_KW, deficit_kw, available_kw)
                discharge_kw = max(0, discharge_kw)

                battery_kw = -discharge_kw
                grid_kw    = max(0, deficit_kw - discharge_kw)

                soc -= (discharge_kw * INTERVAL_H) / BATTERY_CAPACITY_KWH
            else:
                # Night rate — charge from cheap grid if battery is low
                headroom_kw = (SOC_MAX - soc) * BATTERY_CAPACITY_KWH / INTERVAL_H
                charge_kw = min(BATTERY_MAX_KW, headroom_kw, deficit_kw)
                charge_kw = max(0, charge_kw)

                battery_kw = 0.0
                grid_kw = deficit_kw  # still draw from grid for load

                # Also top up battery from grid at night if below 50%
                if soc < 0.50:
                    topup_kw = min(BATTERY_MAX_KW, headroom_kw)
                    battery_kw = topup_kw
                    grid_kw = deficit_kw + topup_kw
                    soc += (topup_kw * INTERVAL_H * ROUND_TRIP_EFF) / BATTERY_CAPACITY_KWH

        soc = max(SOC_MIN, min(SOC_MAX, soc))

        results.append(DispatchResult(
            timestamp=ts,
            solar_kw=solar_kw,
            load_kw=load_kw,
            price_eur_per_kwh=price_eur,
            battery_kw=battery_kw,
            soc_pct=soc * 100,
            grid_kw=grid_kw,
            curtailed_kw=curtailed_kw,
        ))

    DispatchResult.objects.bulk_create(results)
    print(f"  Dispatch results: {DispatchResult.objects.count()} rows")
    print("Done!")