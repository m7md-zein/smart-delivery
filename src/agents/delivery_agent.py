"""
delivery_agent.py
عربية التوصيل: Utility-Based Agent بيستخدم ACO كأداة تخطيط.

الدورة (من Agent.step):
  perceive : يقرا الرسايل (TRAFFIC_UPDATE / ORDER_REASSIGN / STATUS) + يحسّ بالمرور في نطاق sensor_radius حواليه،
             ويحدّث known_traffic (الـ Agent عمره ما بيقرا المرور الحقيقي لكل المدينة: Partial Observability).
             المعلومة القديمة بترجع تدريجيًا لـ 1.0 (traffic_decay).
  decide   : لو فيه سبب للـ Replan (أوردر جديد / المرور المعروف غيّر زمن الـ Route أكتر من cfg.replan_threshold /
             حادثة جديدة على الـ Route) -> يطلب Route من كل planner (ACO بإعدادات مختلفة)، يحسب Utility لكل واحد،
             ويختار الأعلى. التخطيط بيتم على تقدير المرور (known_traffic) مش الحقيقي.
  act      : يتحرك tick_seconds على الـ Route (العالم بينفّذ بالمرور الحقيقي على الشوارع اللي الـ Agent اختارها)،
             يسلّم الأوردرات لما يوصل، ويبعت رسايل (مشاركة المرور / STATUS).

ملاحظات تصميم:
  - self.route = الـ Route المتبقي بيبدأ من آخر محطة زارها: [آخر_محطة, الجاية, ..., Depot]. (route[0] = current_location)
    والـ Route اللي اتمشى فعلًا = self.trail (مناسب لـ draw_city).
  - لو الـ Replan حصل في نص الطريق: العربية بتكمّل الرحلة الحالية للمحطة الجاية (مفيش U-turn) وبعدين تخطط الباقي.
    ACOPlanner بيرجّع دايرة مقفولة، فالتخطيط من نقطة غير الـ Depot بيستخدم عقدة وهمية (dummy)
    علشان نجيب مسار مفتوح "من المحطة الحالية لحد الـ Depot".
  - الأوردرات بتتحمّل من الـ Depot (السعة: load <= capacity)، وأوردرات عربية اتعطلت بتتنقل لعربية تانية فيها مساحة.
  - التسليم لحظي (مفيش service time).
"""
import time
from dataclasses import dataclass
from typing import Optional

from config import Config, DEFAULT_CONFIG
from src.agents.base import Agent
from src.agents.messaging import BROADCAST, DISPATCHER_ID
from src.agents.utility import congestion_factor, count_late, route_metrics, utility
from src.environment import edge_key
from src.models import (ASSIGNED, DELIVERED, ORDER_REASSIGN, PENDING, STATUS, TRAFFIC_UPDATE,
                        Message, Order)
from src.planning.aco import ACOPlanner
from src.planning.baselines import nearest_neighbor, random_route

DUMMY = -1                       # عقدة وهمية لتحويل الدايرة المقفولة لمسار مفتوح


# ----------------------------------------------------------------------
# Planners
# ----------------------------------------------------------------------
class FunctionPlanner:
    """يلف Baseline (nearest_neighbor / random_route) في شكل planner عنده plan(start, targets, cost_fn)."""

    def __init__(self, fn, **kwargs):
        self.fn, self.kwargs, self._calls = fn, kwargs, 0

    def plan(self, start, targets, cost_fn):
        kw = dict(self.kwargs)
        if kw.get("seed") is not None:
            kw["seed"] += self._calls               # seed مختلف لكل نداء (بس بيتكرر بنفس الترتيب)
        self._calls += 1
        return self.fn(start, targets, cost_fn, **kw)


@dataclass
class Leg:
    """رحلة بين محطتين: الشوارع اللي هتتمشي (اتحددت بتقدير المرور وقت التخطيط) + طول الممر الداخلي."""
    a: int
    b: int
    edges: list            # [(edge_key, length_m)]
    drive_m: float         # ممر المبنى عند البداية + النهاية

    @property
    def distance(self) -> float:
        return self.drive_m + sum(length for _, length in self.edges)


