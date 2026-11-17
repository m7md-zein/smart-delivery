"""
aco_tuning.py  (عضو 2)
بيعمل حاجتين:
  1) Convergence: رسم أحسن طول Route لكل iteration (متوسط على عدة seeds).
  2) ضبط الـ Parameters: كل مرة نغيّر باراميتر واحد ونقيس متوسط زمن الـ Route،
     ونكتب النتيجة في docs/aco_tuning.md علشان تتحط في التقرير.

التشغيل:   python -m experiments.aco_tuning            (حوالي دقيقة إلى دقيقتين)
           python -m experiments.aco_tuning --quick    (نسخة سريعة: 3 seeds بس، وبتحفظ في ملفات *_quick عشان ماتكتبش على نتايج التقرير)
           python -m experiments.aco_tuning --show     (يفتح نافذة الرسم كمان)
بيشتغل من أي مجلد، والنتايج دايمًا بتتحفظ في docs/ جوه المشروع.
"""
from __future__ import annotations
import functools
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:             # يخلّي "python experiments/aco_tuning.py" يشتغل كمان
    sys.path.insert(0, str(ROOT))

import matplotlib
if "--show" not in sys.argv:
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from config import Config, DEFAULT_CONFIG
from src.environment import CityEnvironment
from src.planning.aco import ACOPlanner
from src.planning.baselines import nearest_neighbor, random_route
from src.planning.utils import route_cost

N_CUSTOMERS = 50                      # مسألة أصعب علشان الفروق بين الإعدادات تبان
CITY = dict(block_cols=8, block_rows=6)  # 192 مبنى
QUICK = "--quick" in sys.argv
SEEDS = list(range(3 if QUICK else 10))
OUT_DIR = str(ROOT / "docs")
IMG_DIR = os.path.join(OUT_DIR, "images")


def make_problem(seed: int, n: int = N_CUSTOMERS, city: dict | None = None):
    env = CityEnvironment(Config(seed=seed, num_customers=n, **(CITY if city is None else city)))
    m = env.cost_matrix(list(range(n + 1)))
    return list(range(1, n + 1)), (lambda a, b: float(m[a, b]))


@functools.lru_cache(maxsize=None)
def problem(seed: int):
    """المسألة الأساسية لكل seed (بتتحسب مرة واحدة عند أول استخدام، مش وقت الـ import)."""
    return make_problem(seed)


def run(seed: int, **kw) -> tuple[float, float, ACOPlanner]:
    """بيشغّل ACO على مسألة seed ويرجّع (التكلفة, الزمن بالثواني, الـ planner)."""
    c = DEFAULT_CONFIG
    params = dict(n_ants=c.aco_ants, n_iter=c.aco_iterations, alpha=c.aco_alpha,
                  beta=c.aco_beta, rho=c.aco_rho, q=c.aco_q, local_search=False)
    params.update(kw)
    targets, f = problem(seed)
    planner = ACOPlanner(seed=seed, **params)
    t0 = time.perf_counter()
    route = planner.plan(0, targets, f)
    return route_cost(route, f), time.perf_counter() - t0, planner


def evaluate(**kw) -> tuple[float, float, float]:
    res = [run(s, **kw) for s in SEEDS]
    costs = np.array([r[0] for r in res])
    return costs.mean(), costs.std(), float(np.mean([r[1] for r in res]))


