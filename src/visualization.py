"""
visualization.py
رسم المدينة والـ Routes باستخدام matplotlib.
"""
import os
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib import cm
from matplotlib.colors import Normalize
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.collections import LineCollection

from src.environment import CityEnvironment
from src.models import Location

ROUTE_COLORS = ["#378ADD", "#1D9E75", "#D85A30", "#7F77DD", "#BA7517"]


def draw_city(env, ax=None, routes=None, show_traffic=True, title=None):
    """
    env    : CityEnvironment
    routes : dict اختياري {اسم_العربية: [location_id, ...]} (القايمة تبدأ وتنتهي بالـ Depot = 0)
    """
    c = env.cfg
    own_fig = ax is None
    if own_fig:
        _, ax = plt.subplots(figsize=(11, 7.5))

    half = c.street_width / 2
    x0, y0 = -half, -half
    w = c.block_cols * c.pitch + c.street_width
    h = c.block_rows * c.pitch + c.street_width

    # الشوارع = الخلفية الرمادية
    ax.add_patch(Rectangle((x0, y0), w, h, facecolor="#D3D1C7", edgecolor="none", zorder=0))

    # خطوط منتصف الشوارع (ملونة حسب المرور)
    if show_traffic:
        norm = Normalize(vmin=1.0, vmax=c.traffic_max)
        for u, v, d in env.graph.edges(data=True):
            ux, uy = env.node_xy(u)
            vx, vy = env.node_xy(v)
            color = cm.YlOrRd(norm(d["traffic"])) if d["traffic"] > 1.15 else "#B4B2A9"
            ax.plot([ux, vx], [uy, vy], color=color, lw=3 if d["traffic"] > 1.15 else 1,
                    zorder=1, solid_capstyle="round")

    # البلوكات والمباني الأربعة
    customer_buildings = {loc.building_id: loc for loc in env.locations[1:]}
    depot_building = env.locations[0].building_id
    bs = c.building_size
    for block_id, bids in env.blocks.items():
        for bid in bids:
            b = env.buildings[bid]
            if bid == depot_building:
                face = "#7F77DD"
            elif bid in customer_buildings:
                face = "#5DCAA5"
            else:
                face = "#F1EFE8"
            ax.add_patch(Rectangle((b.x - bs / 2, b.y - bs / 2), bs, bs,
                                   facecolor=face, edgecolor="#888780", lw=0.8, zorder=2))
            if bid == depot_building:
                ax.text(b.x, b.y, "D", ha="center", va="center", fontsize=10,
                        fontweight="bold", color="white", zorder=5)
            elif bid in customer_buildings:
                ax.text(b.x, b.y, str(customer_buildings[bid].id), ha="center",
                        va="center", fontsize=8, zorder=5)

    # الـ Routes
    if routes:
        for k, (name, route) in enumerate(routes.items()):
            color = ROUTE_COLORS[k % len(ROUTE_COLORS)]
            xs, ys = [], []
            for a, b_ in zip(route[:-1], route[1:]):
                la, lb = env.locations[a], env.locations[b_]
                ba, bb = env.buildings[la.building_id], env.buildings[lb.building_id]
                pts = [(la.x, la.y)]
                pts += [env.node_xy(n) for n in env.shortest_path(a, b_)]
                pts += [(lb.x, lb.y)]
                xs += [p[0] for p in pts]
                ys += [p[1] for p in pts]
            ax.plot(xs, ys, color=color, lw=2.5, zorder=4, label=name, alpha=0.9)
        ax.legend(loc="upper right")

    ax.set_xlim(x0 - 10, x0 + w + 10)
    ax.set_ylim(y0 + h + 10, y0 - 10)          # y لتحت زي الخريطة
    ax.set_aspect("equal")
    ax.set_title(title or f"Smart Delivery City  (t = {env.t})")
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")

    if own_fig:
        plt.tight_layout()
    return ax


# Backends مالهاش نافذة: لو المشروع اشتغل بيها (سيرفر / Linux من غير شاشة / CI) بنحفظ الرسم صورة
_NON_INTERACTIVE = {"agg", "pdf", "svg", "ps", "cairo", "pgf", "template"}
_DEFAULT_IMAGE = Path(__file__).resolve().parent.parent / "docs" / "images" / "city.png"


def show(save_path=None, force_save: bool = False):
    """يعرض الرسم في نافذة. لو مفيش شاشة (أو force_save=True أو SMART_DELIVERY_NO_SHOW=1)
    بيحفظه كصورة PNG بدل ما يفشل بصمت، ويرجّع مسار الصورة (وإلا None)."""
    backend = matplotlib.get_backend().lower()
    headless = backend in _NON_INTERACTIVE or bool(os.environ.get("SMART_DELIVERY_NO_SHOW"))
    if headless or force_save:
        path = Path(save_path) if save_path else _DEFAULT_IMAGE
        path.parent.mkdir(parents=True, exist_ok=True)
        plt.gcf().savefig(path, dpi=150)
        print(f"[visualization] figure saved to: {path}")
        return str(path)
    plt.show()
    return None

