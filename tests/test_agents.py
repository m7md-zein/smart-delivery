"""
test_agents.py
اختبارات عضو 3: Utility + MessageBus + Dispatcher + DeliveryAgent (وتكاملهم مع البيئة والـ ACO).
"""
import pytest

from config import Config
from src.agents.delivery_agent import DeliveryAgent, FunctionPlanner, make_fleet
from src.agents.dispatcher import Dispatcher, assign_orders
from src.agents.messaging import DISPATCHER_ID, MessageBus
from src.agents.utility import congestion_factor, count_late, route_metrics, utility
from src.environment import CityEnvironment
from src.models import (ASSIGNED, DELIVERED, ORDER_REASSIGN, PENDING, STATUS, TRAFFIC_UPDATE,
                        Message, Order)
from src.planning.aco import ACOPlanner
from src.planning.baselines import nearest_neighbor, random_route

FAST = dict(aco_ants=8, aco_iterations=15)


def make_env(**kw):
    return CityEnvironment(Config(**{**FAST, **kw}))


def run_sim(env, fleet, disp, bus, max_ticks=400, hook=None):
    """Loop مصغّر زي اللي هيعمله Simulation: env.step -> dispatcher -> العربيات."""
    for t in range(1, max_ticks + 1):
        env.step(t)
        if hook:
            hook(t)
        disp.step(env, bus)
        for a in fleet:
            a.step(env, bus)
            assert a.load <= a.capacity                      # السعة مش بتتخطّى أبدًا
        if all(o.status == DELIVERED for o in env.orders) and all(a.is_idle_at_depot or a.broken for a in fleet):
            return t
    return max_ticks


def setup(env=None, n=None, **kw):
    env = env or make_env(**kw)
    fleet = make_fleet(env, n=n)
    disp = Dispatcher(fleet)
    bus = MessageBus()
    bus.register(disp)
    bus.register_all(fleet)
    return env, fleet, disp, bus


# ======================================================================
# Utility
# ======================================================================
LINE = {(0, 1): 100.0, (1, 2): 200.0, (2, 0): 300.0}          # مسافات (م) لمسار 0 -> 1 -> 2 -> 0
W = dict(reward=100.0, w_d=1.0, w_t=2.0, w_f=3.0, w_late=10.0)


def test_route_metrics_sums_legs():
    m = route_metrics([0, 1, 2, 0], lambda a, b: 10.0, lambda a, b: LINE[(a, b)], fuel_rate=0.12)
    assert m["distance"] == pytest.approx(600.0)
    assert m["time"] == pytest.approx(30.0)
    assert m["fuel"] == pytest.approx(0.6 * 0.12)             # بدون speed: كم × المعدل


def test_congestion_raises_fuel():
    free = route_metrics([0, 1], lambda a, b: 100 / 8.0, lambda a, b: 100.0, 0.12, speed_mps=8.0)
    jam = route_metrics([0, 1], lambda a, b: 2 * 100 / 8.0, lambda a, b: 100.0, 0.12, speed_mps=8.0)
    assert jam["fuel"] == pytest.approx(2 * free["fuel"])
    assert congestion_factor(5, 100, 8) == 1.0                # الزمن أقل من المثالي -> 1 (مفيش مكافأة)
    assert congestion_factor(0, 100, 8) == 1.0


def test_utility_formula_and_monotonic():
    m = {"distance": 2000.0, "time": 600.0, "fuel": 0.5}
    # 100*3 - (1*2 + 2*10 + 3*0.5 + 10*1) = 300 - 33.5
    assert utility(m, W, delivered=3, late=1) == pytest.approx(266.5)
    worse = {"distance": 3000.0, "time": 600.0, "fuel": 0.5}
    assert utility(worse, W, 3) < utility(m, W, 3)            # أبعد = أقل
    assert utility(m, W, 4) > utility(m, W, 3)                # توصيل أكتر = أعلى
    assert utility(m, W, 3, late=2) < utility(m, W, 3, late=1)


