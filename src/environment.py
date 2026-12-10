"""
environment.py
بيئة المدينة: بلوكات (كل بلوك 4 مباني) + شوارع واسعة + مرور عشوائي.

المحاور: x يمين، y لتحت (زي الرسم). slot: 0=فوق شمال، 1=فوق يمين، 2=تحت شمال، 3=تحت يمين.
التقاطعات (i, j): i من 0 لـ block_cols، و j من 0 لـ block_rows.
"""
from __future__ import annotations
import math
import random

import networkx as nx
import numpy as np

from config import Config, DEFAULT_CONFIG
from src.models import Building, Location, Order, Node


def edge_key(u: Node, v: Node) -> tuple:
    """مفتاح ثابت للشارع بغض النظر عن الاتجاه."""
    return (u, v) if u <= v else (v, u)


class CityEnvironment:
    def __init__(self, config: Config = DEFAULT_CONFIG):
        self.cfg = config
        self.rng = random.Random(config.seed)
        self.t = 0

        self.graph = nx.Graph()
        self.blocks: dict[int, list[int]] = {}
        self.buildings: dict[int, Building] = {}
        self.locations: list[Location] = []
        self.orders: list[Order] = []
        self.depot_id = 0

        self._build_graph()
        self._build_buildings()
        self._place_locations()
        self._create_orders()
        # at the end of __init__ (street geometry never changes)
        edges = list(self.graph.edges(data=True))
        self._obs_keys = [edge_key(u, v) for u, v, _ in edges]
        self._obs_data = [d for _, _, d in edges]                       # live dicts: traffic is read at call time
        self._obs_mx = np.array([(self.node_xy(u)[0] + self.node_xy(v)[0]) / 2 for u, v, _ in edges])
        self._obs_my = np.array([(self.node_xy(u)[1] + self.node_xy(v)[1]) / 2 for u, v, _ in edges])
    # ------------------------------------------------------------------
    # البناء
    # ------------------------------------------------------------------
    def _edge_time(self, length: float, factor: float) -> float:
        """زمن عبور شارع (ثواني). الحارات بتقلل تأثير الزحمة."""
        eff = 1.0 + (factor - 1.0) / self.cfg.lanes
        return length / self.cfg.speed_mps * eff

    def _build_graph(self) -> None:
        c = self.cfg
        p = c.pitch
        for i in range(c.block_cols + 1):
            for j in range(c.block_rows + 1):
                self.graph.add_node((i, j), x=i * p, y=j * p)

        def add_street(u, v):
            self.graph.add_edge(u, v, length=p, base=1.0, traffic=1.0, jam_until=-1)

        for i in range(c.block_cols + 1):
            for j in range(c.block_rows + 1):
                if i < c.block_cols:
                    add_street((i, j), (i + 1, j))
                if j < c.block_rows:
                    add_street((i, j), (i, j + 1))
        self._edges = list(self.graph.edges)

    def _build_buildings(self) -> None:
        c = self.cfg
        assert c.buildings_per_block == 4, "التصميم الحالي: 4 مباني لكل بلوك (2x2)"
        p, off, bs = c.pitch, c.street_width / 2, c.building_size
        block_id = 0
        building_id = 0
        for r in range(c.block_rows):
            for col in range(c.block_cols):
                bx, by = col * p + off, r * p + off          # ركن البلوك
                corners = [(col, r), (col + 1, r), (col, r + 1), (col + 1, r + 1)]
                ids = []
                for slot in range(4):
                    cx = bx + (slot % 2) * bs + bs / 2
                    cy = by + (slot // 2) * bs + bs / 2
                    self.buildings[building_id] = Building(
                        id=building_id, block_id=block_id, slot=slot,
                        x=cx, y=cy, access_node=corners[slot],
                    )
                    ids.append(building_id)
                    building_id += 1
                self.blocks[block_id] = ids
                block_id += 1

    def _place_locations(self) -> None:
        c = self.cfg
        # الـ Depot: مبنى في البلوك اللي في نص المدينة
        mid_block = (c.block_rows // 2) * c.block_cols + c.block_cols // 2
        depot_building = self.blocks[mid_block][0]
        b = self.buildings[depot_building]
        self.locations.append(Location(0, depot_building, b.x, b.y, "Depot"))

        candidates = [bid for bid in self.buildings if bid != depot_building]
        assert c.num_customers <= len(candidates), "عدد العملاء أكبر من عدد المباني"
        chosen = self.rng.sample(candidates, c.num_customers)
        for k, bid in enumerate(chosen, start=1):
            b = self.buildings[bid]
            self.locations.append(Location(k, bid, b.x, b.y, f"C{k}"))

    def _create_orders(self) -> None:
        c = self.cfg
        for loc in self.locations[1:]:
            demand = self.rng.randint(c.demand_min, c.demand_max)
            self.orders.append(Order(id=loc.id, location_id=loc.id, demand=demand))

    # ------------------------------------------------------------------
    # أدوات مساعدة
    # ------------------------------------------------------------------
    def node_xy(self, node: Node) -> tuple[float, float]:
        d = self.graph.nodes[node]
        return d["x"], d["y"]

    def _building_of(self, location_id: int) -> Building:
        return self.buildings[self.locations[location_id].building_id]

    def _driveway(self, location_id: int) -> float:
        """مسافة من مركز المبنى لأقرب تقاطع (متر)."""
        b = self._building_of(location_id)
        nx_, ny_ = self.node_xy(b.access_node)
        return math.hypot(b.x - nx_, b.y - ny_)

    def _weight_fn(self, traffic: dict | None):
        """دالة وزن للشوارع: traffic=None معناها المرور الحقيقي."""
        def w(u, v, d):
            f = d["traffic"] if traffic is None else traffic.get(edge_key(u, v), 1.0)
            return self._edge_time(d["length"], f)
        return w

    # ------------------------------------------------------------------
    # الحسابات (الزمن والمسافة والمسار)
    # ------------------------------------------------------------------
    def travel_time(self, i: int, j: int, traffic: dict | None = None) -> float:
        """زمن الانتقال بين موقعين (ثواني).
        traffic = None -> المرور الحقيقي.
        traffic = dict -> تقدير الـ Agent: {edge_key: factor} والشوارع اللي مش فيه = 1.0
        """
        if i == j:
            return 0.0
        ni = self._building_of(i).access_node
        nj = self._building_of(j).access_node
        drive = (self._driveway(i) + self._driveway(j)) / self.cfg.speed_mps
        if ni == nj:
            return drive
        return drive + nx.shortest_path_length(self.graph, ni, nj, weight=self._weight_fn(traffic))

    def true_travel_time(self, i: int, j: int) -> float:
        """الزمن الحقيقي (الـ Agent مايستخدمهاش مباشرة)."""
        return self.travel_time(i, j, None)

    def distance(self, i: int, j: int) -> float:
        """المسافة بالمتر على الشوارع (مش بتتأثر بالمرور)."""
        if i == j:
            return 0.0
        ni = self._building_of(i).access_node
        nj = self._building_of(j).access_node
        drive = self._driveway(i) + self._driveway(j)
        if ni == nj:
            return drive
        return drive + nx.shortest_path_length(self.graph, ni, nj, weight="length")

    def shortest_path(self, i: int, j: int, traffic: dict | None = None) -> list[Node]:
        """التقاطعات اللي العربية بتعدّي عليها من موقع i لموقع j."""
        ni = self._building_of(i).access_node
        nj = self._building_of(j).access_node
        if ni == nj:
            return [ni]
        return nx.shortest_path(self.graph, ni, nj, weight=self._weight_fn(traffic))

    def cost_matrix(self, location_ids: list[int], traffic: dict | None = None) -> np.ndarray:
        """مصفوفة الزمن بين مجموعة مواقع (هتتستخدم مع ACO)."""
        n = len(location_ids)
        m = np.zeros((n, n))
        for a in range(n):
            for b in range(n):
                if a != b:
                    m[a, b] = self.travel_time(location_ids[a], location_ids[b], traffic)
        return m

    # ------------------------------------------------------------------
    # الديناميكية (المرور العشوائي)
    # ------------------------------------------------------------------
    def step(self, t: int) -> None:
        """بيحدّث المرور: تذبذب عشوائي + زحمة جديدة أحيانًا."""
        c = self.cfg
        self.t = t

        if self.rng.random() < c.jam_probability:
            u, v = self.rng.choice(self._edges)
            self.graph[u][v]["jam_until"] = t + c.jam_duration

        for u, v, d in self.graph.edges(data=True):
            d["base"] = max(1.0, 1.0 + (d["base"] - 1.0) * 0.9 + self.rng.gauss(0, c.traffic_noise_std))
            f = d["base"] * (c.jam_factor if t < d["jam_until"] else 1.0)
            d["traffic"] = min(f, c.traffic_max)

    def traffic_snapshot(self) -> dict:
        """المرور الحقيقي لكل الشوارع (للرسم والتجارب بس، مش للـ Agent)."""
        return {edge_key(u, v): d["traffic"] for u, v, d in self.graph.edges(data=True)}

    def jammed_edges(self) -> list:
        return [edge_key(u, v) for u, v, d in self.graph.edges(data=True) if self.t < d["jam_until"]]

    # ------------------------------------------------------------------
    # الحسّاسات (Partial Observability)
    # ------------------------------------------------------------------
    def observe_xy(self, x: float, y: float, radius: float | None = None) -> dict:
        radius = self.cfg.sensor_radius if radius is None else radius
        near = np.flatnonzero((self._obs_mx - x) ** 2 + (self._obs_my - y) ** 2 <= radius * radius)
        return {self._obs_keys[i]: self._obs_data[i]["traffic"] for i in near}

    def observe(self, location_id: int, radius: float | None = None) -> dict:
        loc = self.locations[location_id]
        return self.observe_xy(loc.x, loc.y, radius)

    # ------------------------------------------------------------------
    def summary(self) -> str:
        c = self.cfg
        return (
            f"City: {c.block_cols}x{c.block_rows} blocks "
            f"({len(self.blocks)} blocks, {len(self.buildings)} buildings), "
            f"{self.graph.number_of_nodes()} intersections, "
            f"{self.graph.number_of_edges()} streets, "
            f"{len(self.locations) - 1} customers, depot building "
            f"{self.locations[0].building_id}"
        )