# ----------------------------------------------------------------------
# Analysis additions (member 5): animation and dashboard
# ----------------------------------------------------------------------
_DONE_COLOR, _TODO_COLOR = "#1D9E75", "#F2A93B"


def _rebuild_env(result, with_new_orders: bool = False):
    """Rebuild the city of a SimResult (same Config + seed = same city).
    Returns (env, new_customers) with new_customers = [(location_id, x, y, tick)] taken from the
    'new_orders' events (needs the 'locations' key; older results simply have none).
    with_new_orders=True also appends those customers to env.locations."""
    env = CityEnvironment(result.config)
    new_customers = []
    for ev in result.events:
        if ev.get("kind") == "new_orders":
            for k, x, y in ev.get("locations", []):
                new_customers.append((int(k), float(x), float(y), int(ev["t"])))
    if with_new_orders:
        by_xy = {(b.x, b.y): bid for bid, b in env.buildings.items()}
        for k, x, y, _ in sorted(new_customers):
            bid = by_xy.get((x, y))
            if bid is not None and k == len(env.locations):
                env.locations.append(Location(k, bid, x, y, f"C{k}"))
    return env, new_customers


def _vehicle_trails(result) -> dict:
    """Stops each vehicle actually visited, in order: {vehicle_id: [0, c1, c2, ..., 0]}."""
    trails = {}
    for snap in result.history:
        for vid, v in snap.vehicles.items():
            tr = trails.setdefault(vid, [0])
            if v.route and v.route[0] != tr[-1]:
                tr.append(v.route[0])
    for vid, tr in trails.items():
        broken = result.history[-1].vehicles[vid].status == "broken"
        if tr[-1] != 0 and not broken:
            tr.append(0)
    return trails


