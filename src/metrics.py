"""
metrics.py
compute_metrics(result): turns the raw counters of a SimResult into the fixed metrics dict.

Keys (fixed contract): delivered, failed, delivery_rate, total_distance_km, total_time_s,
makespan_ticks, fuel_l, late, capacity_violations, replans, messages_sent, cpu_s, utility_total
"""
from __future__ import annotations

from src.agents.utility import utility

METRIC_KEYS = ["delivered", "failed", "delivery_rate", "total_distance_km", "total_time_s",
               "makespan_ticks", "fuel_l", "late", "capacity_violations", "replans",
               "messages_sent", "cpu_s", "utility_total"]


def compute_metrics(result) -> dict:
    """Compute the metrics dict from result.raw (filled by Simulation.run)."""
    raw = result.raw
    agents = raw["agents"]
    weights = raw["weights"]

    total_orders = raw["total_orders"]
    delivered = raw["delivered"]

    utility_total = 0.0
    for a in agents:
        m = {"distance": a["distance_m"], "time": a["time_s"], "fuel": a["fuel_l"]}
        utility_total += utility(m, weights, delivered=a["delivered"], late=a["late"])

    return {
        "delivered": delivered,
        "failed": raw["failed"],
        "delivery_rate": delivered / total_orders if total_orders else 0.0,
        "total_distance_km": sum(a["distance_m"] for a in agents) / 1000.0,
        "total_time_s": sum(a["time_s"] for a in agents),
        "makespan_ticks": raw["makespan_ticks"],
        "fuel_l": sum(a["fuel_l"] for a in agents),
        "late": sum(a["late"] for a in agents),
        "capacity_violations": raw["capacity_violations"],
        "replans": sum(a["replans"] for a in agents),
        "messages_sent": raw["messages_sent"],
        "cpu_s": sum(a["plan_time_s"] for a in agents),
        "utility_total": utility_total,
    }