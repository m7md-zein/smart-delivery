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