def animate(result, save_path=None, interval_ms=100, *, show_window=True, max_frames=300):
    """Animate a recorded run (Simulation(..., record=True)).
    Vehicles move (one color each), jammed streets are red, customers turn green once delivered,
    and a counter shows time and delivered/total.
    save_path     : .gif path -> saves the animation (needs pillow) instead of opening a window.
    show_window   : when no save_path, open the window (False = just build and return it, for tests).
    max_frames    : long runs are sampled down to about this many frames."""
    history = result.history
    if not history:
        raise ValueError("animate() needs a result with history (run Simulation with record=True)")
    cfg = result.config
    env, new_customers = _rebuild_env(result)

    customers = [(loc.id, loc.x, loc.y, 0) for loc in env.locations[1:]] + sorted(new_customers)
    ids = np.array([c[0] for c in customers])
    xy = np.array([[c[1], c[2]] for c in customers], dtype=float).reshape(-1, 2)
    appear = np.array([c[3] for c in customers])

    visited_at, seen = [], set()                 # customers reached so far, per frame
    for snap in history:
        for v in snap.vehicles.values():
            if v.route and v.route[0] != 0:
                seen.add(v.route[0])
        visited_at.append(frozenset(seen))

    step = max(1, len(history) // max_frames)
    frames = list(range(0, len(history), step))
    if frames[-1] != len(history) - 1:
        frames.append(len(history) - 1)

    fig, ax = plt.subplots(figsize=(11, 7.5))
    draw_city(env, ax=ax, show_traffic=False, title="")
    jam_lc = LineCollection([], colors="#E24B4A", linewidths=5, alpha=0.8, zorder=3)
    ax.add_collection(jam_lc)
    cust_sc = ax.scatter([], [], s=90, zorder=6, edgecolors="black", linewidths=0.8)
    lines = {}
    for k, vid in enumerate(history[0].vehicles):
        (lines[vid],) = ax.plot([], [], ls="", marker="s", ms=11, mec="black", zorder=7,
                                color=ROUTE_COLORS[k % len(ROUTE_COLORS)], label=vid)
    ax.legend(loc="upper right")
    txt = ax.text(0.01, 0.99, "", transform=ax.transAxes, va="top", fontsize=11, zorder=10,
                  bbox=dict(boxstyle="round", facecolor="white", alpha=0.85))

    def update(fi):
        snap = history[fi]
        jam_lc.set_segments([[env.node_xy(tuple(e[0])), env.node_xy(tuple(e[1]))]
                             for e in snap.jammed_edges])
        mask = appear <= snap.t
        if mask.any():
            cust_sc.set_offsets(xy[mask])
            cust_sc.set_facecolors([_DONE_COLOR if int(c) in visited_at[fi] else _TODO_COLOR
                                    for c in ids[mask]])
        else:
            cust_sc.set_offsets(np.empty((0, 2)))
        for vid, line in lines.items():
            v = snap.vehicles[vid]
            line.set_data([v.x], [v.y])
            broken = v.status == "broken"
            line.set_marker("X" if broken else "s")
            line.set_alpha(0.45 if broken else 1.0)
        total = cfg.num_customers + sum(e["count"] for e in result.events
                                        if e["kind"] == "new_orders" and e["t"] <= snap.t)
        txt.set_text(f"t = {snap.t}  ({snap.t * cfg.tick_seconds / 60:.1f} min)\n"
                     f"delivered {snap.delivered} / {total}\n"
                     f"{result.scenario} | {result.planner}")
        return [jam_lc, cust_sc, txt, *lines.values()]

    anim = FuncAnimation(fig, update, frames=frames, interval=interval_ms, blit=False, repeat=True)
    if save_path:
        path = Path(save_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        anim.save(str(path), writer=PillowWriter(fps=max(1, round(1000 / interval_ms))), dpi=80)
        plt.close(fig)
        print(f"[visualization] animation saved to: {path}")
        return anim
    update(frames[-1])                            # headless show() then saves the final frame
    if show_window:
        show()
    return anim


def plot_dashboard(result, ax=None):
    """Map of the routes actually driven + a metrics panel (delivered of total, distance, time, fuel...).
    ax=None : creates a figure with the map on the left and the panel on the right, returns the Figure.
    ax given: draws only the metrics panel on it and returns that ax.
    The caller shows or saves the figure (use show())."""
    from src.metrics import compute_metrics
    m = result.metrics or compute_metrics(result)
    total = result.raw.get("total_orders", m["delivered"] + m["failed"])
    rows = [("Delivered", f"{m['delivered']} / {total}"),
            ("Distance", f"{m['total_distance_km']:.2f} km"),
            ("Drive time", f"{m['total_time_s'] / 60:.1f} min"),
            ("Fuel", f"{m['fuel_l']:.2f} L"),
            ("Makespan", f"{m['makespan_ticks']} ticks"),
            ("Replans", str(m["replans"])),
            ("Late", str(m["late"])),
            ("Messages", str(m["messages_sent"])),
            ("Utility", f"{m['utility_total']:.0f}")]

    fig = None
    if ax is None:
        fig = plt.figure(figsize=(14, 7.5))
        grid = fig.add_gridspec(1, 2, width_ratios=[3, 1])
        ax_map, ax = fig.add_subplot(grid[0]), fig.add_subplot(grid[1])
        env, _ = _rebuild_env(result, with_new_orders=True)
        trails = {vid: [x for x in tr if x < len(env.locations)]
                  for vid, tr in _vehicle_trails(result).items()} if result.history else {}
        draw_city(env, ax=ax_map, routes=trails or None, show_traffic=False,
                  title=f"{result.scenario} | {result.planner}  (routes actually driven)")

    ax.axis("off")
    ax.set_title("Metrics")
    y = 0.95
    for label, value in rows:
        ax.text(0.02, y, label, transform=ax.transAxes, fontsize=11, color="#5F5E5A")
        ax.text(0.98, y, value, transform=ax.transAxes, ha="right", fontsize=12, fontweight="bold")
        y -= 0.09
    if fig is not None:
        fig.tight_layout()
        return fig
    return ax

def _mean_std(values):
    vals = [float(v) for v in values]
    if not vals:
        return 0.0, 0.0
    mean = sum(vals) / len(vals)
    if len(vals) < 2:
        return mean, 0.0
    return mean, (sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)) ** 0.5


def plot_comparison(rows, metric, path=None, title=None):
    """Grouped bar chart: one group per scenario, one bar per planner.
    Bar height = mean of `metric` over the rows of that (scenario, planner), error bar = std (sample).
    rows : list of dicts as produced by experiments.compare.run_grid (pass a single customer size
           if you do not want sizes averaged together).
    path : if given, saves the PNG there (parent folders are created) and closes the figure.
    Returns the Figure."""
    scenarios = list(dict.fromkeys(r["scenario"] for r in rows))
    planners = list(dict.fromkeys(r["planner"] for r in rows))
    fig, ax = plt.subplots(figsize=(10, 5.5))
    width = 0.8 / max(1, len(planners))
    for k, planner in enumerate(planners):
        means, stds = [], []
        for sc in scenarios:
            m, s = _mean_std([r[metric] for r in rows if r["scenario"] == sc and r["planner"] == planner])
            means.append(m)
            stds.append(s)
        xs = np.arange(len(scenarios)) + (k - (len(planners) - 1) / 2) * width
        ax.bar(xs, means, width, yerr=stds, capsize=3, label=planner,
               color=ROUTE_COLORS[k % len(ROUTE_COLORS)], edgecolor="#444441", linewidth=0.6)
    ax.set_xticks(np.arange(len(scenarios)))
    ax.set_xticklabels(scenarios)
    ax.set_ylabel(metric)
    ax.set_title(title or f"{metric} (mean ± std over seeds)")
    ax.legend(title="planner")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    if path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, dpi=150)
        plt.close(fig)
    return fig