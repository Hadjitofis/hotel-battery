# Hotel Battery Dispatch — Limassol

Small Django tool for a 4-star hotel in Limassol that just installed a 200 kWp rooftop solar array and a 400 kWh / 200 kW LFP battery. It simulates the dispatch, tells you how much the battery is saving on the electricity bill, and generates a weekly report.

## How to run

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
./run.sh
```

Report is at http://127.0.0.1:8000/reports/weekly/

Tests:

```bash
python manage.py test battery
```

## Where the data comes from

**Solar** — pulled from renewables.ninja (Limassol, 34.6727° N 33.0436° E, 200 kWp, 2019). They give hourly output; `load_data.py` resamples to 15-min with linear interpolation. The CSV is in the repo so you don't need to redownload it.

**Hotel load** — there's no public 15-min demand dataset for a Cyprus hotel, so I made some assumptions. The shape roughly follows what you'd expect: low overnight (~60 kW), morning ramp as guests wake up and breakfast kicks in, a steady midday, then a peak in the afternoon from air conditioning, winding down after dinner. Weekends are about 10% higher occupancy. The whole profile is scaled so the weekly peak hits 200 kW.

**Grid price** — stylised 2-rate TOU based on EAC's residential Code 02: €0.30/kWh during the day (09:00–23:00), €0.15/kWh at night.

## How dispatch works

Greedy, 15-minute steps:

1. Solar covers load first.
2. Any surplus goes to the battery. If the battery's full, it goes to waste.
3. If there's a deficit and we're in the day rate, discharge the battery before touching the grid.
4. At night, just draw from the grid. If the battery is below 50% SoC, refill from cheap night power.

Constraints: SoC 10–95%, charge/discharge capped at 200 kW, 88% round-trip efficiency.

## What I'd do next

The obvious one is to use the real EAC commercial tariff — it includes a demand charge that we are currently ignoring, so the true saving is probably higher than what the report shows. 

After that, an LP-based lookahead policy instead of the greedy one. The greedy approach doesn't know tonight's tariff is cheap, so it might not charge aggressively enough. Even a 24-hour rolling window would help a lot.

A what-if scenario changing battery sizes or PV capacity for financiers to see how much they could save if they made the right investment.

## Time spent

About 2 hours. Relied on Claude Code heavily throughout the entire project, made life a lot easier and surely sped up the process.

**Author:** Andreas Hadjitofis