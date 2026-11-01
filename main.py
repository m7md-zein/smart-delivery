from config import DEFAULT_CONFIG
from src.environment import CityEnvironment
from src.visualization import draw_city, show


def main():
    env = CityEnvironment(DEFAULT_CONFIG)
    print(env.summary())

    for t in range(1, 101):
        env.step(t)
    print("Active jams after 100 ticks:", len(env.jammed_edges()))

    a, b = 0, 1
    print(f"Depot -> C1: distance {env.distance(a, b):.0f} m, "
          f"time {env.true_travel_time(a, b):.0f} s")

    seen = env.observe(0)
    print("Streets visible from depot:", len(seen), "of", env.graph.number_of_edges())

    # رسم تجريبي: Route واحد من الـ Depot لـ C1 و C2 و C3 ورجوع
    demo_route = {"Demo route": [0, 1, 2, 3, 0]}
    draw_city(env, routes=demo_route)
    show()


if __name__ == "__main__":
    main()