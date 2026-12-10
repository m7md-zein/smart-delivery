"""Tests for src/simulation.py (member 4). Small cities keep them fast."""
import json

import pytest

from config import Config
from src.scenarios import SCENARIO_NAMES, Event, Scenario, get_scenario
from src.simulation import PLANNERS, Simulation

SMALL = dict(num_customers=8, num_vehicles=2)


def run(planner="aco", scenario="normal", seed=42, record=False, **cfg):
    kw = {**SMALL, **cfg}
    return Simulation(Config(seed=seed, **kw), planner, get_scenario(scenario), record=record).run()


def without_cpu(metrics):
    return {k: v for k, v in metrics.items() if k != "cpu_s"}


def test_same_seed_same_metrics():
    assert without_cpu(run().metrics) == without_cpu(run().metrics)


def test_different_seed_differs():
    assert run(seed=1).metrics["total_distance_km"] != run(seed=2).metrics["total_distance_km"]


def test_normal_delivers_everything():
    r = run()
    assert r.raw["finished"] and r.metrics["delivered"] == 8 and r.metrics["failed"] == 0
    assert r.metrics["delivery_rate"] == 1.0


@pytest.mark.parametrize("scenario", ["normal", "heavy_traffic", "breakdown", "rush_orders"])
def test_no_capacity_violations(scenario):
    assert run(scenario=scenario).metrics["capacity_violations"] == 0


def test_breakdown_still_delivers_everything():
    sc = Scenario("early_breakdown", events=[Event(5, "breakdown", {"vehicle": "V1"})])
    r = Simulation(Config(seed=42, **SMALL), "aco", sc, record=False).run()
    assert any(e["kind"] == "breakdown" for e in r.events)
    assert r.metrics["delivered"] == 8 and r.metrics["capacity_violations"] == 0


@pytest.mark.parametrize("planner", PLANNERS)
def test_all_planners_run(planner):
    r = run(planner=planner)
    assert r.planner == planner and r.metrics["delivered"] == 8


def test_unknown_planner():
    with pytest.raises(ValueError):
        Simulation(Config(), planner="magic")


def test_new_orders_are_created_and_delivered():
    sc = Scenario("rush", events=[Event(3, "new_orders", {"count": 4})])
    r = Simulation(Config(seed=42, **SMALL), "nn", sc, record=False).run()
    assert r.raw["total_orders"] == 12 and r.metrics["delivered"] == 12
    assert any(e["kind"] == "new_orders" and e["count"] == 4 for e in r.events)


def test_jam_event_is_recorded():
    sc = Scenario("jam", events=[Event(2, "jam", {"count": 2})])
    r = Simulation(Config(seed=42, **SMALL), "nn", sc, record=True).run()
    assert any(e["kind"] == "jam" for e in r.events)
    assert any(s.jammed_edges for s in r.history)


def test_history_and_json():
    r = run(record=True)
    assert len(r.history) == r.raw["ticks"]
    last = r.history[-1]
    assert last.delivered == 8 and last.pending == 0 and set(last.vehicles) == {"V1", "V2"}
    json.dumps(r.to_dict())


def test_record_false_has_no_history():
    assert run(record=False).history == []


def test_rush_orders_scenario_total():
    assert run(scenario="rush_orders", num_customers=10).raw["total_orders"] == 25


def test_all_scenarios_defined():
    assert set(SCENARIO_NAMES) == {"normal", "heavy_traffic", "breakdown", "rush_orders", "large_city"}