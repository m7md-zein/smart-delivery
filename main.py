"""
main.py - run one simulation from the command line.

    python main.py                                      # normal scenario, ACO planner
    python main.py --scenario breakdown --planner aco
    python main.py --scenario rush_orders --planner nn --seed 7
    python main.py --scenario normal --customers 30 --vehicles 4
    python main.py --scenario normal --save out.json    # also writes the full result as JSON
"""
import argparse
import json
import sys
from pathlib import Path

# Windows consoles may use a legacy encoding; never crash on printing
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(errors="replace")

from config import Config
from src.scenarios import SCENARIO_NAMES, get_scenario
from src.simulation import PLANNERS, Simulation


def format_metrics(metrics: dict) -> str:
    lines = [f"{'metric':<22}{'value':>12}", "-" * 34]
    for key, value in metrics.items():
        text = f"{value:.3f}" if isinstance(value, float) else str(value)
        lines.append(f"{key:<22}{text:>12}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Smart Delivery System simulation")
    ap.add_argument("--scenario", choices=SCENARIO_NAMES, default="normal")
    ap.add_argument("--planner", choices=PLANNERS, default="aco")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--customers", type=int, default=None, help="override number of customers")
    ap.add_argument("--vehicles", type=int, default=None, help="override number of vehicles")
    ap.add_argument("--save", metavar="OUT.json", default=None, help="save the full result as JSON")
    ap.add_argument("--animate", action="store_true", help="animate the run (opens a window)")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)

    scenario = get_scenario(args.scenario)
    # explicit command-line values win over the scenario's own overrides
    if args.customers is not None:
        scenario.config_overrides["num_customers"] = args.customers
    if args.vehicles is not None:
        scenario.config_overrides["num_vehicles"] = args.vehicles

    sim = Simulation(Config(seed=args.seed), planner=args.planner, scenario=scenario,
                     record=args.save is not None or args.animate)
    result = sim.run()

    raw = result.raw
    print(f"scenario={result.scenario}  planner={result.planner}  seed={args.seed}  "
          f"ticks={raw['ticks']}  finished={raw['finished']}  orders={raw['total_orders']}")
    print(format_metrics(result.metrics))

    if args.save:
        path = Path(args.save)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result.to_dict()), encoding="utf-8")
        print(f"saved: {path}")
    if args.animate:
        from src.visualization import animate      # imported lazily: only needed for --animate
        animate(result)
    return result
    
    


if __name__ == "__main__":
    main()