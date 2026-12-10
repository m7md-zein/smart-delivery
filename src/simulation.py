"""
simulation.py
Simulation engine (member 4): runs the environment, dispatcher, delivery agents and
message bus tick by tick and records a snapshot of every tick.

Tick order:
    env.step(t) -> scheduled events -> dispatcher -> every agent -> record snapshot
Stops when every order is delivered/failed (and all vehicles are idle) or at cfg.max_ticks.
"""
from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field, replace

from config import Config
from src.agents.delivery_agent import FunctionPlanner, make_fleet
from src.agents.dispatcher import Dispatcher
from src.agents.messaging import MessageBus
from src.environment import CityEnvironment
from src.metrics import compute_metrics
from src.models import DELIVERED, FAILED, Location, Order
from src.planning.baselines import nearest_neighbor, random_route

PLANNERS = ("aco", "nn", "random")


@dataclass
class VehicleSnap:
    x: float
    y: float
    status: str                  # idle | en_route | broken
    load: int
    route: list                  # remaining route: [last_stop, next, ..., depot]
    next_stop: int | None


@dataclass
class Snapshot:
    t: int
    vehicles: dict               # {vehicle_id: VehicleSnap}
    jammed_edges: list
    delivered: int
    pending: int


@dataclass
class SimResult:
    config: Config
    planner: str
    scenario: str
    metrics: dict
    history: list                # list[Snapshot] (empty when record=False)
    events: list                 # list[dict], each has "t" and "kind"
    raw: dict = field(default_factory=dict)   # raw counters used by compute_metrics

    def to_dict(self) -> dict:
        """JSON-serializable view of the whole result."""
        return {
            "planner": self.planner,
            "scenario": self.scenario,
            "config": asdict(self.config),
            "metrics": self.metrics,
            "raw": self.raw,
            "history": [asdict(s) for s in self.history],
            "events": self.events,
        }


def _planner_factory(name: str, cfg: Config):
    """None means 'use the default ACO fleet of make_fleet'."""
    if name == "aco":
        return None
    if name == "nn":
        return lambda k: [FunctionPlanner(nearest_neighbor)]
    if name == "random":
        return lambda k: [FunctionPlanner(random_route, seed=cfg.seed + 101 * k)]
    raise ValueError(f"unknown planner '{name}', expected one of {PLANNERS}")


