"""
compare.py
Experiment grid (member 5): scenarios x planners x seeds x customer counts.

    python -m experiments.compare --quick            # small grid, few seconds
    python -m experiments.compare                    # full grid (5 scenarios x 3 planners x 10 seeds x 4 sizes)
    python -m experiments.compare --workers 4        # same, in parallel

Writes (quick runs add a _quick suffix):
    results/compare.csv        one row per run
    results/summary.md         mean +/- std per (scenario, planner, customers)
    docs/images/compare_<metric>.png   bar charts (one customer size, see --chart-customers)
"""
from __future__ import annotations

import argparse
import csv
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from config import Config
from src.metrics import METRIC_KEYS
from src.scenarios import SCENARIO_NAMES, get_scenario
from src.simulation import PLANNERS, Simulation

ROOT = Path(__file__).resolve().parent.parent
ID_COLS = ["scenario", "planner", "seed", "customers"]
CHART_METRICS = ["total_distance_km", "total_time_s", "fuel_l", "makespan_ticks", "utility_total", "cpu_s"]
_MD_COLUMNS = [("delivery_rate", "delivery rate", 3), ("total_distance_km", "distance (km)", 2),
               ("total_time_s", "drive time (s)", 1), ("fuel_l", "fuel (L)", 3),
               ("makespan_ticks", "makespan (ticks)", 1), ("replans", "replans", 2),
               ("cpu_s", "cpu (s)", 2), ("utility_total", "utility", 1),
               ("capacity_violations", "cap. violations", 2)]


# ----------------------------------------------------------------------
# running
# ----------------------------------------------------------------------
def run_one(scenario: str, planner: str, seed: int, customers: int | None = None) -> dict:
    """One simulation -> one row (scenario/planner/seed/customers + the 13 metrics).
    customers=None keeps the scenario's own customer count; a number overrides it."""
    sc = get_scenario(scenario)
    if customers is not None:
        sc.config_overrides["num_customers"] = customers
    result = Simulation(Config(seed=seed), planner, sc, record=False).run()
    row = {"scenario": scenario, "planner": planner, "seed": seed,
           "customers": result.config.num_customers}
    row.update(result.metrics)
    return row


def _run_job(job):                       # top-level so it can be pickled by multiprocessing
    return run_one(*job)


def _progress(i, n, row, t0):
    print(f"[{i}/{n}] {row['scenario']:<13} {row['planner']:<6} seed={row['seed']:<3} "
          f"customers={row['customers']:<3} delivered={row['delivered']:<3} "
          f"({time.perf_counter() - t0:.0f}s elapsed)", flush=True)


def run_grid(scenarios, planners, seeds, customers, workers: int = 1, verbose: bool = False) -> list[dict]:
    """All combinations -> list of rows (same order every time). workers > 1 runs them in parallel."""
    jobs = [(s, p, seed, c) for s in scenarios for c in customers for p in planners for seed in seeds]
    rows, t0 = [], time.perf_counter()
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            for i, row in enumerate(ex.map(_run_job, jobs), 1):
                rows.append(row)
                if verbose:
                    _progress(i, len(jobs), row, t0)
    else:
        for i, job in enumerate(jobs, 1):
            rows.append(_run_job(job))
            if verbose:
                _progress(i, len(jobs), rows[-1], t0)
    return rows


# ----------------------------------------------------------------------
# output
# ----------------------------------------------------------------------
def save_csv(rows, path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=ID_COLS + list(METRIC_KEYS))
        w.writeheader()
        w.writerows(rows)
    return path


def _mean_std(values):
    vals = [float(v) for v in values]
    return statistics.fmean(vals), (statistics.stdev(vals) if len(vals) > 1 else 0.0)


def summarize(rows) -> list[dict]:
    """Mean and sample std of every metric per (scenario, planner, customers) group.
    Each item: scenario, planner, customers, n, <metric>_mean, <metric>_std."""
    groups: dict = {}
    for r in rows:
        groups.setdefault((r["scenario"], r["planner"], r["customers"]), []).append(r)
    out = []
    for (scenario, planner, customers), grp in groups.items():
        item = {"scenario": scenario, "planner": planner, "customers": customers, "n": len(grp)}
        for m in METRIC_KEYS:
            item[f"{m}_mean"], item[f"{m}_std"] = _mean_std([g[m] for g in grp])
        out.append(item)
    return out


