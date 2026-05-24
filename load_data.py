import os
import sys
import django
import pandas as pd
import numpy as np

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "battery_project.settings")
django.setup()

from battery.models import SolarReading, LoadReading, GridPrice

# ── 1. SOLAR ─────────────────────────────────────────────────────────────────

print("Loading solar data...")

solar_df = pd.read_csv(
    "ninja_pv_34.6727_33.0436_corrected.csv",
    comment="#",
    parse_dates=["local_time"],
)

solar_df = solar_df.set_index("local_time")
solar_df = solar_df["2019-07-01":"2019-07-07 23:00"]
solar_df = solar_df[["electricity"]].rename(columns={"electricity": "solar_kw"})
solar_15 = solar_df.resample("15min").interpolate(method="linear")

# ── 2. HOTEL LOAD ─────────────────────────────────────────────────────────────

print("Generating hotel load profile...")

timestamps = solar_15.index

def hotel_load(ts):
    hour = ts.hour + ts.minute / 60
    is_weekend = ts.dayofweek >= 5

    if hour < 6:
        base = 60
    elif hour < 9:
        base = 60 + (hour - 6) * 25
    elif hour < 12:
        base = 120
    elif hour < 14:
        base = 140
    elif hour < 20:
        base = 160 + 20 * np.sin((hour - 14) / 6 * np.pi)
    elif hour < 23:
        base = 160 - (hour - 20) * 35
    else:
        base = 60

    return base * (1.10 if is_weekend else 1.0)

load_kw = [hotel_load(ts) for ts in timestamps]
load_df = pd.DataFrame({"load_kw": load_kw}, index=timestamps)
load_df["load_kw"] = load_df["load_kw"] * (200 / load_df["load_kw"].max())

print(f"  Peak: {load_df['load_kw'].max():.1f} kW")
print(f"  Min:  {load_df['load_kw'].min():.1f} kW")

# ── 3. GRID PRICE ─────────────────────────────────────────────────────────────

print("Generating grid prices...")

def grid_price(ts):
    return 0.30 if 9 <= ts.hour < 23 else 0.15

price_df = pd.DataFrame(
    {"price_eur_per_kwh": [grid_price(ts) for ts in timestamps]},
    index=timestamps
)

# ── 4. SAVE TO DATABASE ───────────────────────────────────────────────────────

print("Saving to database...")

SolarReading.objects.all().delete()
LoadReading.objects.all().delete()
GridPrice.objects.all().delete()

SolarReading.objects.bulk_create([
    SolarReading(timestamp=ts, solar_kw=row["solar_kw"])
    for ts, row in solar_15.iterrows()
])
LoadReading.objects.bulk_create([
    LoadReading(timestamp=ts, load_kw=row["load_kw"])
    for ts, row in load_df.iterrows()
])
GridPrice.objects.bulk_create([
    GridPrice(timestamp=ts, price_eur_per_kwh=row["price_eur_per_kwh"])
    for ts, row in price_df.iterrows()
])

print(f"  Solar:  {SolarReading.objects.count()} rows")
print(f"  Load:   {LoadReading.objects.count()} rows")
print(f"  Prices: {GridPrice.objects.count()} rows")

from battery.dispatch import run_dispatch
run_dispatch()

print("Done!")