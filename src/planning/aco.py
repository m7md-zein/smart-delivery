"""
aco.py
Ant Colony Optimization (Ant System + Elitist + 2-opt اختياري) لتخطيط Route واحد.

الفكرة:
  - عندنا start (الـ Depot) ومجموعة targets (العملاء) و cost_fn(a, b) = تكلفة الانتقال.
  - كل "نملة" بتبني Route كامل: بتبدأ من start وتزور كل الأهداف مرة واحدة وترجع لـ start.
  - احتمال انتقال النملة من i لـ j:      p_ij  ∝  tau_ij^alpha * eta_ij^beta ,   eta_ij = 1 / cost_ij
  - بعد كل iteration:
        تبخّر:    tau <- (1 - rho) * tau
        ترسيب:    tau_ij += q / L_k      لكل خطوة (i, j) في Route النملة k (L_k = طول الـ Route)
        Elitist:  أحسن Route لحد دلوقتي بياخد ترسيب إضافي (elitist * q / L_best)
  - 2-opt (اختياري): بنحسّن Route أحسن نملة في كل iteration بتحسين محلي.

الربط مع الـ Agent (Contract):
    planner = ACOPlanner(n_ants, n_iter, alpha, beta, rho, q, seed)
    route   = planner.plan(start, targets, cost_fn)     # [start, ..., start]
بعد كل plan():
    planner.history    : أحسن طول لحد كل iteration (بتنزل أو بتثبت)   -> لرسم الـ Convergence
    planner.last_cost  : تكلفة الـ Route اللي رجع
"""
from typing import Optional

import numpy as np

from src.planning.utils import CostFn, clean_targets, route_cost