def convergence_plot() -> str:
    os.makedirs(IMG_DIR, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4.8))
    lowest = np.inf
    for label, kw, color in (("ACO (Ant System + Elitist)", dict(local_search=False), "#378ADD"),
                             ("ACO + 2-opt", dict(local_search=True), "#1D9E75")):
        hist = np.array([run(s, **kw)[2].history for s in SEEDS])
        mean, std = hist.mean(axis=0), hist.std(axis=0)
        lowest = min(lowest, (mean - std).min())
        x = np.arange(1, hist.shape[1] + 1)
        ax.plot(x, mean, color=color, lw=2, label=label)
        ax.fill_between(x, mean - std, mean + std, color=color, alpha=0.15)

    nn = np.mean([route_cost(nearest_neighbor(0, *problem(s)), problem(s)[1]) for s in SEEDS])
    rnd = np.mean([route_cost(random_route(0, *problem(s), seed=s), problem(s)[1]) for s in SEEDS])
    ax.axhline(nn, color="#D85A30", ls="--", label=f"Nearest Neighbor ({nn:.0f} s)")
    ax.plot([], [], color="#888780", ls=":", label=f"Random ({rnd:.0f} s, off-scale)")
    ax.set_ylim(lowest * 0.97, nn * 1.35)         # Random بعيد جدًا، بنعرضه في الـ legend بس
    ax.set_xlabel("Iteration")
    ax.set_ylabel("Best route time so far (s)")
    ax.set_title(f"ACO convergence  ({N_CUSTOMERS} customers, mean ± std over {len(SEEDS)} seeds)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    path = os.path.join(IMG_DIR, "aco_convergence_quick.png" if QUICK else "aco_convergence.png")
    fig.savefig(path, dpi=150)
    return path


def tuning_tables() -> str:
    c = DEFAULT_CONFIG
    base_mean, base_std, base_t = evaluate()
    lines = [
        "# ضبط معاملات ACO (Parameter Tuning)",
        "",
        f"- مسألة صعبة: {N_CUSTOMERS} عميل على مدينة {CITY['block_cols']}x{CITY['block_rows']} بلوك، {len(SEEDS)} seeds مختلفة، "
        "مرور = 1.0 (بدون زحمة)، التكلفة = زمن الـ Route بالثواني.",
        "- جداول الـ Sweep بتقيس ACO الخام (Elitist من غير 2-opt) علشان نشوف تأثير الباراميترات نفسها. "
        "على 20 عميل كل الإعدادات بتوصل لنفس الحل، علشان كده اخترنا مسألة أصعب.",
        f"- الإعداد الأساسي: ants={c.aco_ants}, iterations={c.aco_iterations}, alpha={c.aco_alpha}, "
        f"beta={c.aco_beta}, rho={c.aco_rho}, q={c.aco_q}, elitist=2.0.",
        f"- الإعداد الأساسي بيدّي **{base_mean:.1f} ± {base_std:.1f} s** في **{base_t:.2f} s** حساب.",
        "- كل جدول بيغيّر باراميتر واحد والباقي ثابت. الأقل أحسن.",
        "",
    ]
    sweeps = [
        ("alpha (أهمية الفيرمون)", "alpha", [0.0, 0.5, 1.0, 2.0, 3.0]),
        ("beta (أهمية المسافة)", "beta", [0.0, 1.0, 2.0, 3.0, 5.0, 8.0]),
        ("rho (معدل التبخر)", "rho", [0.1, 0.3, 0.5, 0.7, 0.9]),
        ("عدد النمل", "n_ants", [5, 10, 20, 40, 80]),
        ("عدد الـ iterations", "n_iter", [10, 25, 50, 100, 200]),
    ]
    for title, key, values in sweeps:
        lines += [f"## {title}", "", f"| {key} | متوسط الزمن (s) | الانحراف | زمن الحساب (s) |", "|---|---|---|---|"]
        for v in values:
            m, s, t = evaluate(**{key: v})
            mark = " ← الحالي" if v == getattr(c, {"alpha": "aco_alpha", "beta": "aco_beta", "rho": "aco_rho",
                                                   "n_ants": "aco_ants", "n_iter": "aco_iterations"}[key]) else ""
            lines.append(f"| {v}{mark} | {m:.1f} | {s:.1f} | {t:.2f} |")
        lines.append("")

    # مقارنة: بدون 2-opt وبدون Elitist (Ant System الخام) عند عدد iterations قليل
    lines += ["## تأثير الإضافات (Elitist / 2-opt) عند 10 iterations", "",
              "| النسخة | متوسط الزمن (s) | الانحراف |", "|---|---|---|"]
    for name, kw in (("Ant System خام", dict(elitist=0.0, local_search=False)),
                     ("+ Elitist", dict(elitist=2.0, local_search=False)),
                     ("+ Elitist + 2-opt", dict(elitist=2.0, local_search=True))):
        m, s, _ = evaluate(n_iter=10, **kw)
        lines.append(f"| {name} | {m:.1f} | {s:.1f} |")
    lines.append("")

    # مقارنة نهائية بالـ Baselines على أحجام مختلفة
    lines += ["## ACO مقابل الـ Baselines", "",
              "| عدد العملاء | Random | Nearest Neighbor | ACO | تحسّن ACO عن NN | ACO ≤ NN |", "|---|---|---|---|---|---|"]
    for n in (10, 20, 30, 50):
        r_, nn_, a_, w = [], [], [], 0
        for s in SEEDS:
            targets, f = make_problem(s, n, city=dict(block_cols=8, block_rows=6) if n > 30 else {})
            r_.append(route_cost(random_route(0, targets, f, seed=s), f))
            nn_.append(route_cost(nearest_neighbor(0, targets, f), f))
            p = ACOPlanner(c.aco_ants, c.aco_iterations, c.aco_alpha, c.aco_beta, c.aco_rho, c.aco_q, seed=s)
            a_.append(route_cost(p.plan(0, targets, f), f))
            w += a_[-1] <= nn_[-1] + 1e-9
        imp = 100 * (1 - np.mean(a_) / np.mean(nn_))
        lines.append(f"| {n} | {np.mean(r_):.0f} ± {np.std(r_):.0f} | {np.mean(nn_):.0f} ± {np.std(nn_):.0f} | "
                     f"{np.mean(a_):.0f} ± {np.std(a_):.0f} | {imp:.1f}% | {w}/{len(SEEDS)} |")
    lines.append("")
    path = os.path.join(OUT_DIR, "aco_tuning_quick.md" if QUICK else "aco_tuning.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return path


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    print("Running ACO experiments%s ..." % (" (quick mode)" if QUICK else ""))
    print("Convergence plot ->", convergence_plot())
    print("Tuning tables    ->", tuning_tables())
    if "--show" in sys.argv:
        plt.show()


if __name__ == "__main__":
    main()