class Simulation:
    def __init__(self, config: Config | None = None, planner: str = "aco",
                 scenario=None, record: bool = True):
        if planner not in PLANNERS:
            raise ValueError(f"unknown planner '{planner}', expected one of {PLANNERS}")
        cfg = config or Config()
        if scenario is not None and getattr(scenario, "config_overrides", None):
            cfg = replace(cfg, **scenario.config_overrides)
        self.cfg = cfg
        self.planner_name = planner
        self.scenario = scenario
        self.record = record

    # ------------------------------------------------------------------
    def run(self) -> SimResult:
        cfg = self.cfg
        env = CityEnvironment(cfg)
        fleet = make_fleet(env, cfg, planner_factory=_planner_factory(self.planner_name, cfg))
        disp = Dispatcher(fleet)
        bus = MessageBus(keep_history=False)
        bus.register(disp)
        bus.register_all(fleet)

        self._rng = random.Random(cfg.seed + 7919)          # private rng for events (env.rng untouched)
        pending_events = sorted(getattr(self.scenario, "events", []) or [], key=lambda e: e.tick)
        events: list[dict] = []
        history: list[Snapshot] = []
        violations = 0
        last_delivered = 0
        ticks_run = 0
        finished = False

        for t in range(1, cfg.max_ticks + 1):
            env.step(t)
            while pending_events and pending_events[0].tick <= t:
                events.append(self._apply_event(pending_events.pop(0), env, fleet, bus, t))
            disp.step(env, bus)
            for a in fleet:
                a.step(env, bus)
            ticks_run = t

            violations += sum(1 for a in fleet if a.load > a.capacity)
            delivered = sum(o.status == DELIVERED for o in env.orders)
            if delivered > last_delivered:
                events.append({"t": t, "kind": "delivered", "n": delivered - last_delivered})
                last_delivered = delivered
            if self.record:
                history.append(self._snapshot(t, env, fleet, delivered))

            if (not pending_events
                    and all(o.status in (DELIVERED, FAILED) for o in env.orders)
                    and all(a.is_idle_at_depot or a.broken for a in fleet)):
                finished = True
                break

        for a in fleet:
            for tick, reason in a.replan_log:
                events.append({"t": tick, "kind": "replan", "vehicle": a.id, "reason": reason})
        events.sort(key=lambda e: e["t"])

        delivered_ticks = [o.delivered_at for o in env.orders
                           if o.status == DELIVERED and o.delivered_at is not None]
        raw = {
            "ticks": ticks_run,
            "finished": finished,
            "total_orders": len(env.orders),
            "delivered": sum(o.status == DELIVERED for o in env.orders),
            "failed": sum(o.status == FAILED for o in env.orders),
            "makespan_ticks": max(delivered_ticks) if delivered_ticks else 0,
            "capacity_violations": violations,
            "messages_sent": bus.sent,
            "bus": bus.stats(),
            "weights": cfg.utility_weights,
            "agents": [a.stats() for a in fleet],
            "dispatcher": {"assigned": disp.assigned_count, "reassigned": disp.reassigned_count,
                           "failed": len(disp.failed_orders)},
        }
        name = getattr(self.scenario, "name", "custom") if self.scenario is not None else "normal"
        result = SimResult(cfg, self.planner_name, name, {}, history, events, raw)
        result.metrics = compute_metrics(result)
        return result

    # ------------------------------------------------------------------
    @staticmethod
    def _snapshot(t, env, fleet, delivered) -> Snapshot:
        vehicles = {}
        for a in fleet:
            vehicles[a.id] = VehicleSnap(
                x=float(a.x), y=float(a.y), status=a.status, load=a.load,
                route=list(a.route), next_stop=a.route[1] if len(a.route) > 1 else None)
        pending = sum(o.status not in (DELIVERED, FAILED) for o in env.orders)
        return Snapshot(t=t, vehicles=vehicles, jammed_edges=[list(e) for e in env.jammed_edges()],
                        delivered=delivered, pending=pending)

    # ------------------------------------------------------------------
    def _apply_event(self, ev, env, fleet, bus, t) -> dict:
        kind, p = ev.kind, dict(ev.payload or {})
        cfg = self.cfg

        if kind == "breakdown":
            vid = p.get("vehicle", "V1")
            agent = next((a for a in fleet if a.id == vid), None)
            if agent is None:
                raise ValueError(f"breakdown event: no vehicle '{vid}'")
            agent.breakdown(bus)
            return {"t": t, "kind": "breakdown", "vehicle": vid}

        if kind == "new_orders":
            used = {loc.building_id for loc in env.locations}
            free = [b for b in sorted(env.buildings) if b not in used]
            n = min(int(p.get("count", 1)), len(free))
            lo = int(p.get("demand_min", cfg.demand_min))
            hi = int(p.get("demand_max", cfg.demand_max))
            ids = []
            locs = []                                        # NEW
            for bid in self._rng.sample(free, n):
                b = env.buildings[bid]
                k = len(env.locations)                       # location id == order id == list index
                env.locations.append(Location(k, bid, b.x, b.y, f"C{k}"))
                env.orders.append(Order(id=k, location_id=k, demand=self._rng.randint(lo, hi), created_at=t))
                ids.append(k)
                locs.append([k, b.x, b.y])                   # NEW
            return {"t": t, "kind": "new_orders", "count": n, "order_ids": ids, "locations": locs}   # NEW
        
        if kind == "jam":
            edges = list(env.graph.edges)
            n = int(p.get("count", 1))
            duration = int(p.get("duration", cfg.jam_duration))
            hit = []
            for u, v in self._rng.sample(edges, min(n, len(edges))):
                d = env.graph[u][v]
                d["jam_until"] = t + duration
                d["traffic"] = min(d["base"] * cfg.jam_factor, cfg.traffic_max)   # visible this tick
                hit.append([list(u), list(v)])
            return {"t": t, "kind": "jam", "edges": hit, "duration": duration}

        raise ValueError(f"unknown event kind '{kind}'")