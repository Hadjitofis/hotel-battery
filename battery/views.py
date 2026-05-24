import json
from django.shortcuts import render
from battery.models import DispatchResult

def weekly_report(request):
    results = DispatchResult.objects.order_by("timestamp")

    # ── Totals ────────────────────────────────────────────────────────────────
    total_charged_kwh = 0
    total_discharged_kwh = 0
    total_curtailed_kwh = 0
    total_solar_kwh = 0
    grid_cost_with_battery = 0
    grid_cost_without_battery = 0

    timestamps = []
    soc_values = []
    solar_values = []
    load_values = []
    grid_values = []

    for r in results:
        interval_h = 0.25

        if r.battery_kw > 0:
            total_charged_kwh += r.battery_kw * interval_h
        else:
            total_discharged_kwh += abs(r.battery_kw) * interval_h

        total_curtailed_kwh += r.curtailed_kw * interval_h
        total_solar_kwh += r.solar_kw * interval_h

        grid_cost_with_battery += r.grid_kw * r.price_eur_per_kwh * interval_h
        grid_cost_without_battery += max(0, r.load_kw - r.solar_kw) * r.price_eur_per_kwh * interval_h

        timestamps.append(r.timestamp.strftime("%Y-%m-%d %H:%M"))
        soc_values.append(round(r.soc_pct, 1))
        solar_values.append(round(r.solar_kw, 1))
        load_values.append(round(r.load_kw, 1))
        grid_values.append(round(r.grid_kw, 1))

    saving = grid_cost_without_battery - grid_cost_with_battery
    self_consumption_pct = (
        (total_solar_kwh - total_curtailed_kwh) / total_solar_kwh * 100
        if total_solar_kwh > 0 else 0
    )

    context = {
        "grid_cost_with": round(grid_cost_with_battery, 2),
        "grid_cost_without": round(grid_cost_without_battery, 2),
        "saving": round(saving, 2),
        "charged_kwh": round(total_charged_kwh, 1),
        "discharged_kwh": round(total_discharged_kwh, 1),
        "self_consumption_pct": round(self_consumption_pct, 1),
        "curtailed_kwh": round(total_curtailed_kwh, 1),
        "timestamps_json": json.dumps(timestamps),
        "soc_json": json.dumps(soc_values),
        "solar_json": json.dumps(solar_values),
        "load_json": json.dumps(load_values),
        "grid_json": json.dumps(grid_values),
    }

    return render(request, "battery/report.html", context)