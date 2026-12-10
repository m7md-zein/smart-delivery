"""
test_visualization.py
Smoke tests للرسم: لازم يشتغل من غير شاشة (Agg)، وshow() ماتفشلش بصمت على جهاز من غير نافذة.
"""
import os
import tempfile

import matplotlib
matplotlib.use("Agg")

from config import Config
from src.environment import CityEnvironment
from src.planning.baselines import nearest_neighbor
from src.visualization import draw_city, show


def test_draw_city_with_routes_does_not_crash():
    env = CityEnvironment(Config(num_customers=8))
    m = env.cost_matrix(list(range(9)))
    route = nearest_neighbor(0, list(range(1, 9)), lambda a, b: m[a, b])
    ax = draw_city(env, routes={"V1": route, "V2": [0, 0]})
    assert ax is not None


def test_show_saves_png_when_headless():
    env = CityEnvironment(Config(num_customers=5))
    draw_city(env)
    with tempfile.TemporaryDirectory() as d:
        target = os.path.join(d, "sub dir", "city.png")      # مسار فيه مسافة ومجلد مش موجود
        assert show(save_path=target) == target
        assert os.path.getsize(target) > 1000

# ---- member 5 additions: animate / plot_dashboard / plot_comparison ----
import matplotlib.pyplot as plt
import pytest

from src.scenarios import Event, Scenario
from src.simulation import Simulation
from src.visualization import animate, plot_comparison, plot_dashboard


def _recorded(events=(), record=True):
    sc = Scenario("viz", events=list(events))
    return Simulation(Config(seed=3, num_customers=6, num_vehicles=2), "nn", sc, record=record).run()


def test_animate_builds_without_window():
    anim = animate(_recorded(), show_window=False, max_frames=20)
    assert anim is not None
    plt.close("all")


def test_animate_saves_gif(tmp_path):
    path = tmp_path / "sub" / "a.gif"
    animate(_recorded(), save_path=str(path), interval_ms=100, max_frames=8)
    assert path.stat().st_size > 1000


def test_animate_needs_history():
    with pytest.raises(ValueError):
        animate(_recorded(record=False))

@pytest.mark.filterwarnings("ignore:Animation was deleted")
def test_animate_and_dashboard_with_events(tmp_path):
    r = _recorded([Event(3, "new_orders", {"count": 2}), Event(5, "breakdown", {"vehicle": "V1"})])
    animate(r, show_window=False, max_frames=20)
    fig = plot_dashboard(r)
    fig.savefig(tmp_path / "d.png")
    assert (tmp_path / "d.png").stat().st_size > 1000
    plt.close("all")


def test_plot_dashboard_without_history(tmp_path):
    fig = plot_dashboard(_recorded(record=False))
    fig.savefig(tmp_path / "d.png")
    assert (tmp_path / "d.png").stat().st_size > 1000
    plt.close("all")


def test_plot_dashboard_on_given_axes():
    _, ax = plt.subplots()
    assert plot_dashboard(_recorded(), ax=ax) is ax
    plt.close("all")


def test_plot_comparison_saves_png(tmp_path):
    rows = [{"scenario": sc, "planner": p, "seed": s, "total_distance_km": 5.0 + i + s * 0.1}
            for sc in ("normal", "breakdown") for i, p in enumerate(("aco", "nn", "random")) for s in range(3)]
    path = tmp_path / "x" / "c.png"
    plot_comparison(rows, "total_distance_km", path)
    assert path.stat().st_size > 1000
    plt.close("all")