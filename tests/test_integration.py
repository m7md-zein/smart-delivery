"""Integration tests (member 5): every scenario x every planner runs end to end."""
import matplotlib
matplotlib.use("Agg")

import pytest

from config import Config
from src.metrics import METRIC_KEYS
from src.scenarios import SCENARIO_NAMES, get_scenario
from src.simulation import PLANNERS, Simulation


@pytest.mark.parametrize("planner", PLANNERS)
@pytest.mark.parametrize("scenario", SCENARIO_NAMES)
def test_scenario_planner_runs_clean(scenario, planner):
    r = Simulation(Config(seed=42), planner, get_scenario(scenario), record=False).run()
    m = r.metrics
    assert list(m) == METRIC_KEYS
    assert m["capacity_violations"] == 0
    assert m["delivered"] > 0
    assert 0.0 < m["delivery_rate"] <= 1.0
    assert m["delivered"] + m["failed"] <= r.raw["total_orders"]
    assert m["total_distance_km"] > 0


def test_aco_not_worse_than_random_on_average():
    def total_km(planner):
        return sum(Simulation(Config(seed=s, num_customers=12), planner, get_scenario("normal"),
                              record=False).run().metrics["total_distance_km"] for s in range(3))
    assert total_km("aco") <= total_km("random")