# ----------------------------------------------------------------------
# DeliveryAgent
# ----------------------------------------------------------------------
class DeliveryAgent(Agent):
    def __init__(self, agent_id: str, capacity: int, depot_id: int, weights: dict, planner,
                 cfg: Config = DEFAULT_CONFIG, *, alt_planners=(), traffic_decay: float = 0.95,
                 share_delta: float = 0.5, incident_factor: float = 2.0, min_replan_interval: int = 2):
        super().__init__(agent_id)
        self.capacity = capacity
        self.depot_id = depot_id
        self.weights = weights
        self.planners = [planner, *alt_planners]       # الأول هو الأساسي، والباقي بدايل بنقارن بيهم بالـ Utility
        self.cfg = cfg
        self.traffic_decay = traffic_decay
        self.share_delta = share_delta                 # أقل تغيّر في المرور يستاهل نبلّغ بيه الباقي
        self.incident_factor = incident_factor         # عامل مرور >= ده على الـ Route = حادثة -> Replan
        self.min_replan_interval = min_replan_interval

        # ---- الحالة ----
        self.current_location = depot_id               # آخر محطة زارها
        self.route: list[int] = [depot_id]             # المتبقي: [آخر_محطة, الجاية, ..., Depot]
        self.legs: list[Leg] = []                      # legs[i] = الرحلة route[i] -> route[i+1]
        self.progress = 0.0                            # نسبة اللي اتمشى من الرحلة الحالية (0..1)
        self.assigned_orders: list[Order] = []         # أوردرات محمّلة ولسه ماتسلّمتش
        self.delivered_orders: list[Order] = []
        self.trail: list[int] = [depot_id]             # المحطات اللي زارها فعلًا بالترتيب
        self.known_traffic: dict = {}                  # تقدير المرور {edge_key: factor}
        self.broken = False
        self.handover: list[Order] = []                # أوردرات اتسلّمت للـ Dispatcher بعد العطل
        self.peer_status: dict = {}
        self.x = self.y = None

        # ---- إحصائيات (للـ Metrics عند عضو 4) ----
        self.distance_m = self.time_s = self.fuel_l = 0.0
        self.late_count = 0
        self.trips = 0
        self.plan_count = 0
        self.replan_count = 0                          # Replan في نص الرحلة
        self.plan_time_s = 0.0                         # زمن حساب الخطط (وقت CPU)
        self.replan_log: list[tuple] = []              # (tick, reason)
        self.last_utility: Optional[float] = None
        self.last_metrics: Optional[dict] = None

        # ---- داخلي ----
        self._env = None
        self._dirty = False
        self._replan_reason = ""
        self._plan_traffic: dict = {}
        self._ticks_since_plan = 10 ** 6
        self._shared: dict = {}
        self._to_share: dict = {}
        self._outbox: list[Message] = []
        self._dist_cache: dict = {}

    # ==================================================================
    # خصائص عامة
    # ==================================================================
    @property
    def planner(self):
        return self.planners[0]

    @property
    def load(self) -> int:
        return sum(o.demand for o in self.assigned_orders)

    @property
    def free_capacity(self) -> int:
        return self.capacity - self.load

    @property
    def is_idle_at_depot(self) -> bool:
        return (not self.broken and not self.assigned_orders and self.current_location == self.depot_id
                and len(self.route) <= 1)

    @property
    def status(self) -> str:
        if self.broken:
            return "broken"
        return "idle" if len(self.route) <= 1 else "en_route"

    @property
    def position(self) -> tuple:
        return self.x, self.y

    def anchor_locations(self) -> list[int]:
        """محطات العربية الحالية (للـ Dispatcher): أماكن أوردراتها + مكانها لو مش في الـ Depot."""
        locs = [o.location_id for o in self.assigned_orders]
        if self.current_location != self.depot_id:
            locs.append(self.current_location)
        return locs or [self.depot_id]

    def stats(self) -> dict:
        return {"id": self.id, "delivered": len(self.delivered_orders), "late": self.late_count,
                "distance_m": self.distance_m, "time_s": self.time_s, "fuel_l": self.fuel_l,
                "trips": self.trips, "plans": self.plan_count, "replans": self.replan_count,
                "plan_time_s": self.plan_time_s, "broken": self.broken}

    # ==================================================================
    # الأوردرات
    # ==================================================================
    def accept_orders(self, orders) -> list[Order]:
        """يستلم أوردرات. اللي مايكفّيش لها السعة بيتسيب ويرجع (rejected). السعة مش بتتخطّى أبدًا."""
        rejected = []
        for o in orders:
            if o in self.assigned_orders or o.status == DELIVERED:
                continue
            if self.broken or o.demand > self.free_capacity:
                rejected.append(o)
                continue
            o.status = ASSIGNED
            self.assigned_orders.append(o)
            self._dirty = True
            self._replan_reason = self._replan_reason or "new_orders"
        return rejected

    def breakdown(self, bus=None) -> None:
        """العربية اتعطلت: بتقف مكانها وبتسلّم أوردراتها للـ Dispatcher علشان يوزّعها على غيرها."""
        if self.broken:
            return
        self.broken = True
        orders = list(self.assigned_orders)
        for o in orders:
            o.status = PENDING
        self.handover = orders
        self.assigned_orders = []
        self.route, self.legs, self.progress = [self.current_location], [], 0.0
        if bus is not None:
            bus.send(Message(self.id, DISPATCHER_ID, ORDER_REASSIGN, {"orders": orders, "reason": "breakdown"}))
            bus.broadcast(self.id, STATUS, {"event": "breakdown", "t": self._env.t if self._env else 0})

    # ==================================================================
    # perceive
    # ==================================================================
    def perceive(self, env) -> None:
        self._env = env
        self._ensure_pos(env)
        inbox, self.inbox = self.inbox, []
        if self.broken:
            return
        self._ticks_since_plan += 1

        # المعلومة القديمة بترجع لـ 1.0 تدريجيًا
        for e in list(self.known_traffic):
            v = 1.0 + (self.known_traffic[e] - 1.0) * self.traffic_decay
            if abs(v - 1.0) < 0.02:
                del self.known_traffic[e]
            else:
                self.known_traffic[e] = v

        for m in inbox:
            if m.type == TRAFFIC_UPDATE:
                for e, f in m.payload.get("traffic", {}).items():
                    self.known_traffic[e] = float(f)
                    self._shared[e] = float(f)           # مانرجّعش نبلّغ بنفس الخبر (Echo)
            elif m.type == ORDER_REASSIGN:
                rejected = self.accept_orders(m.payload.get("orders", []))
                if rejected:
                    for o in rejected:
                        o.status = PENDING
                    self._outbox.append(Message(self.id, DISPATCHER_ID, ORDER_REASSIGN,
                                                {"orders": rejected, "reason": "capacity"}))
            elif m.type == STATUS:
                self.peer_status[m.sender] = m.payload

        # الحسّاس: المرور القريب بس (نطاق sensor_radius)
        seen = env.observe_xy(self.x, self.y)
        self._to_share = {}
        for e, f in seen.items():
            self.known_traffic[e] = f
            if abs(f - self._shared.get(e, 1.0)) >= self.share_delta:
                self._to_share[e] = f
                self._shared[e] = f

    # ==================================================================
    # decide
    # ==================================================================
    def decide(self) -> None:
        if self.broken or self._env is None:
            return
        if self._needs_replan():
            self._replan(self._env)

    def _needs_replan(self) -> bool:
        if self._dirty:
            return True
        if len(self.route) <= 1 or self._ticks_since_plan < self.min_replan_interval:
            return False
        change, incident = self._route_change()
        if incident:
            self._replan_reason = "incident"
            return True
        if change > self.cfg.replan_threshold:
            self._replan_reason = "traffic_change"
            return True
        return False

    def _edge_time(self, length: float, factor: float) -> float:
        return length / self.cfg.speed_mps * (1.0 + (factor - 1.0) / self.cfg.lanes)

    def _route_change(self) -> tuple:
        """(نسبة تغيّر زمن الـ Route المتبقي بين تقدير وقت الخطة وتقديرنا دلوقتي، فيه حادثة جديدة على الـ Route؟)"""
        ref = now = 0.0
        incident = False
        for leg in self.legs:
            ref += leg.drive_m / self.cfg.speed_mps
            now += leg.drive_m / self.cfg.speed_mps
            for e, length in leg.edges:
                f0 = self._plan_traffic.get(e, 1.0)
                f1 = self.known_traffic.get(e, 1.0)
                ref += self._edge_time(length, f0)
                now += self._edge_time(length, f1)
                if f1 >= self.incident_factor > f0:
                    incident = True
        return (abs(now - ref) / ref if ref > 0 else 0.0), incident

    # ------------------------------------------------------------------
    def _dist(self, a: int, b: int) -> float:
        key = (a, b) if a <= b else (b, a)
        if key not in self._dist_cache:
            self._dist_cache[key] = self._env.distance(a, b)
        return self._dist_cache[key]

    def _driveway(self, env, loc: int) -> float:
        b = env.buildings[env.locations[loc].building_id]
        nx_, ny_ = env.node_xy(b.access_node)
        return ((b.x - nx_) ** 2 + (b.y - ny_) ** 2) ** 0.5

    def _make_leg(self, env, a: int, b: int) -> Leg:
        """الشوارع بتتحدد بتقدير المرور (known_traffic): الـ Agent مايعرفش الحقيقي."""
        nodes = env.shortest_path(a, b, traffic=self.known_traffic)
        edges = [(edge_key(u, v), env.graph[u][v]["length"]) for u, v in zip(nodes[:-1], nodes[1:])]
        return Leg(a, b, edges, self._driveway(env, a) + self._driveway(env, b))

    def _leg_true_time(self, env, leg: Leg) -> float:
        """زمن الرحلة الفعلي بالمرور الحقيقي (ده فيزياء العالم، مش معرفة الـ Agent)."""
        t = leg.drive_m / self.cfg.speed_mps
        for (u, v), length in leg.edges:
            t += self._edge_time(length, env.graph[u][v]["traffic"])
        return t

    def _plan_path(self, planner, start: int, targets: list, cost_fn, big: float) -> list:
        """مسار من start لحد الـ Depot بيعدّي على كل targets. بيرجّع [start, ..., depot]."""
        depot = self.depot_id
        if start == depot:
            raw = planner.plan(depot, targets, cost_fn)
        else:
            # دايرة مقفولة: D -> start -> ... -> depot -> D  (الحواف الوهمية بتجبر الشكل ده)
            def f(a, b):
                if a == DUMMY:
                    return 0.0 if b == start else big
                if b == DUMMY:
                    return 0.0 if a == depot else big
                return cost_fn(a, b)
            raw = planner.plan(DUMMY, [start, *targets, depot], f)
        # تنظيف: كل هدف مرة واحدة بترتيب الـ planner، والـ Depot آخر حاجة (حماية لو planner رجّع ترتيب غريب)
        tset, order = set(targets), []
        for x in raw:
            if x in tset and x not in order:
                order.append(x)
        order += [x for x in targets if x not in order]
        return [start, *order, depot]

    def _replan(self, env) -> None:
        t0 = time.perf_counter()
        depot = self.depot_id
        cur = self.route[0]
        committed = self.route[1] if (self.progress > 0 and len(self.route) > 1) else None
        start = committed if committed is not None else cur
        head = [cur, committed] if committed is not None else [cur]

        stops = []
        for o in self.assigned_orders:
            if o.location_id not in stops:
                stops.append(o.location_id)
        targets = [s for s in stops if s != start and s != depot]

        if targets:
            ids = list(dict.fromkeys([start, *targets, depot]))
            M = env.cost_matrix(ids, traffic=self.known_traffic)
            idx = {loc: i for i, loc in enumerate(ids)}
            cost_fn = lambda a, b: float(M[idx[a], idx[b]])
            big = (float(M.max()) + 1.0) * (len(ids) + 2) * 10
            deadlines = {o.location_id: o.deadline for o in self.assigned_orders}
            best = None
            for planner in self.planners:
                path = self._plan_path(planner, start, targets, cost_fn, big)
                m = route_metrics(path, cost_fn, self._dist, self.cfg.fuel_l_per_km,
                                  speed_mps=self.cfg.speed_mps)
                late = count_late(path, deadlines, cost_fn, env.t, self.cfg.tick_seconds)
                u = utility(m, self.weights, delivered=len(self.assigned_orders), late=late)
                if best is None or u > best[1] + 1e-9:
                    best = (path, u, m)
            path, self.last_utility, self.last_metrics = best
        else:
            path = [start] if start == depot else [start, depot]

        new_route = head + path[1:]
        legs = []
        for i, (a, b) in enumerate(zip(new_route[:-1], new_route[1:])):
            if i == 0 and committed is not None and self.legs and self.legs[0].b == b:
                legs.append(self.legs[0])               # الرحلة الجارية بتكمّل على نفس شوارعها
            else:
                legs.append(self._make_leg(env, a, b))
        self.route, self.legs = new_route, legs

        mid_trip = committed is not None or cur != depot
        self.plan_count += 1
        if mid_trip:
            self.replan_count += 1
            self.replan_log.append((env.t, self._replan_reason or "new_orders"))
        self._plan_traffic = dict(self.known_traffic)
        self._dirty = False
        self._replan_reason = ""
        self._ticks_since_plan = 0
        self.plan_time_s += time.perf_counter() - t0

    # ==================================================================
    # act
    # ==================================================================
    def act(self, env, bus: Optional[object] = None) -> None:
        self._ensure_pos(env)
        if not self.broken:
            self._deliver_here(env)
            self._move(env)
            self._update_xy(env)
        self._flush(bus, env)

    def _ensure_pos(self, env) -> None:
        if self.x is None:
            loc = env.locations[self.current_location]
            self.x, self.y = loc.x, loc.y

    def _update_xy(self, env) -> None:
        a = env.locations[self.route[0]]
        if len(self.route) > 1 and self.progress > 0:
            b = env.locations[self.route[1]]
            self.x = a.x + (b.x - a.x) * self.progress
            self.y = a.y + (b.y - a.y) * self.progress
        else:
            self.x, self.y = a.x, a.y

    def _move(self, env) -> None:
        budget = self.cfg.tick_seconds
        for _ in range(100):                             # حماية من لوب لا نهائي
            if budget <= 1e-9 or len(self.route) <= 1:
                break
            leg = self.legs[0]
            T = max(self._leg_true_time(env, leg), 1e-9)
            need = (1.0 - self.progress) * T
            arrive = budget + 1e-9 >= need
            frac, used = ((1.0 - self.progress), need) if arrive else (budget / T, budget)
            dist = leg.distance
            self.distance_m += frac * dist
            self.time_s += used
            self.fuel_l += (frac * dist / 1000.0 * self.cfg.fuel_l_per_km
                            * congestion_factor(T, dist, self.cfg.speed_mps))
            budget -= used
            if arrive:
                self.progress = 0.0
                self._arrive(env, leg.b)
            else:
                self.progress += frac

    def _arrive(self, env, loc: int) -> None:
        self.route.pop(0)
        self.legs.pop(0)
        self.current_location = loc
        self.trail.append(loc)
        if loc != self.depot_id:
            self._deliver_at(env, loc)
        elif len(self.route) == 1:
            self.trips += 1
            self._outbox.append(Message(self.id, DISPATCHER_ID, STATUS, {"event": "trip_done", "t": env.t}))

    def _deliver_here(self, env) -> None:
        if self.progress == 0 and self.current_location != self.depot_id:
            self._deliver_at(env, self.current_location)

    def _deliver_at(self, env, loc: int) -> None:
        for o in [o for o in self.assigned_orders if o.location_id == loc]:
            o.status = DELIVERED
            o.delivered_at = env.t
            if o.deadline is not None and env.t > o.deadline:
                self.late_count += 1
            self.assigned_orders.remove(o)
            self.delivered_orders.append(o)
            self._outbox.append(Message(self.id, DISPATCHER_ID, STATUS,
                                        {"event": "delivered", "order_id": o.id, "t": env.t}))

    def _flush(self, bus, env) -> None:
        """يبعت الرسايل المتأجلة + يشارك المرور الجديد مع الباقي."""
        if bus is None:
            self._outbox.clear()
            return
        if self._to_share and not self.broken:
            bus.broadcast(self.id, TRAFFIC_UPDATE, {"traffic": dict(self._to_share), "t": env.t})
        for m in self._outbox:
            bus.send(m)
        self._outbox.clear()


