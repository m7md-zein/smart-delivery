"""
main.py - تشغيل تجريبي كامل.

    python main.py             # يطبع النتايج ويفتح نافذة الرسم (لو مفيش شاشة بيحفظ صورة)
    python main.py --no-show   # يحفظ الرسم في docs/images/city.png من غير ما يفتح نافذة
"""
import sys

# على ويندوز ممكن الكونسول يكون بترميز قديم؛ نمنع أي UnicodeEncodeError في الطباعة
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(errors="replace")

from config import DEFAULT_CONFIG
from src.environment import CityEnvironment
from src.planning.aco import ACOPlanner
from src.planning.baselines import nearest_neighbor, random_route
from src.planning.utils import route_cost
from src.visualization import draw_city, show


def main():
    cfg = DEFAULT_CONFIG
    env = CityEnvironment(cfg)
    print(env.summary())

    for t in range(1, 101):
        env.step(t)
    print("Active jams after 100 ticks:", len(env.jammed_edges()))

    a, b = 0, 1
    print(f"Depot -> C1: distance {env.distance(a, b):.0f} m, "
          f"time {env.true_travel_time(a, b):.0f} s")

    seen = env.observe(0)
    print("Streets visible from depot:", len(seen), "of", env.graph.number_of_edges())

    # ---- تخطيط Route واحد لكل العملاء: ACO مقابل الـ Baselines ----
    # (تقسيم الأوردرات على العربيات بالسعة هو شغل الـ Dispatcher - عضو 3)
    ids = list(range(len(env.locations)))
    m = env.cost_matrix(ids, traffic=env.observe(0))         # تقدير الـ Agent، مش المرور الحقيقي
    cost_fn = lambda x, y: m[x, y]
    targets = ids[1:]

    planner = ACOPlanner(cfg.aco_ants, cfg.aco_iterations, cfg.aco_alpha,
                         cfg.aco_beta, cfg.aco_rho, cfg.aco_q, seed=cfg.seed)
    routes = {
        "ACO": planner.plan(0, targets, cost_fn),
        "Nearest Neighbor": nearest_neighbor(0, targets, cost_fn),
        "Random": random_route(0, targets, cost_fn, seed=cfg.seed),
    }
    print("\nRoute time over all customers:")
    for name, r in routes.items():
        print(f"  {name:<17} {route_cost(r, cost_fn):7.0f} s")

    draw_city(env, routes={"ACO": routes["ACO"]}, title="ACO route (all customers, single vehicle)")
    show(force_save="--no-show" in sys.argv)


if __name__ == "__main__":
    main()
