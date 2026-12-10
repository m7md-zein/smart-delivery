"""Tests for experiments/compare.py on a tiny grid (member 5)."""
import csv
import statistics

from experiments.compare import ID_COLS, run_grid, run_one, save_csv, summarize, write_summary_md
from src.metrics import METRIC_KEYS

ARGS = (["normal"], ["nn", "random"], [0, 1], [6])          # scenarios, planners, seeds, customers


def without_cpu(rows):
    return [{k: v for k, v in r.items() if k != "cpu_s"} for r in rows]


def test_run_grid_rows():
    rows = run_grid(*ARGS)
    assert len(rows) == 4
    for r in rows:
        assert list(r) == ID_COLS + METRIC_KEYS
        assert r["customers"] == 6 and r["capacity_violations"] == 0


def test_run_grid_is_deterministic():
    assert without_cpu(run_grid(*ARGS)) == without_cpu(run_grid(*ARGS))


def test_run_grid_parallel_matches_serial():
    assert without_cpu(run_grid(*ARGS, workers=2)) == without_cpu(run_grid(*ARGS))


def test_run_one_customers_override():
    row = run_one("rush_orders", "nn", 0, customers=6)
    assert row["customers"] == 6 and row["delivered"] <= 21


def test_save_csv_roundtrip(tmp_path):
    rows = run_grid(*ARGS)
    path = save_csv(rows, tmp_path / "sub" / "out.csv")
    with open(path, newline="", encoding="utf-8") as f:
        back = list(csv.DictReader(f))
    assert list(back[0]) == ID_COLS + METRIC_KEYS
    assert len(back) == 4
    assert [r["planner"] for r in back] == [r["planner"] for r in rows]
    assert float(back[0]["total_distance_km"]) == rows[0]["total_distance_km"]


def test_summarize_mean_std():
    rows = run_grid(*ARGS)
    summary = summarize(rows)
    assert len(summary) == 2
    nn = next(s for s in summary if s["planner"] == "nn")
    vals = [r["total_distance_km"] for r in rows if r["planner"] == "nn"]
    assert nn["n"] == 2
    assert abs(nn["total_distance_km_mean"] - statistics.mean(vals)) < 1e-9
    assert abs(nn["total_distance_km_std"] - statistics.stdev(vals)) < 1e-9


def test_write_summary_md(tmp_path):
    path = write_summary_md(summarize(run_grid(*ARGS)), tmp_path / "s.md")
    text = path.read_text(encoding="utf-8")
    assert "customers = 6" in text and "nn" in text and "random" in text and "±" in text