def test_count_late():
    f = lambda a, b: 50.0                                     # 50 ثانية = 10 ticks لكل رحلة
    # الوصول: المحطة 1 عند tick 10، المحطة 2 عند tick 20
    assert count_late([0, 1, 2, 0], {1: 15, 2: 15}, f, 0, 5.0) == 1
    assert count_late([0, 1, 2, 0], {1: None, 2: None}, f, 0, 5.0) == 0
    assert count_late([0, 1, 2, 0], {1: 15, 2: 15}, f, 10, 5.0) == 2     # بدأنا متأخرين tick 10


# ======================================================================
# MessageBus
# ======================================================================
class Stub:
    def __init__(self, i, capacity=10):
        self.id, self.capacity, self.inbox = i, capacity, []

    @property
    def free_capacity(self):
        return self.capacity


def test_bus_direct_and_broadcast():
    a, b, c = Stub("A"), Stub("B"), Stub("C")
    bus = MessageBus()
    bus.register_all([a, b, c])
    assert bus.send(Message("A", "B", STATUS, {"x": 1})) == 1
    assert len(b.inbox) == 1 and not a.inbox and not c.inbox
    assert bus.broadcast("A", TRAFFIC_UPDATE, {"traffic": {}}) == 2      # ما عدا المرسل
    assert not a.inbox and len(b.inbox) == 2 and len(c.inbox) == 1


def test_bus_unknown_receiver_and_stats():
    bus = MessageBus()
    bus.register(Stub("A"))
    assert bus.send(Message("A", "ZZZ", STATUS)) == 0
    assert bus.dropped == 1 and bus.sent == 1
    assert bus.stats()["type_STATUS"] == 1
    with pytest.raises(ValueError):
        bus.register(Stub("A"))


# ======================================================================
# assign_orders
# ======================================================================
def orders_of(demands):
    return [Order(id=i, location_id=i, demand=d) for i, d in enumerate(demands, start=1)]


def test_assign_respects_capacity_and_no_duplicates():
    for seed in range(8):
        env = make_env(seed=seed)
        agents = [Stub(f"V{i}", 25) for i in range(3)]
        res = assign_orders(env.orders, agents, env)
        ids = [o.id for lst in res.values() for o in lst]
        assert len(ids) == len(set(ids))
        for a in agents:
            assert sum(o.demand for o in res[a.id]) <= a.capacity


def test_assign_places_everything_when_feasible():
    env = make_env(seed=3)
    total = sum(o.demand for o in env.orders)
    assert total <= 75
    res = assign_orders(env.orders, [Stub(f"V{i}", 25) for i in range(3)], env)
    assert sum(len(v) for v in res.values()) == len(env.orders)


def test_assign_leaves_overflow_unassigned():
    agents = [Stub("A", 10), Stub("B", 10)]
    res = assign_orders(orders_of([8, 8, 8]), agents)                 # بدون env -> First-Fit
    assert sum(len(v) for v in res.values()) == 2
    assert all(sum(o.demand for o in v) <= 10 for v in res.values())


def test_assign_sweep_is_balanced_and_clustered():
    env = make_env(seed=1)
    agents = [Stub(f"V{i}", 25) for i in range(3)]
    res = assign_orders(env.orders, agents, env)
    loads = [sum(o.demand for o in v) for v in res.values()]
    assert max(loads) - min(loads) <= 8
    assert all(len(v) > 0 for v in res.values())


def test_assign_skips_broken_and_nearest_strategy():
    env = make_env(seed=2)
    a, b = Stub("A", 25), Stub("B", 25)
    b.broken = True
    res = assign_orders(env.orders[:5], [a, b], env, strategy="nearest")
    assert res["B"] == [] and len(res["A"]) == 5