def write_summary_md(summary, path, title: str = "Comparison summary") -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# {title}", "", "Values are mean ± std over seeds (n = number of seeds).", ""]
    header = "| scenario | planner | n | " + " | ".join(label for _, label, _ in _MD_COLUMNS) + " |"
    sep = "|" + "---|" * (3 + len(_MD_COLUMNS))
    for c in sorted({r["customers"] for r in summary}):
        lines += [f"## customers = {c}", "", header, sep]
        for r in (r for r in summary if r["customers"] == c):
            cells = [f"{r[k + '_mean']:.{d}f} ± {r[k + '_std']:.{d}f}" for k, _, d in _MD_COLUMNS]
            lines.append(f"| {r['scenario']} | {r['planner']} | {r['n']} | " + " | ".join(cells) + " |")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


# ----------------------------------------------------------------------
# command line
# ----------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description="ACO vs Nearest Neighbor vs Random over scenarios and seeds")
    ap.add_argument("--quick", action="store_true", help="small grid (2 scenarios, 3 seeds, 2 sizes)")
    ap.add_argument("--seeds", type=int, default=None, help="number of seeds (0..N-1); default 10 (quick: 3)")
    ap.add_argument("--customers", type=int, nargs="+", default=None, help="default 10 20 30 50 (quick: 10 20)")
    ap.add_argument("--scenarios", nargs="+", choices=SCENARIO_NAMES, default=None)
    ap.add_argument("--planners", nargs="+", choices=PLANNERS, default=list(PLANNERS))
    ap.add_argument("--workers", type=int, default=1, help="parallel processes (default 1)")
    ap.add_argument("--chart-customers", type=int, default=None,
                    help="customer size used for the bar charts (default: the one closest to 20)")
    args = ap.parse_args(argv)

    import matplotlib
    matplotlib.use("Agg")
    from src.visualization import plot_comparison

    scenarios = args.scenarios or (["normal", "breakdown"] if args.quick else list(SCENARIO_NAMES))
    seeds = range(args.seeds if args.seeds is not None else (3 if args.quick else 10))
    customers = args.customers or ([10, 20] if args.quick else [10, 20, 30, 50])
    suffix = "_quick" if args.quick else ""

    total = len(scenarios) * len(args.planners) * len(seeds) * len(customers)
    print(f"running {total} simulations ({len(scenarios)} scenarios x {len(args.planners)} planners "
          f"x {len(seeds)} seeds x {len(customers)} sizes), workers={args.workers}", flush=True)
    t0 = time.perf_counter()
    rows = run_grid(scenarios, args.planners, seeds, customers, workers=args.workers, verbose=True)
    print(f"done in {time.perf_counter() - t0:.0f}s")

    csv_path = save_csv(rows, ROOT / "results" / f"compare{suffix}.csv")
    md_path = write_summary_md(summarize(rows), ROOT / "results" / f"summary{suffix}.md",
                               "Comparison summary" + (" (quick)" if args.quick else ""))
    ref = args.chart_customers or min(customers, key=lambda c: abs(c - 20))
    ref_rows = [r for r in rows if r["customers"] == ref]
    for metric in CHART_METRICS:
        plot_comparison(ref_rows, metric, ROOT / "docs" / "images" / f"compare{suffix}_{metric}.png",
                        title=f"{metric}  |  {ref} customers  (mean ± std over seeds)")
    print(f"csv:     {csv_path}\nsummary: {md_path}\ncharts:  docs/images/compare{suffix}_*.png  ({ref} customers)")

    bad = sum(1 for r in rows if r["capacity_violations"] > 0)
    unfinished = sum(1 for r in rows if r["delivery_rate"] < 1.0)
    print(f"capacity violations in {bad} runs (must be 0) | runs with delivery_rate < 1: {unfinished}")
    return rows


if __name__ == "__main__":
    main()