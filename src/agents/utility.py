"""
utility.py
دالة الـ Utility اللي بتخلّي الـ DeliveryAgent "Utility-Based": بيقارن أكتر من خطة (Route) ويختار الأعلى.

    U = reward * delivered - ( w_d * distance_km + w_t * time_min + w_f * fuel_l + w_late * late )

الوحدات (متّسقة مع config.py):
    distance : متر   (بتتحوّل لكم جوه utility)
    time     : ثانية (بتتحوّل لدقايق جوه utility)
    fuel     : لتر
الأوزان جاية من cfg.utility_weights = {reward, w_d, w_t, w_f, w_late}.

معادلة البنزين (قرار تصميم رقم 4):
    fuel(leg) = distance_km(leg) * fuel_l_per_km * congestion(leg)
    congestion(leg) = max(1, زمن_الرحلة / زمن_الرحلة_من_غير_زحمة)       (زمن من غير زحمة = المسافة / السرعة)
    يعني الزحمة بتزوّد البنزين (وقوف وحركة)، ومن غير زحمة congestion = 1.
"""
from typing import Callable, Mapping, Optional, Sequence

CostFn = Callable[[int, int], float]


def congestion_factor(time_s: float, distance_m: float, speed_mps: float) -> float:
    """نسبة الزحمة لرحلة واحدة: الزمن الفعلي ÷ الزمن من غير زحمة (>= 1 دايمًا)."""
    if time_s <= 0 or distance_m <= 0 or speed_mps <= 0:
        return 1.0
    return max(1.0, time_s / (distance_m / speed_mps))


def route_metrics(route: Sequence[int], cost_fn_time: CostFn, dist_fn: CostFn,
                  fuel_rate: float, *, speed_mps: Optional[float] = None) -> dict:
    """
    مقاييس Route: {"distance": متر, "time": ثانية, "fuel": لتر}.
      cost_fn_time(a, b) : زمن الانتقال (تقدير الـ Agent من known_traffic)
      dist_fn(a, b)      : المسافة بالمتر (env.distance)
      fuel_rate          : لتر لكل كم (cfg.fuel_l_per_km)
      speed_mps          : لو اتبعت، البنزين بيتضرب في الـ congestion لكل رحلة، ولو لأ البنزين = كم × المعدل.
    """
    time_s = dist_m = fuel = 0.0
    for a, b in zip(route[:-1], route[1:]):
        t, d = float(cost_fn_time(a, b)), float(dist_fn(a, b))
        cong = congestion_factor(t, d, speed_mps) if speed_mps else 1.0
        time_s += t
        dist_m += d
        fuel += d / 1000.0 * fuel_rate * cong
    return {"distance": dist_m, "time": time_s, "fuel": fuel}


def utility(metrics: Mapping[str, float], weights: Mapping[str, float],
            delivered: int, late: int = 0) -> float:
    """U = reward*delivered - (w_d*km + w_t*min + w_f*liter + w_late*late). كل ما زادت كان أحسن."""
    cost = (weights["w_d"] * metrics["distance"] / 1000.0
            + weights["w_t"] * metrics["time"] / 60.0
            + weights["w_f"] * metrics["fuel"]
            + weights["w_late"] * late)
    return weights["reward"] * delivered - cost


def route_arrival_times(route: Sequence[int], cost_fn_time: CostFn) -> list[float]:
    """زمن الوصول (ثواني من بداية الـ Route) لكل محطة. أول محطة = 0."""
    out, t = [0.0], 0.0
    for a, b in zip(route[:-1], route[1:]):
        t += float(cost_fn_time(a, b))
        out.append(t)
    return out


def count_late(route: Sequence[int], deadlines: Mapping[int, Optional[int]], cost_fn_time: CostFn,
               now_tick: int = 0, tick_seconds: float = 5.0) -> int:
    """
    عدد الأوردرات اللي هتتأخر لو مشينا على الـ Route.
      deadlines: {location_id: deadline_tick أو None}   (None = مفيش موعد = عمره ما بيتأخر)
    """
    late = 0
    for loc, sec in zip(route, route_arrival_times(route, cost_fn_time)):
        dl = deadlines.get(loc)
        if dl is not None and now_tick + sec / tick_seconds > dl:
            late += 1
    return late