class ACOPlanner:
    def __init__(self, n_ants: int = 20, n_iter: int = 50, alpha: float = 1.0,
                 beta: float = 3.0, rho: float = 0.5, q: float = 100.0,
                 seed: Optional[int] = None, *,
                 elitist: float = 2.0, local_search: bool = True):
        if n_ants < 1 or n_iter < 1:
            raise ValueError("n_ants و n_iter لازم يكونوا >= 1")
        if not 0.0 < rho <= 1.0:
            raise ValueError("rho لازم يكون بين 0 (مش شامل) و 1")
        if alpha < 0 or beta < 0 or q <= 0 or elitist < 0:
            raise ValueError("alpha/beta/elitist لازم >= 0 و q لازم > 0")

        self.n_ants = n_ants
        self.n_iter = n_iter
        self.alpha = alpha
        self.beta = beta
        self.rho = rho
        self.q = q
        self.elitist = elitist            # وزن ترسيب أحسن Route (0 = Ant System عادي)
        self.local_search = local_search  # 2-opt على أحسن نملة في كل iteration
        self.seed = seed
        self.rng = np.random.default_rng(seed)

        self.history: list[float] = []        # أحسن طول لحد الـ iteration (Best-so-far)
        self.iter_best: list[float] = []      # أحسن طول جوه كل iteration لوحده
        self.last_cost: float = 0.0

    # ------------------------------------------------------------------
    # الواجهة العامة (Contract)
    # ------------------------------------------------------------------
    def plan(self, start: int, targets: list[int], cost_fn: CostFn) -> list[int]:
        """بترجّع Route مرتّب: [start, ..., start]. لو مفيش أهداف بترجّع [start, start]."""
        targets = clean_targets(start, targets)
        self.history, self.iter_best = [], []

        if not targets:
            self.last_cost = 0.0
            return [start, start]

        nodes = [start, *targets]                 # index 0 = start
        n = len(nodes)

        if n == 2:                                # عميل واحد: مفيش اختيارات
            route = [start, targets[0], start]
            self.last_cost = route_cost(route, cost_fn)
            self.history = [self.last_cost] * self.n_iter
            self.iter_best = list(self.history)
            return route

        cost = self._cost_matrix(nodes, cost_fn)
        best_path = self._run(cost)

        route = [nodes[i] for i in best_path]
        self.last_cost = route_cost(route, cost_fn)
        return route

    # ------------------------------------------------------------------
    # قلب الخوارزمية
    # ------------------------------------------------------------------
    @staticmethod
    def _cost_matrix(nodes: list[int], cost_fn: CostFn) -> np.ndarray:
        n = len(nodes)
        c = np.zeros((n, n))
        for a in range(n):
            for b in range(n):
                if a != b:
                    c[a, b] = cost_fn(nodes[a], nodes[b])
        if not np.all(np.isfinite(c)) or np.any(c < 0):
            raise ValueError("cost_fn لازم ترجّع قيم محدودة وغير سالبة")
        return c

    def _run(self, cost: np.ndarray) -> list[int]:
        n = cost.shape[0]
        symmetric = bool(np.allclose(cost, cost.T))

        # eta = 1/cost  (حماية من القسمة على صفر)
        positive = cost[cost > 0]
        eps = max(float(positive.min()) * 1e-6, 1e-12) if positive.size else 1.0
        eta = 1.0 / np.maximum(cost, eps)
        np.fill_diagonal(eta, 0.0)
        eta_beta = eta ** self.beta

        # قيمة ابتدائية للفيرمون مرتبطة بحجم المسألة (علشان النتيجة متتأثرش بوحدة القياس)
        nn_len = self._length(cost, self._nearest_neighbor_path(cost))
        tau0 = self.q / max(nn_len, eps)
        tau_min = tau0 * 1e-4
        tau = np.full((n, n), tau0)

        best_path: list[int] = []
        best_len = np.inf

        for _ in range(self.n_iter):
            weights = (tau ** self.alpha) * eta_beta

            ants = self._construct_all(weights)
            lengths = [self._length(cost, p) for p in ants]

            k = int(np.argmin(lengths))
            if self.local_search:
                ants[k], lengths[k] = self._two_opt(cost, ants[k], symmetric)
            it_path, it_len = ants[k], lengths[k]

            if it_len < best_len - 1e-12:
                best_path, best_len = list(it_path), it_len

            self.iter_best.append(float(it_len))
            self.history.append(float(best_len))

            tau *= (1.0 - self.rho)                                           # تبخير
            for path, length in zip(ants, lengths):                           # ترسيب النمل
                self._deposit(tau, path, self.q / max(length, eps), symmetric)
            if self.elitist > 0:                                              # Elitist
                self._deposit(tau, best_path, self.elitist * self.q / max(best_len, eps), symmetric)
            np.maximum(tau, tau_min, out=tau)

        return best_path

    def _construct(self, weights: np.ndarray) -> list[int]:
        """نملة واحدة تبني Route: تبدأ من 0 وتزور الكل وترجع لـ 0 (Roulette Wheel)."""
        n = weights.shape[0]
        unvisited = np.ones(n, dtype=bool)
        unvisited[0] = False
        path = [0]
        cur = 0
        for _ in range(n - 1):
            w = np.where(unvisited, weights[cur], 0.0)
            total = w.sum()
            candidates = np.flatnonzero(unvisited)
            if not np.isfinite(total) or total <= 0.0:       # حماية من underflow
                nxt = int(self.rng.choice(candidates))
            else:
                r = self.rng.random() * total
                nxt = int(np.searchsorted(np.cumsum(w), r, side="right"))
                if nxt >= n or not unvisited[nxt]:            # حماية من أخطاء التقريب
                    nxt = int(candidates[-1])
            path.append(nxt)
            unvisited[nxt] = False
            cur = nxt
        path.append(0)
        return path

        def _construct_all(self, weights: np.ndarray) -> list[list[int]]:
        """All ants build their routes at the same time (vectorised over ants)."""
        n, m = weights.shape[0], self.n_ants
        unvisited = np.ones((m, n), dtype=bool)
        unvisited[:, 0] = False
        cur = np.zeros(m, dtype=int)
        paths = np.zeros((m, n + 1), dtype=int)          # first and last column stay 0 (the start)
        rows = np.arange(m)
        for step in range(1, n):
            w = np.where(unvisited, weights[cur], 0.0)   # (m, n)
            cum = np.cumsum(w, axis=1)
            total = cum[:, -1]
            r = self.rng.random(m) * total
            nxt = (cum <= r[:, None]).sum(axis=1)        # first index with cum > r (= searchsorted side="right")
            underflow = ~np.isfinite(total) | (total <= 0.0)
            bad = underflow | (nxt >= n) | ~unvisited[rows, np.minimum(nxt, n - 1)]
            for a in np.flatnonzero(bad):                # same guards as _construct, rarely taken
                cand = np.flatnonzero(unvisited[a])
                nxt[a] = cand[int(self.rng.integers(len(cand)))] if underflow[a] else cand[-1]
            paths[:, step] = nxt
            unvisited[rows, nxt] = False
            cur = nxt
        return paths.tolist()

    @staticmethod
    def _length(cost: np.ndarray, path: list[int]) -> float:
        p = np.asarray(path)
        return float(cost[p[:-1], p[1:]].sum())

    @staticmethod
    def _deposit(tau: np.ndarray, path: list[int], amount: float, symmetric: bool) -> None:
        p = np.asarray(path)
        tau[p[:-1], p[1:]] += amount
        if symmetric:
            tau[p[1:], p[:-1]] += amount

    @staticmethod
    def _nearest_neighbor_path(cost: np.ndarray) -> list[int]:
        """Greedy داخلي لتحجيم الفيرمون بس (مش هو الـ Baseline الرسمي)."""
        n = cost.shape[0]
        left = set(range(1, n))
        path, cur = [0], 0
        while left:
            nxt = min(left, key=lambda j: cost[cur, j])
            left.remove(nxt)
            path.append(nxt)
            cur = nxt
        path.append(0)
        return path

    def _two_opt(self, cost: np.ndarray, path: list[int],
                 symmetric: bool) -> tuple[list[int], float]:
        """2-opt: بيعكس مقطع من الـ Route طالما ده بيقلل الطول (الـ start ثابت في الأول والآخر)."""
        path = list(path)
        length = self._length(cost, path)
        n = len(path)
        improved = True
        while improved:
            improved = False
            for i in range(1, n - 2):
                for j in range(i + 1, n - 1):
                    if symmetric:
                        a, b, c, d = path[i - 1], path[i], path[j], path[j + 1]
                        delta = cost[a, c] + cost[b, d] - cost[a, b] - cost[c, d]
                    else:
                        cand = path[:i] + path[i:j + 1][::-1] + path[j + 1:]
                        delta = self._length(cost, cand) - length
                    if delta < -1e-9:
                        path[i:j + 1] = path[i:j + 1][::-1]
                        length += delta
                        improved = True
        return path, self._length(cost, path)
