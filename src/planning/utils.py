"""
utils.py
أدوات صغيرة مشتركة بين الـ ACO والـ Baselines (مفيش اعتماد على باقي المشروع).
"""
from typing import Callable, Iterable, Sequence

CostFn = Callable[[int, int], float]


def clean_targets(start: int, targets: Iterable[int]) -> list[int]:
    """يشيل التكرار ويشيل الـ start من الأهداف، ويحافظ على الترتيب الأصلي."""
    seen = {start}
    out: list[int] = []
    for t in targets:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def route_cost(route: Sequence[int], cost_fn: CostFn) -> float:
    """إجمالي تكلفة الـ Route (مجموع تكلفة كل خطوة)."""
    return float(sum(cost_fn(a, b) for a, b in zip(route[:-1], route[1:])))


def is_valid_route(route: Sequence[int], start: int, targets: Iterable[int]) -> bool:
    """يتأكد إن الـ Route يبدأ وينتهي بـ start وفيه كل الأهداف مرة واحدة بالظبط."""
    want = clean_targets(start, targets)
    if len(route) < 2 or route[0] != start or route[-1] != start:
        return False
    inner = list(route[1:-1])
    return len(inner) == len(want) and set(inner) == set(want)
