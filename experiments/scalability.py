"""
scalability.py
Scalability experiment (member 5): how runtime and solution quality change as the problem grows.

    python -m experiments.scalability --quick
    python -m experiments.scalability

Two sweeps, scenario "normal", planners aco / nn / random, several seeds:
  customers : 10..80 customers on the default 6x4 city (fleet grows: 1 vehicle per ~10 customers, min 3)
  city      : 20 customers, 3 vehicles, city grows from 4x3 up to 12x10 blocks

Writes results/scalability.csv and docs/images/scalability.png (quick runs add a _quick suffix).
Runs are sequential on purpose: parallel runs would distort the wall-clock times.
"""
from __future__ import annotations

import argparse
import csv
import math
import statistics
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config import Config
from src.scenarios import get_scenario
from src.simulation import PLANNERS, Simulation

ROOT = Path(__file__).resolve().parent.parent
COLORS = {"aco": "#378ADD", "nn": "#1D9E75", "random": "#D85A30"}
FIELDS = ["sweep", "x", "planner", "seed", "customers", "vehicles", "blocks", "wall_s", "cpu_s",
          "total_distance_km", "makespan_ticks", "utility_total", "delivery_rate"]

CUSTOMER_STEPS = [10, 20, 30, 40, 50, 60, 70, 80]
CITY_STEPS = [(4, 3), (6, 4), (8, 6), (10, 8), (12, 10)]          # (block_cols, block_rows)


def run_point(sweep: str, planner: str, seed: int, customers: int, cols: int, rows: int, vehicles: int) -> dict:
    cfg = Config(seed=seed, num_customers=customers, num_vehicles=vehicles,
                 block_cols=cols, block_rows=rows, max_ticks=1500)
    t0 = time.perf_counter()
    result = Simulation(cfg, planner, get_scenario("normal"), record=False).run()
    wall = time.perf_counter() - t0
    m = result.metrics
    return {"sweep": sweep, "x": customers if sweep == "customers" else cols * rows,
            "planner": planner, "seed": seed, "customers": customers, "vehicles": vehicles,
            "blocks": cols * rows, "wall_s": wall, "cpu_s": m["cpu_s"],
            "total_distance_km": m["total_distance_km"], "makespan_ticks": m["makespan_ticks"],
            "utility_total": m["utility_total"], "delivery_rate": m["delivery_rate"]}


def run_sweeps(customer_steps, city_steps, planners, seeds) -> list[dict]:
    jobs = []
    for n in customer_steps:
        for p in planners:
            for s in seeds:
                jobs.append(("customers", p, s, n, 6, 4, max(3, math.ceil(n / 10))))
    for cols, rows in city_steps:
        for p in planners:
            for s in seeds:
                jobs.append(("city", p, s, 20, cols, rows, 3))
    rows_out, t0 = [], time.perf_counter()
    for i, job in enumerate(jobs, 1):
        row = run_point(*job)
        rows_out.append(row)
        print(f"[{i}/{len(jobs)}] {row['sweep']:<9} x={row['x']:<4} {row['planner']:<6} seed={row['seed']} "
              f"wall={row['wall_s']:.1f}s delivery_rate={row['delivery_rate']:.2f} "
              f"({time.perf_counter() - t0:.0f}s elapsed)", flush=True)
    return rows_out


def _series(rows, sweep, planner, metric):
    xs = sorted({r["x"] for r in rows if r["sweep"] == sweep})
    means, stds = [], []
    for x in xs:
        vals = [float(r[metric]) for r in rows if r["sweep"] == sweep and r["planner"] == planner and r["x"] == x]
        means.append(statistics.fmean(vals))
        stds.append(statistics.stdev(vals) if len(vals) > 1 else 0.0)
    return xs, means, stds


def plot_scalability(rows, path) -> Path:
    panels = [("customers", "wall_s", "run time (s)", "number of customers", True),
              ("customers", "total_distance_km", "total distance (km)", "number of customers", False),
              ("city", "wall_s", "run time (s)", "city size (blocks)", True),
              ("city", "total_distance_km", "total distance (km)", "city size (blocks)", False)]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    for ax, (sweep, metric, ylabel, xlabel, logy) in zip(axes.ravel(), panels):
        for planner in PLANNERS:
            xs, ms, ss = _series(rows, sweep, planner, metric)
            if xs:
                ax.errorbar(xs, ms, yerr=ss, marker="o", capsize=3, label=planner, color=COLORS[planner])
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        ax.grid(alpha=0.3)
        if logy:
            ax.set_yscale("log")
        ax.set_title(("Customers sweep" if sweep == "customers" else "City-size sweep (20 customers)")
                     + f": {ylabel}")
    axes[0, 0].legend(title="planner")
    fig.suptitle("Scalability (scenario normal, mean ± std over seeds)")
    fig.tight_layout()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def save_csv(rows, path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return path


def print_table(rows):
    print(f"\n{'sweep':<10}{'x':>5}  {'planner':<8}{'wall_s':>9}{'cpu_s':>8}{'dist_km':>10}{'makespan':>10}")
    for sweep in ("customers", "city"):
        for x in sorted({r['x'] for r in rows if r['sweep'] == sweep}):
            for p in PLANNERS:
                grp = [r for r in rows if r["sweep"] == sweep and r["x"] == x and r["planner"] == p]
                if grp:
                    f = lambda k: statistics.fmean(float(g[k]) for g in grp)
                    print(f"{sweep:<10}{x:>5}  {p:<8}{f('wall_s'):>9.2f}{f('cpu_s'):>8.2f}"
                          f"{f('total_distance_km'):>10.2f}{f('makespan_ticks'):>10.0f}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Runtime and quality as customers / city size grow")
    ap.add_argument("--quick", action="store_true", help="3 customer sizes, 2 city sizes, 2 seeds")
    ap.add_argument("--seeds", type=int, default=None, help="seeds 0..N-1 (default 3, quick 2)")
    args = ap.parse_args(argv)

    customer_steps = [10, 30, 50] if args.quick else CUSTOMER_STEPS
    city_steps = [(4, 3), (8, 6)] if args.quick else CITY_STEPS
    seeds = range(args.seeds if args.seeds is not None else (2 if args.quick else 3))
    suffix = "_quick" if args.quick else ""

    rows = run_sweeps(customer_steps, city_steps, PLANNERS, seeds)
    csv_path = save_csv(rows, ROOT / "results" / f"scalability{suffix}.csv")
    png_path = plot_scalability(rows, ROOT / "docs" / "images" / f"scalability{suffix}.png")
    print_table(rows)
    unfinished = sum(1 for r in rows if r["delivery_rate"] < 1.0)
    print(f"\ncsv: {csv_path}\nplot: {png_path}\nruns with delivery_rate < 1: {unfinished}")
    return rows


if __name__ == "__main__":
    main()