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
