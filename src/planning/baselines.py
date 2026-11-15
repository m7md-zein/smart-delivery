"""
baselines.py
خطط المقارنة (Baselines) اللي بنثبت بيها إن ACO أحسن:
  - nearest_neighbor : كل مرة روح لأقرب عميل لسه ماتوصلوش (Greedy).
  - random_route     : ترتيب عشوائي تمامًا.

الاتنين بيرجّعوا Route مرتّب: [start, ..., start]  (نفس شكل ACOPlanner.plan).
"""
import random
from typing import Optional

from src.planning.utils import CostFn, clean_targets


def nearest_neighbor(start: int, targets: list[int], cost_fn: CostFn) -> list[int]:
    """Greedy: من الموقع الحالي روح لأقل تكلفة. لو تعادل، بنختار الأقدم في قايمة targets (ثابت)."""
    remaining = clean_targets(start, targets)
    route = [start]
    current = start
    while remaining:
        nxt = min(remaining, key=lambda t: cost_fn(current, t))
        remaining.remove(nxt)
        route.append(nxt)
        current = nxt
    route.append(start)
    return route


def random_route(start: int, targets: list[int], cost_fn: Optional[CostFn] = None,
                 seed: Optional[int] = None) -> list[int]:
    """ترتيب عشوائي للأهداف. cost_fn موجودة بس علشان الـ signature يطابق الباقي (مش بتتستخدم)."""
    order = clean_targets(start, targets)
    random.Random(seed).shuffle(order)
    return [start, *order, start]