def test_nearest_goes_to_closest_agent():
    env = make_env(seed=2)
    target = env.orders[0]

    class Near(Stub):
        def __init__(self, i, anchor):
            super().__init__(i, 25)
            self.anchor = anchor

        def anchor_locations(self):
            return [self.anchor]

    near, far = Near("near", target.location_id), Near("far", env.depot_id)
    res = assign_orders([target], [far, near], env, strategy="nearest")
    assert res["near"] == [target]


# ======================================================================
# DeliveryAgent
# ======================================================================
def test_accept_orders_never_exceeds_capacity():
    env, fleet, *_ = setup()
    v = fleet[0]
    orders = [Order(id=100 + i, location_id=1, demand=10) for i in range(4)]
    rejected = v.accept_orders(orders)
    assert len(rejected) == 2 and v.load == 20 and v.free_capacity == 5
    assert all(o.status == ASSIGNED for o in v.assigned_orders)


def test_single_agent_delivers_everything_with_valid_route():
    env = make_env(num_customers=6)
    env, fleet, disp, bus = setup(env, n=1)
    run_sim(env, fleet, disp, bus)
    v = fleet[0]
    assert all(o.status == DELIVERED and o.delivered_at is not None for o in env.orders)
    assert v.trail[0] == v.trail[-1] == env.depot_id
    assert sorted(x for x in v.trail if x != env.depot_id) == sorted(o.location_id for o in env.orders)
    assert v.is_idle_at_depot and v.trips >= 1
    assert v.distance_m > 0 and v.time_s > 0 and v.fuel_l > 0


def test_fleet_delivers_all_orders_with_capacity_ok():
    for seed in (1, 4):
        env, fleet, disp, bus = setup(seed=seed)
        t = run_sim(env, fleet, disp, bus)
        assert t < 400
        assert all(o.status == DELIVERED for o in env.orders)
        assert sum(len(a.delivered_orders) for a in fleet) == len(env.orders)


def test_multi_trip_when_demand_exceeds_fleet_capacity():
    env = make_env(num_customers=12, demand_min=4, demand_max=5, vehicle_capacity=12)
    env, fleet, disp, bus = setup(env, n=1)
    run_sim(env, fleet, disp, bus, max_ticks=600)
    assert all(o.status == DELIVERED for o in env.orders)
    assert fleet[0].trips >= 3                                 # لازم رحلات متعددة (12 عميل × ~4.5 على سعة 12)


def test_perceive_is_partial_and_uses_sensor_radius():
    env, fleet, disp, bus = setup()
    for t in range(1, 30):
        env.step(t)
    v = fleet[0]
    v.perceive(env)
    total = env.graph.number_of_edges()
    visible = len(env.observe_xy(v.x, v.y))
    assert 0 < visible < total
    assert set(v.known_traffic) <= set(env.observe_xy(v.x, v.y))       # ماعرفش غير اللي شافه


def test_known_traffic_decays_back_to_free_flow():
    env, fleet, *_ = setup()
    v = fleet[0]
    v._env = env
    far = ((5, 4), (6, 4))                                              # بعيد عن الـ Depot، مش في الحسّاس
    assert far not in env.observe_xy(v.x if v.x is not None else env.locations[0].x,
                                     v.y if v.y is not None else env.locations[0].y)
    v.known_traffic[far] = 3.0
    for _ in range(3):
        v.perceive(env)
    assert 1.0 < v.known_traffic[far] < 3.0
    for _ in range(200):
        v.perceive(env)
    assert far not in v.known_traffic


def test_traffic_update_message_is_merged_and_not_echoed():
    env, fleet, disp, bus = setup()
    a, b = fleet[0], fleet[1]
    edge = ((0, 0), (1, 0))                                              # ركن بعيد عن الـ Depot
    assert edge not in env.observe_xy(b.x if b.x is not None else env.locations[0].x,
                                      b.y if b.y is not None else env.locations[0].y)
    bus.send(Message(a.id, b.id, TRAFFIC_UPDATE, {"traffic": {edge: 3.0}}))
    b.perceive(env)
    assert b.known_traffic[edge] == 3.0                                  # اتعرف من الرسالة مش من الحسّاس
    assert b._shared[edge] == 3.0
    assert edge not in b._to_share                                       # مابنبلّغش بنفس الخبر تاني


