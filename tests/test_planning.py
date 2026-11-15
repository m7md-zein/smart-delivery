"""
test_planning.py
اختبارات عضو 2: ACOPlanner + Baselines.
"""
import numpy as np
import pytest

from config import Config
from src.environment import CityEnvironment
from src.planning.aco import ACOPlanner
from src.planning.baselines import nearest_neighbor, random_route
from src.planning.utils import clean_targets, is_valid_route, route_cost


def make_problem(seed=0, n=15):
    """مسألة حقيقية من البيئة: cost_fn جاية من cost_matrix زي ما الـ Contract بيقول."""
    env = CityEnvironment(Config(seed=seed, num_customers=n))
    m = env.cost_matrix(list(range(n + 1)))
    return list(range(1, n + 1)), (lambda a, b: float(m[a, b]))


# ---------------------------------------------------------------- صحة الـ Route
def test_aco_route_is_valid():
    targets, f = make_problem()
    route = ACOPlanner(10, 20, seed=1).plan(0, targets, f)
    assert route[0] == 0 and route[-1] == 0
    assert is_valid_route(route, 0, targets)
    assert len(route) == len(targets) + 2


@pytest.mark.parametrize("planner", [
    lambda t, f: nearest_neighbor(0, t, f),
    lambda t, f: random_route(0, t, f, seed=3),
])
def test_baselines_routes_are_valid(planner):
    targets, f = make_problem()
    assert is_valid_route(planner(targets, f), 0, targets)


def test_no_targets_and_single_target():
    _, f = make_problem()
    assert ACOPlanner(5, 5, seed=0).plan(0, [], f) == [0, 0]
    assert ACOPlanner(5, 5, seed=0).plan(0, [4], f) == [0, 4, 0]
    assert nearest_neighbor(0, [], f) == [0, 0]
    assert random_route(0, [], f) == [0, 0]


def test_duplicates_and_start_in_targets_are_ignored():
    targets, f = make_problem(n=6)
    messy = targets + targets[:3] + [0]
    route = ACOPlanner(5, 10, seed=0).plan(0, messy, f)
    assert is_valid_route(route, 0, targets)
    assert is_valid_route(nearest_neighbor(0, messy, f), 0, targets)
    assert clean_targets(0, messy) == targets


def test_start_can_be_any_location():
    targets, f = make_problem(n=8)
    route = ACOPlanner(5, 10, seed=0).plan(3, [t for t in targets if t != 3] + [0], f)
    assert route[0] == route[-1] == 3
    assert sorted(route[1:-1]) == sorted([t for t in targets if t != 3] + [0])


# ---------------------------------------------------------------- الجودة
def test_aco_never_worse_than_random():
    for seed in range(5):
        targets, f = make_problem(seed=seed)
        aco = route_cost(ACOPlanner(20, 50, seed=seed).plan(0, targets, f), f)
        rnd = route_cost(random_route(0, targets, f, seed=seed), f)
        assert aco <= rnd


def test_aco_beats_nearest_neighbor_on_average():
    aco_c, nn_c, wins = [], [], 0
    for seed in range(10):
        targets, f = make_problem(seed=seed, n=20)
        a = route_cost(ACOPlanner(20, 50, seed=seed).plan(0, targets, f), f)
        n = route_cost(nearest_neighbor(0, targets, f), f)
        aco_c.append(a); nn_c.append(n); wins += a <= n + 1e-9
    assert np.mean(aco_c) < np.mean(nn_c)
    assert wins >= 7            # "غالبًا" ≤ Nearest Neighbor


def test_aco_finds_optimum_on_small_instance():
    """على 7 عملاء نقدر نجرب كل الترتيبات (7! = 5040) ونتأكد إن ACO بيلاقي الأمثل."""
    from itertools import permutations
    targets, f = make_problem(seed=2, n=7)
    best = min(route_cost([0, *p, 0], f) for p in permutations(targets))
    got = route_cost(ACOPlanner(20, 50, seed=0).plan(0, targets, f), f)
    assert got == pytest.approx(best, rel=1e-9)


# ---------------------------------------------------------------- Convergence
def test_history_is_monotone_and_matches_result():
    targets, f = make_problem()
    p = ACOPlanner(10, 30, seed=0)
    route = p.plan(0, targets, f)
    assert len(p.history) == len(p.iter_best) == 30
    assert all(b <= a + 1e-9 for a, b in zip(p.history, p.history[1:]))
    assert p.history[-1] == pytest.approx(route_cost(route, f))
    assert p.last_cost == pytest.approx(route_cost(route, f))


def test_aco_improves_over_iterations():
    targets, f = make_problem(seed=1, n=25)
    p = ACOPlanner(20, 50, seed=0, local_search=False)
    p.plan(0, targets, f)
    assert p.history[-1] < p.history[0]


# ---------------------------------------------------------------- التكرار والـ seed
def test_same_seed_same_route_and_random_differs_by_seed():
    targets, f = make_problem()
    r1 = ACOPlanner(10, 20, seed=5).plan(0, targets, f)
    r2 = ACOPlanner(10, 20, seed=5).plan(0, targets, f)
    assert r1 == r2
    assert random_route(0, targets, f, seed=1) == random_route(0, targets, f, seed=1)
    assert random_route(0, targets, f, seed=1) != random_route(0, targets, f, seed=2)


# ---------------------------------------------------------------- حالات خاصة
def test_works_with_agent_traffic_estimate():
    """زي ما الـ Agent هيستخدمها: cost_matrix بتقدير المرور (known_traffic)."""
    env = CityEnvironment(Config(seed=0, num_customers=10))
    for t in range(1, 40):
        env.step(t)
    known = env.observe(0)
    ids = list(range(11))
    m = env.cost_matrix(ids, traffic=known)
    route = ACOPlanner(10, 20, seed=0).plan(0, ids[1:], lambda a, b: m[a, b])
    assert is_valid_route(route, 0, ids[1:])


def test_asymmetric_costs_supported():
    rng = np.random.default_rng(0)
    m = rng.uniform(10, 100, (9, 9))
    np.fill_diagonal(m, 0)
    f = lambda a, b: float(m[a, b])
    for ls in (True, False):
        p = ACOPlanner(10, 30, seed=0, local_search=ls)
        route = p.plan(0, list(range(1, 9)), f)
        assert is_valid_route(route, 0, range(1, 9))
        assert p.last_cost <= route_cost(random_route(0, range(1, 9), f, seed=0), f)


def test_scale_invariant_and_zero_costs():
    targets = [1, 2, 3, 4]
    zero = lambda a, b: 0.0
    assert is_valid_route(ACOPlanner(5, 5, seed=0).plan(0, targets, zero), 0, targets)
    line = lambda a, b: abs(a - b) * 1e6          # أرقام كبيرة جدًا
    r = ACOPlanner(10, 20, seed=0).plan(0, targets, line)
    assert route_cost(r, line) == pytest.approx(8e6)   # 0->1->2->3->4->0


@pytest.mark.parametrize("kw", [dict(n_ants=0), dict(n_iter=0), dict(rho=0), dict(rho=1.5),
                                dict(alpha=-1), dict(q=0)])
def test_invalid_parameters_rejected(kw):
    with pytest.raises(ValueError):
        ACOPlanner(**kw)


def test_bad_cost_function_rejected():
    with pytest.raises(ValueError):
        ACOPlanner(5, 5, seed=0).plan(0, [1, 2, 3], lambda a, b: float("nan"))
