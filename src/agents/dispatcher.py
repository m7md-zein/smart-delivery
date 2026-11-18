"""
dispatcher.py
توزيع الأوردرات على العربيات مع احترام السعة (capacity).

  assign_orders(orders, agents, env=None, strategy="sweep") -> {agent_id: [Order]}
      دالة نقية (مبتغيّرش حاجة): بترجّع التوزيع بس. مجموع demand لكل عربية <= free_capacity بتاعها.
        strategy="sweep"   : (لازم env) بتقسم المدينة لقطاعات زاوية حوالين الـ Depot وتملّى كل عربية بحمولة متوازنة.
        strategy="nearest" : (لازم env) كل أوردر لأقرب عربية (لمحطاتها الحالية) فيها مكان، وده اللي بيتستخدم في إعادة التوزيع.
        بدون env: First-Fit بالحمولة (أكبر أوردر الأول، للعربية الأكتر مساحة فاضية).
      الأوردرات اللي مش لاقية مكان مابتظهرش في أي قايمة وتفضل PENDING (هتتوزّع لما عربية ترجع الـ Depot).

  Dispatcher(Agent): الـ Agent المركزي. كل tick بيعمل:
      perceive : يقرا الرسايل (ORDER_REASSIGN من عربية اتعطلت أو رفضت أوردر لأن السعة مش مكفّية).
      decide   : يحدد مين ياخد إيه
                 (1) أوردرات عاجلة (من عربية اتعطلت) -> أي عربية شغالة فيها مكان (nearest)
                 (2) الأوردرات PENDING الباقية -> العربيات الواقفة في الـ Depot (sweep)  (ده بيدّي Multi-trip)
      act      : يبعت ORDER_REASSIGN للعربيات (payload: orders, reason). ولو مفيش bus بيسلّم مباشرة.
"""
import math
from typing import Optional

from src.agents.base import Agent
from src.agents.messaging import DISPATCHER_ID
from src.models import ASSIGNED, DELIVERED, FAILED, ORDER_REASSIGN, PENDING, STATUS, Message, Order


# ----------------------------------------------------------------------
# دوال مساعدة
# ----------------------------------------------------------------------
def _free(agent) -> float:
    f = getattr(agent, "free_capacity", None)
    return f if f is not None else agent.capacity - getattr(agent, "load", 0)


def _by_demand(orders):
    return sorted(orders, key=lambda o: (-o.demand, o.id))


def _best_fit(order, active, free):
    """أكتر عربية فيها مساحة فاضية وتكفّي الأوردر (أول واحدة عند التعادل)."""
    fits = [a for a in active if free[a.id] >= order.demand]
    return max(fits, key=lambda a: free[a.id]) if fits else None


def _first_fit(orders, active, free, result) -> list:
    unplaced = []
    for o in _by_demand(orders):
        a = _best_fit(o, active, free)
        if a is None:
            unplaced.append(o)
        else:
            result[a.id].append(o)
            free[a.id] -= o.demand
    return unplaced


def _sweep(orders, active, free, env, result) -> list:
    """Sweep: ترتيب الأوردرات بالزاوية حوالين الـ Depot، وتقطيعها لقطاعات متوازنة الحمولة."""
    depot = env.locations[env.depot_id]

    def ang(o):
        loc = env.locations[o.location_id]
        return math.atan2(loc.y - depot.y, loc.x - depot.x) % (2 * math.pi)

    items = sorted(orders, key=lambda o: (ang(o), o.id))
    n = len(items)
    if n > 1:                                       # نبدأ بعد أكبر فجوة زاوية علشان مانقطعش كتلة عملاء
        angs = [ang(o) for o in items]
        gaps = [(angs[(i + 1) % n] - angs[i]) % (2 * math.pi) for i in range(n)]
        k = max(range(n), key=lambda i: gaps[i])
        items = items[k + 1:] + items[:k + 1]

    agents = [a for a in active if free[a.id] > 0]
    total, cap_sum = sum(o.demand for o in items), sum(free[a.id] for a in agents)
    unplaced = []
    if not agents:
        return list(items)
    target = {a.id: min(free[a.id], math.ceil(total * free[a.id] / cap_sum)) for a in agents}
    load = {a.id: 0 for a in agents}
    i = 0
    for o in items:
        while i < len(agents) and load[agents[i].id] + o.demand > target[agents[i].id]:
            i += 1
        if i == len(agents):
            unplaced.append(o)
            continue
        a = agents[i]
        result[a.id].append(o)
        load[a.id] += o.demand
    for a in agents:
        free[a.id] -= load[a.id]
    return _first_fit(unplaced, active, free, result)        # اللي ماتحطش (تقطيع الحمولة)