def test_jam_seen_by_one_agent_reaches_another_via_bus():
    env, fleet, disp, bus = setup()
    a, b = fleet[0], fleet[1]
    # نحط عربية b بعيد، وزحمة جنب a
    far = env.locations[1]
    b.x, b.y = far.x, far.y
    edge = ((3, 2), (4, 2))
    env.graph[edge[0]][edge[1]]["traffic"] = 4.0
    a.x, a.y = env.node_xy((3, 2))
    assert edge in env.observe_xy(a.x, a.y)
    assert edge not in env.observe_xy(b.x, b.y)
    a.perceive(env)
    a.act(env, bus)                                                      # بيبلّغ
    assert any(m.type == TRAFFIC_UPDATE for m in b.inbox)
    b.perceive(env)
    assert b.known_traffic[edge] >= 3.5


def test_replan_on_new_incident_on_route():
    env, fleet, disp, bus = setup(seed=1, jam_probability=0.0)
    run_ticks = 3
    for t in range(1, run_ticks + 1):
        env.step(t)
        disp.step(env, bus)
        for a in fleet:
            a.step(env, bus)
    v = next(a for a in fleet if a.legs)
    before = v.plan_count
    # نعمل حادثة على أول شارع في الـ Route الجاي
    leg = next(l for l in v.legs if l.edges)
    (u, w), _ = leg.edges[0]
    env.graph[u][w]["traffic"] = 5.0
    v._ticks_since_plan = 10
    v.x, v.y = env.node_xy(u)
    v.perceive(env)
    v.decide()
    assert v.plan_count == before + 1
    assert v.replan_log and v.replan_log[-1][1] == "incident"
    assert v._plan_traffic[(u, w)] >= 5.0 - 1e-9


def test_no_replan_when_nothing_changes():
    env, fleet, disp, bus = setup(seed=1, jam_probability=0.0, traffic_noise_std=0.0)
    for t in range(1, 6):
        env.step(t)
        disp.step(env, bus)
        for a in fleet:
            a.step(env, bus)
    assert all(a.replan_count == 0 for a in fleet)
    assert all(a.plan_count <= 1 for a in fleet)


def test_utility_picks_the_better_candidate_plan():
    env = make_env(num_customers=6)

    class Fixed:
        def __init__(self, order):
            self.order = order

        def plan(self, start, targets, cost_fn):
            return [start, *self.order, start]

    env0, fleet, disp, bus = setup(env, n=1)
    probe = DeliveryAgent("P", 25, env.depot_id, env.cfg.utility_weights, Fixed([]), env.cfg)
    probe.accept_orders(env.orders)
    targets = [o.location_id for o in env.orders]
    ids = [env.depot_id, *targets]
    M = env.cost_matrix(ids, traffic={})
    cf = lambda a, b: M[ids.index(a), ids.index(b)]
    good = nearest_neighbor(env.depot_id, targets, cf)[1:-1]
    worst = max([targets, targets[::-1], sorted(targets)], key=lambda p: sum(cf(a, b) for a, b in zip([0] + p, p + [0])))
    agent = DeliveryAgent("A", 25, env.depot_id, env.cfg.utility_weights, Fixed(worst), env.cfg,
                          alt_planners=[Fixed(good)])
    agent.accept_orders(env.orders)
    agent.perceive(env)
    agent.decide()
    assert agent.route[0] == agent.route[-1] == env.depot_id
    assert agent.last_utility is not None
    if list(good) != list(worst):
        assert agent.route[1:-1] == list(good)                          # اختار الأعلى Utility
    cost_chosen = sum(cf(a, b) for a, b in zip(agent.route[:-1], agent.route[1:]))
    cost_worst = sum(cf(a, b) for a, b in zip([0] + worst, worst + [0]))
    assert cost_chosen <= cost_worst + 1e-9


