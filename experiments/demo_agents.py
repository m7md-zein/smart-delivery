"""
demo_agents.py
تشغيل أسطول DeliveryAgent + Dispatcher + MessageBus على المدينة (عضو 3).
ده Loop مصغّر لإثبات إن الأجزاء شغالة مع بعض، والـ Simulation الكامل (Metrics والمقارنات) عند عضو 4.

    python -m experiments.demo_agents                       # تشغيل عادي
    python -m experiments.demo_agents --jam 0.3             # زحمة كتير (بيبان الـ Replan والرسايل)
    python -m experiments.demo_agents --breakdown 8         # V1 بتتعطّل عند tick 8 والأوردرات بتتوزّع على الباقي
    python -m experiments.demo_agents --plot                # يرسم Routes اللي اتمشت فعلًا
"""
import argparse

from config import Config
from src.agents.delivery_agent import make_fleet
from src.agents.dispatcher import Dispatcher
from src.agents.messaging import MessageBus
from src.environment import CityEnvironment
from src.models import DELIVERED


def run(cfg: Config, breakdown_tick: int | None = None):
    env = CityEnvironment(cfg)
    fleet = make_fleet(env)
    disp = Dispatcher(fleet)
    bus = MessageBus()
    bus.register(disp)
    bus.register_all(fleet)

    t = 0
    for t in range(1, cfg.max_ticks + 1):
        env.step(t)
        if breakdown_tick == t:
            fleet[0].breakdown(bus)
        disp.step(env, bus)
        for a in fleet:
            a.step(env, bus)
        if all(o.status == DELIVERED for o in env.orders) and all(a.is_idle_at_depot or a.broken for a in fleet):
            break
    return env, fleet, disp, bus, t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--jam", type=float, default=None, help="jam_probability")
    ap.add_argument("--breakdown", type=int, default=None, help="tick عطل V1")
    ap.add_argument("--plot", action="store_true")
    args = ap.parse_args()

    kw = {"seed": args.seed}
    if args.jam is not None:
        kw.update(jam_probability=args.jam, jam_duration=25)
    cfg = Config(**kw)
    env, fleet, disp, bus, t = run(cfg, args.breakdown)

    done = sum(o.status == DELIVERED for o in env.orders)
    print(env.summary())
    print(f"\nخلّصنا في {t} tick ({t * cfg.tick_seconds / 60:.1f} دقيقة) | اتسلّم {done}/{len(env.orders)} أوردر\n")
    print(f"{'Agent':<6}{'سلّم':>5}{'رحلات':>7}{'كم':>7}{'دقيقة':>8}{'لتر':>7}{'Replan':>8}{'خطط':>5}{'CPU(s)':>8}  حالة")
    for a in fleet:
        s = a.stats()
        print(f"{a.id:<6}{s['delivered']:>5}{s['trips']:>7}{s['distance_m'] / 1000:>7.2f}{s['time_s'] / 60:>8.1f}"
              f"{s['fuel_l']:>7.2f}{s['replans']:>8}{s['plans']:>5}{s['plan_time_s']:>8.2f}  {a.status}")
    print("\nالرسايل:", bus.stats())
    print(f"Dispatcher: وزّع {disp.assigned_count} (منهم {disp.reassigned_count} إعادة توزيع) | فشل {len(disp.failed_orders)}")
    for a in fleet:
        if a.replan_log:
            print(f"  {a.id} replans:", a.replan_log)

    if args.plot:
        from src.visualization import draw_city, show
        draw_city(env, routes={a.id: a.trail for a in fleet}, title="Routes اللي اتمشت فعلًا (ACO + Utility + Replan)")
        show()


if __name__ == "__main__":
    main()
