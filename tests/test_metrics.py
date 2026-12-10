"""Tests for src/metrics.py (member 4)."""
import pytest

from config import Config
from src.metrics import METRIC_KEYS, compute_metrics
from src.scenarios import get_scenario
from src.simulation import SimResult


def fake_result(**over):
    raw = {
        "ticks": 10, "finished": True, "total_orders": 4, "delivered": 3, "failed": 1,
        "makespan_ticks": 9, "capacity_violations": 0, "messages_sent": 7,
        "weights": Config().utility_weights,
        "agents": [
            {"delivered": 2, "late": 1, "distance_m": 1000.0, "time_s": 120.0, "fuel_l": 0.12,
             "replans": 1, "plan_time_s": 0.5},
            {"delivered": 1, "late": 0, "distance_m": 2000.0, "time_s": 240.0, "fuel_l": 0.24,
             "replans": 2, "plan_time_s": 0.25},
        ],
    }
    raw.update(over)
    return SimResult(Config(), "aco", "t", {}, [], [], raw)


def test_keys_and_order():
    assert list(compute_metrics(fake_result())) == METRIC_KEYS


def test_sums_and_units():
    m = compute_metrics(fake_result())
    assert m["delivered"] == 3 and m["failed"] == 1
    assert m["delivery_rate"] == pytest.approx(0.75)
    assert m["total_distance_km"] == pytest.approx(3.0)
    assert m["total_time_s"] == pytest.approx(360.0)
    assert m["fuel_l"] == pytest.approx(0.36)
    assert m["late"] == 1 and m["replans"] == 3
    assert m["messages_sent"] == 7 and m["makespan_ticks"] == 9
    assert m["cpu_s"] == pytest.approx(0.75)


def test_utility_total_matches_formula():
    w = Config().utility_weights
    m = compute_metrics(fake_result())
    expected = (w["reward"] * 3
                - (w["w_d"] * 3.0 + w["w_t"] * 6.0 + w["w_f"] * 0.36 + w["w_late"] * 1))
    assert m["utility_total"] == pytest.approx(expected)


def test_zero_orders_does_not_divide_by_zero():
    assert compute_metrics(fake_result(total_orders=0, delivered=0))["delivery_rate"] == 0.0


def test_simulation_fills_metrics():
    from src.simulation import Simulation
    r = Simulation(Config(seed=1, num_customers=6), "nn", get_scenario("normal"), record=False).run()
    assert list(r.metrics) == METRIC_KEYS
    assert r.metrics["delivered"] == 6 and r.metrics["capacity_violations"] == 0