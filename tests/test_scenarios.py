"""Tests for src/scenarios.py (member 4)."""
import pytest

from src.scenarios import SCENARIO_NAMES, Event, Scenario, get_scenario


def test_names_and_types():
    assert SCENARIO_NAMES == ["normal", "heavy_traffic", "breakdown", "rush_orders", "large_city"]
    for name in SCENARIO_NAMES:
        sc = get_scenario(name)
        assert isinstance(sc, Scenario) and sc.name == name
        assert all(isinstance(e, Event) for e in sc.events)


def test_unknown_scenario():
    with pytest.raises(ValueError):
        get_scenario("nope")


def test_fresh_copy_each_call():
    a, b = get_scenario("breakdown"), get_scenario("breakdown")
    a.events.clear()
    a.config_overrides["x"] = 1
    assert len(b.events) == 1 and "x" not in b.config_overrides


def test_scenario_parameters():
    assert get_scenario("normal").events == [] and get_scenario("normal").config_overrides == {}
    assert get_scenario("heavy_traffic").config_overrides == {"jam_probability": 0.3}
    bd = get_scenario("breakdown").events
    assert len(bd) == 1 and bd[0].kind == "breakdown" and bd[0].tick == 30 and bd[0].payload["vehicle"] == "V1"
    rush = get_scenario("rush_orders")
    assert rush.config_overrides["num_customers"] == 10
    assert sum(e.payload["count"] for e in rush.events) == 15
    assert all(10 <= e.tick <= 60 and e.kind == "new_orders" for e in rush.events)
    big = get_scenario("large_city").config_overrides
    assert big == {"block_cols": 12, "block_rows": 8, "num_customers": 50, "num_vehicles": 5}