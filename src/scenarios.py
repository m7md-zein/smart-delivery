"""
scenarios.py
Named scenarios (member 4): config overrides + scheduled events for Simulation.

Event kinds (handled by Simulation._apply_event):
    breakdown  payload: {"vehicle": "V1"}
    new_orders payload: {"count": n, "demand_min": optional, "demand_max": optional}
    jam        payload: {"count": n, "duration": optional ticks}
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Event:
    tick: int
    kind: str                    # breakdown | new_orders | jam
    payload: dict = field(default_factory=dict)


@dataclass
class Scenario:
    name: str
    config_overrides: dict = field(default_factory=dict)
    events: list = field(default_factory=list)


SCENARIO_NAMES = ["normal", "heavy_traffic", "breakdown", "rush_orders", "large_city"]


def get_scenario(name: str) -> Scenario:
    """Returns a fresh Scenario (safe to mutate) for one of SCENARIO_NAMES."""
    if name == "normal":
        return Scenario("normal")
    if name == "heavy_traffic":
        return Scenario("heavy_traffic", {"jam_probability": 0.3})
    if name == "breakdown":
        return Scenario("breakdown", events=[Event(30, "breakdown", {"vehicle": "V1"})])
    if name == "rush_orders":
        # start with 10 customers, then 15 extra orders (5 waves of 3) between ticks 10 and 50
        return Scenario("rush_orders", {"num_customers": 10},
                        [Event(t, "new_orders", {"count": 3}) for t in (10, 20, 30, 40, 50)])
    if name == "large_city":
        return Scenario("large_city", {"block_cols": 12, "block_rows": 8,
                                       "num_customers": 50, "num_vehicles": 5})
    raise ValueError(f"unknown scenario '{name}', expected one of {SCENARIO_NAMES}")