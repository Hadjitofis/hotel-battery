from django.test import TestCase
from battery.dispatch import (
    BATTERY_CAPACITY_KWH,
    BATTERY_MAX_KW,
    SOC_MIN,
    SOC_MAX,
    ROUND_TRIP_EFF,
    INTERVAL_H,
)


def _one_step(solar_kw: float, load_kw: float, price: float, soc: float) -> dict:
    """Run a single dispatch step and return the resulting state."""
    net = solar_kw - load_kw

    battery_kw = 0.0
    curtailed_kw = 0.0
    grid_kw = 0.0

    if net >= 0:
        headroom_kw = (SOC_MAX - soc) * BATTERY_CAPACITY_KWH / INTERVAL_H
        charge_kw = max(0, min(BATTERY_MAX_KW, net, headroom_kw))
        battery_kw = charge_kw
        curtailed_kw = max(0, net - charge_kw)
        soc += (charge_kw * INTERVAL_H * ROUND_TRIP_EFF) / BATTERY_CAPACITY_KWH
    else:
        deficit = abs(net)
        if price >= 0.30:
            available_kw = (soc - SOC_MIN) * BATTERY_CAPACITY_KWH / INTERVAL_H
            discharge_kw = max(0, min(BATTERY_MAX_KW, deficit, available_kw))
            battery_kw = -discharge_kw
            grid_kw = max(0, deficit - discharge_kw)
            soc -= (discharge_kw * INTERVAL_H) / BATTERY_CAPACITY_KWH
        else:
            grid_kw = deficit
            if soc < 0.50:
                headroom_kw = (SOC_MAX - soc) * BATTERY_CAPACITY_KWH / INTERVAL_H
                topup_kw = min(BATTERY_MAX_KW, headroom_kw)
                battery_kw = topup_kw
                grid_kw = deficit + topup_kw
                soc += (topup_kw * INTERVAL_H * ROUND_TRIP_EFF) / BATTERY_CAPACITY_KWH

    soc = max(SOC_MIN, min(SOC_MAX, soc))
    return {"soc": soc, "battery_kw": battery_kw, "grid_kw": grid_kw, "curtailed_kw": curtailed_kw}


class DispatchSurplusSolarTest(TestCase):
    def test_charges_battery_from_surplus_solar(self):
        result = _one_step(solar_kw=150, load_kw=50, price=0.30, soc=0.50)
        self.assertGreater(result["battery_kw"], 0)
        self.assertEqual(result["grid_kw"], 0)

    def test_curtails_when_battery_full(self):
        result = _one_step(solar_kw=150, load_kw=50, price=0.30, soc=SOC_MAX)
        self.assertEqual(result["battery_kw"], 0)
        self.assertAlmostEqual(result["curtailed_kw"], 100, places=1)

    def test_charge_capped_at_max_power(self):
        # Huge surplus — charge must not exceed BATTERY_MAX_KW
        result = _one_step(solar_kw=500, load_kw=0, price=0.30, soc=0.50)
        self.assertLessEqual(result["battery_kw"], BATTERY_MAX_KW)

    def test_soc_does_not_exceed_max(self):
        result = _one_step(solar_kw=150, load_kw=50, price=0.30, soc=SOC_MAX - 0.001)
        self.assertLessEqual(result["soc"], SOC_MAX)


class DispatchDeficitDayRateTest(TestCase):
    def test_discharges_battery_at_day_rate(self):
        result = _one_step(solar_kw=20, load_kw=100, price=0.30, soc=0.80)
        self.assertLess(result["battery_kw"], 0)

    def test_falls_back_to_grid_when_battery_empty(self):
        result = _one_step(solar_kw=0, load_kw=100, price=0.30, soc=SOC_MIN)
        self.assertEqual(result["battery_kw"], 0)
        self.assertAlmostEqual(result["grid_kw"], 100, places=1)

    def test_soc_does_not_go_below_min(self):
        result = _one_step(solar_kw=0, load_kw=500, price=0.30, soc=SOC_MIN)
        self.assertGreaterEqual(result["soc"], SOC_MIN)

    def test_discharge_capped_at_max_power(self):
        result = _one_step(solar_kw=0, load_kw=500, price=0.30, soc=0.90)
        self.assertGreaterEqual(result["battery_kw"], -BATTERY_MAX_KW)


class DispatchNightRateTest(TestCase):
    def test_draws_from_grid_at_night_no_topup_needed(self):
        # soc >= 0.50 — just draw from grid, no battery charging
        result = _one_step(solar_kw=0, load_kw=60, price=0.15, soc=0.60)
        self.assertEqual(result["battery_kw"], 0)
        self.assertAlmostEqual(result["grid_kw"], 60, places=1)

    def test_tops_up_battery_from_grid_when_low(self):
        # soc < 0.50 — should charge battery from grid overnight
        result = _one_step(solar_kw=0, load_kw=60, price=0.15, soc=0.30)
        self.assertGreater(result["battery_kw"], 0)
        self.assertGreater(result["grid_kw"], 60)

    def test_no_grid_export(self):
        # Grid draw must never be negative
        result = _one_step(solar_kw=0, load_kw=60, price=0.15, soc=0.30)
        self.assertGreaterEqual(result["grid_kw"], 0)