def _nearest(orders, active, free, env, result) -> list:
    """كل أوردر لأقرب عربية (بالمسافة لأقرب محطة عندها) فيها مكان."""
    anchors = {}
    for a in active:
        fn = getattr(a, "anchor_locations", None)
        anchors[a.id] = list(fn()) if fn else [env.depot_id]
    unplaced = []
    for o in _by_demand(orders):
        fits = [a for a in active if free[a.id] >= o.demand]
        if not fits:
            unplaced.append(o)
            continue
        a = min(fits, key=lambda a: (min(env.distance(o.location_id, loc) for loc in anchors[a.id]),
                                     -free[a.id]))
        result[a.id].append(o)
        free[a.id] -= o.demand
        anchors[a.id].append(o.location_id)
    return unplaced


# ----------------------------------------------------------------------
# التوزيع
# ----------------------------------------------------------------------
def assign_orders(orders, agents, env=None, strategy: str = "sweep") -> dict:
    result = {a.id: [] for a in agents}
    active = [a for a in agents if not getattr(a, "broken", False)]
    orders = [o for o in orders]
    if not orders or not active:
        return result
    free = {a.id: _free(a) for a in active}

    if env is not None and strategy == "nearest":
        _nearest(orders, active, free, env, result)
    elif env is not None and strategy == "sweep":
        _sweep(orders, active, free, env, result)
    else:
        _first_fit(orders, active, free, result)
    return result


# ----------------------------------------------------------------------
# الـ Dispatcher Agent
# ----------------------------------------------------------------------
class Dispatcher(Agent):
    def __init__(self, agents, agent_id: str = DISPATCHER_ID, strategy: str = "sweep"):
        super().__init__(agent_id)
        self.agents = list(agents)
        self.strategy = strategy
        self._env = None
        self._urgent: list[Order] = []                  # أوردرات عاجلة (عربية اتعطلت / رفضت)
        self._plan: list[tuple[str, list[Order], str]] = []   # (agent_id, orders, reason)
        self.assigned_count = 0
        self.reassigned_count = 0
        self.failed_orders: list[Order] = []
        self.reports: dict[str, int] = {}               # STATUS events اللي وصلت (event -> عدد)

    def _agent(self, agent_id):
        return next(a for a in self.agents if a.id == agent_id)

    # ------------------------------------------------------------ perceive
    def perceive(self, env) -> None:
        self._env = env
        inbox, self.inbox = self.inbox, []
        for m in inbox:
            if m.type == ORDER_REASSIGN:
                for o in m.payload.get("orders", []):
                    if o.status != DELIVERED:
                        o.status = PENDING
                        if all(o is not u for u in self._urgent):
                            self._urgent.append(o)
            elif m.type == STATUS:
                ev = m.payload.get("event", "?")
                self.reports[ev] = self.reports.get(ev, 0) + 1

    # ------------------------------------------------------------- decide
    def decide(self) -> None:
        env = self._env
        self._plan = []
        if env is None:
            return
        max_cap = max((a.capacity for a in self.agents), default=0)

        # أوردر حمولته أكبر من أي عربية عمره ما هيتوصّل
        for o in [o for o in env.orders if o.status == PENDING and o.demand > max_cap]:
            o.status = FAILED
            self.failed_orders.append(o)

        taken: set[int] = set()

        # (1) العاجل: أي عربية شغالة فيها مكان، الأقرب الأول
        urgent = [o for o in self._urgent if o.status == PENDING and o.created_at <= env.t]
        self._urgent = []
        if urgent:
            res = assign_orders(urgent, self.agents, env, strategy="nearest")
            for aid, orders in res.items():
                if orders:
                    self._plan.append((aid, orders, "reassign"))
                    taken.update(o.id for o in orders)

        # (2) الباقي PENDING: العربيات الواقفة في الـ Depot (بتفضى بعد ما ترجع = Multi-trip)
        pending = [o for o in env.orders
                   if o.status == PENDING and o.created_at <= env.t and o.id not in taken]
        idle = [a for a in self.agents if getattr(a, "is_idle_at_depot", False)]
        if pending and idle:
            res = assign_orders(pending, idle, env, strategy=self.strategy)
            for aid, orders in res.items():
                if orders:
                    self._plan.append((aid, orders, "assign"))

    # ---------------------------------------------------------------- act
    def act(self, env, bus: Optional[object] = None) -> None:
        for aid, orders, reason in self._plan:
            for o in orders:
                o.status = ASSIGNED                      # علشان مانوزّعوش تاني قبل ما العربية تستلم
            self.assigned_count += len(orders)
            if reason == "reassign":
                self.reassigned_count += len(orders)
            msg = Message(self.id, aid, ORDER_REASSIGN, {"orders": orders, "reason": reason})
            if bus is None or bus.send(msg) == 0:        # مفيش bus: تسليم مباشر
                rejected = self._agent(aid).accept_orders(orders)
                for o in rejected:
                    o.status = PENDING
        self._plan = []

    # ------------------------------------------------------------- مساعدة
    def unfinished(self, env) -> list[Order]:
        """الأوردرات اللي لسه ماتسلّمتش ولا فشلت."""
        return [o for o in env.orders if o.status in (PENDING, ASSIGNED)]