# ----------------------------------------------------------------------
# مصنع الأسطول
# ----------------------------------------------------------------------
def make_fleet(env, cfg: Optional[Config] = None, n: Optional[int] = None,
               planner_factory=None) -> list[DeliveryAgent]:
    """
    يعمل أسطول عربيات V1..Vn بإعدادات الـ cfg.
    كل عربية: ACO أساسي + ACO بإعدادات تانية (beta أقل وتبخر أبطأ)، والـ Utility بيختار الأحسن بينهم.
    planner_factory(k) -> [planner, *alt_planners]  لو عايز Baselines (مثلًا FunctionPlanner(nearest_neighbor)).
    """
    cfg = cfg or env.cfg
    n = cfg.num_vehicles if n is None else n
    fleet = []
    for k in range(n):
        if planner_factory is not None:
            planners = list(planner_factory(k))
        else:
            planners = [
                ACOPlanner(cfg.aco_ants, cfg.aco_iterations, cfg.aco_alpha, cfg.aco_beta,
                           cfg.aco_rho, cfg.aco_q, seed=cfg.seed + 101 * k),
                ACOPlanner(cfg.aco_ants, cfg.aco_iterations, cfg.aco_alpha, max(1.0, cfg.aco_beta - 1.0),
                           0.3, cfg.aco_q, seed=cfg.seed + 101 * k + 1),
            ]
        fleet.append(DeliveryAgent(f"V{k + 1}", cfg.vehicle_capacity, env.depot_id, cfg.utility_weights,
                                   planners[0], cfg, alt_planners=planners[1:]))
    return fleet