def test_baseline_planners_work_inside_agent():
    env = make_env(num_customers=6)
    for fn, kw in ((nearest_neighbor, {}), (random_route, {"seed": 3})):
        env2 = make_env(num_customers=6)
        planner = FunctionPlanner(fn, **kw)
        fleet = make_fleet(env2, n=1, planner_factory=lambda k, p=planner: [p])
        disp = Dispatcher(fleet)
        bus = MessageBus()
        bus.register(disp)
        bus.register_all(fleet)
        run_sim(env2, fleet, disp, bus)
        assert all(o.status == DELIVERED for o in env2.orders)


def test_mid_trip_replan_keeps_route_valid():
    """Replan في نص الرحلة (من غير ما نبدأ من الـ Depot): لازم الـ Route يفضل صحيح وكل العملاء يتسلّموا."""
    env, fleet, disp, bus = setup(seed=2, jam_probability=0.4, jam_duration=30)
    t = run_sim(env, fleet, disp, bus)
    assert all(o.status == DELIVERED for o in env.orders)
    assert sum(a.replan_count for a in fleet) > 0
    for a in fleet:
        assert a.trail[0] == a.trail[-1] == env.depot_id


# ======================================================================
# العطل + إعادة التوزيع + Dispatcher
# ======================================================================
def test_breakdown_orders_are_reassigned_and_all_delivered():
    env, fleet, disp, bus = setup(seed=5)
    broken = fleet[0]
    t = run_sim(env, fleet, disp, bus, max_ticks=600, hook=lambda t: broken.breakdown(bus) if t == 8 else None)
    assert broken.broken and not broken.assigned_orders and broken.handover
    assert all(o.status == DELIVERED for o in env.orders)
    assert not broken.delivered_orders or all(o.delivered_at < 8 for o in broken.delivered_orders)
    assert disp.reassigned_count > 0
    assert bus.by_type[ORDER_REASSIGN] >= 4                      # التوزيع الأول + العطل


def test_dispatcher_marks_impossible_orders_failed():
    env = make_env(num_customers=3, vehicle_capacity=3, demand_min=1, demand_max=2)
    env.orders[0].demand = 9                                      # أكبر من أي عربية
    env, fleet, disp, bus = setup(env, n=1)
    run_sim(env, fleet, disp, bus, max_ticks=80)
    assert env.orders[0].status == "failed" and env.orders[0] in disp.failed_orders
    assert all(o.status == DELIVERED for o in env.orders[1:])


def test_dispatcher_direct_assignment_without_bus():
    env = make_env(seed=1)
    fleet = make_fleet(env)
    disp = Dispatcher(fleet)
    disp.step(env, None)
    assert sum(len(a.assigned_orders) for a in fleet) == len(env.orders)
    assert all(o.status == ASSIGNED for o in env.orders)
    assert all(a.load <= a.capacity for a in fleet)


def test_agent_rejection_goes_back_to_dispatcher():
    env, fleet, disp, bus = setup(seed=1)
    v = fleet[0]
    big = [Order(id=900 + i, location_id=1, demand=20) for i in range(2)]
    bus.send(Message(DISPATCHER_ID, v.id, ORDER_REASSIGN, {"orders": big, "reason": "assign"}))
    v.perceive(env)
    v.act(env, bus)
    assert v.load == 20
    assert any(m.type == ORDER_REASSIGN and m.payload.get("reason") == "capacity" for m in disp.inbox)


def test_determinism_same_seed_same_result():
    def once():
        env, fleet, disp, bus = setup(seed=7)
        t = run_sim(env, fleet, disp, bus)
        return t, [a.trail for a in fleet], round(sum(a.distance_m for a in fleet), 6)
    assert once() == once()
