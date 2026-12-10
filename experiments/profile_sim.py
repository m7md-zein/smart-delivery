"""
profile_sim.py
Profiling (member 5): where does a simulation spend its time?

    python -m experiments.profile_sim --quick      # 20 customers, 3 vehicles
    python -m experiments.profile_sim              # 50 customers, 5 vehicles

Runs cProfile on scenario "normal" for planners aco and nn, prints a table of the interesting
functions and the top functions by own time, and writes results/profile.txt.
This script only REPORTS: environment.py belongs to member 1, any change goes through them.
Note: cProfile adds overhead, so absolute times are inflated; compare the percentages.
"""
from __future__ import annotations

import argparse
import cProfile
import io
import pstats
import time
from pathlib import Path

from config import Config
from src.scenarios import get_scenario
from src.simulation import Simulation

ROOT = Path(__file__).resolve().parent.parent

# (label, path suffix, function name)
WATCH = [
    ("Simulation.run (total)", "src/simulation.py", "run"),
    ("env.step (traffic update)", "src/environment.py", "step"),
    ("env.observe_xy (sensors)", "src/environment.py", "observe_xy"),
    ("env.cost_matrix", "src/environment.py", "cost_matrix"),
    ("env.travel_time", "src/environment.py", "travel_time"),
    ("env.distance", "src/environment.py", "distance"),
    ("env.shortest_path", "src/environment.py", "shortest_path"),
    ("edge weight function", "src/environment.py", "w"),
    ("nx.shortest_path_length", "shortest_paths/generic.py", "shortest_path_length"),
    ("nx dijkstra core", "shortest_paths/weighted.py", "_dijkstra_multisource"),
    ("ACOPlanner.plan", "planning/aco.py", "plan"),
    ("agent._replan", "agents/delivery_agent.py", "_replan"),
    ("agent.perceive", "agents/delivery_agent.py", "perceive"),
    ("agent._move", "agents/delivery_agent.py", "_move"),
    ("dispatcher.decide", "agents/dispatcher.py", "decide"),
]


def _lookup(stats, suffix, func):
    calls, cum = 0, 0.0
    for (fname, _line, name), (_cc, nc, _tt, ct, _callers) in stats.stats.items():
        if name == func and fname.replace("\\", "/").endswith(suffix):
            calls += nc
            cum += ct
    return calls, cum


def profile_one(planner: str, customers: int, vehicles: int, seed: int = 42) -> str:
    cfg = Config(seed=seed, num_customers=customers, num_vehicles=vehicles, max_ticks=1500)
    prof = cProfile.Profile()
    t0 = time.perf_counter()
    prof.enable()
    result = Simulation(cfg, planner, get_scenario("normal"), record=False).run()
    prof.disable()
    wall = time.perf_counter() - t0

    buf = io.StringIO()
    stats = pstats.Stats(prof, stream=buf)
    _, run_cum = _lookup(stats, "src/simulation.py", "run")
    lines = [f"=== planner={planner}  customers={customers}  vehicles={vehicles}  seed={seed} ===",
             f"wall time under profiler: {wall:.2f}s | ticks: {result.raw['ticks']} | "
             f"delivered: {result.metrics['delivered']}/{result.raw['total_orders']}", "",
             f"{'function':<28}{'calls':>10}{'cum. s':>10}{'% of run':>10}", "-" * 58]
    for label, suffix, func in WATCH:
        calls, cum = _lookup(stats, suffix, func)
        if calls == 0:
            lines.append(f"{label:<28}{'not called':>30}")
        else:
            lines.append(f"{label:<28}{calls:>10}{cum:>10.2f}{100 * cum / run_cum:>9.1f}%")
    lines += ["", "top 10 functions by own time:"]
    stats.sort_stats("tottime").print_stats(10)
    lines.append(buf.getvalue())
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Where does the simulation spend its time?")
    ap.add_argument("--quick", action="store_true", help="20 customers, 3 vehicles")
    ap.add_argument("--customers", type=int, default=None)
    ap.add_argument("--vehicles", type=int, default=None)
    args = ap.parse_args(argv)
    customers = args.customers or (20 if args.quick else 50)
    vehicles = args.vehicles or (3 if args.quick else 5)

    report = "\n\n".join(profile_one(p, customers, vehicles) for p in ("aco", "nn"))
    print(report)
    out = ROOT / "results" / ("profile_quick.txt" if args.quick else "profile.txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(f"\nsaved: {out}")


if __name__ == "__main__":
    main()