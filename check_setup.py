"""
check_setup.py - فحص سريع إن جهازك جاهز لتشغيل المشروع (ويندوز / لينكس / ماك).

    python check_setup.py

بيفحص: نسخة Python، المكتبات، إمكانية فتح نافذة الرسم، وبيشغّل تجربة صغيرة (مدينة + ACO).
لو فيه مشكلة بيطبعلك الحل المناسب لنظامك. (الرسايل بالإنجليزي علشان كونسول ويندوز بيبوّظ العربي.)
"""
import importlib
import os
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(errors="replace")

IS_WINDOWS = platform.system() == "Windows"
IS_LINUX = platform.system() == "Linux"
PIP = "py -m pip" if IS_WINDOWS else "python3 -m pip"

problems = []
warnings = []


def ok(msg):
    print(f"  [ OK ] {msg}")


def warn(msg, fix=None):
    print(f"  [WARN] {msg}")
    warnings.append(msg)
    if fix:
        print(f"         -> {fix}")


def bad(msg, fix=None):
    print(f"  [FAIL] {msg}")
    problems.append(msg)
    if fix:
        print(f"         -> {fix}")


def check_python():
    print("Python")
    v = sys.version_info
    where = f"{platform.system()} {platform.release()}, Python {v.major}.{v.minor}.{v.micro}"
    if v < (3, 9):
        bad(f"{where} is too old (need 3.10+)", "Install a newer Python from https://www.python.org/downloads/")
    elif v < (3, 10):
        warn(f"{where}: 3.10+ is recommended", "Install Python 3.10 or newer")
    else:
        ok(where)
    if sys.prefix == getattr(sys, "base_prefix", sys.prefix):
        warn("Not running inside a virtual environment (venv)",
             "Optional but recommended: python -m venv venv  then activate it (see README)")
    else:
        ok("Running inside a virtual environment")


def check_packages():
    print("Packages")
    for name, minimum, required in (("numpy", "1.24", True), ("matplotlib", "3.7", True),
                                    ("networkx", "3.0", True), ("pytest", "7.0", False)):
        try:
            mod = importlib.import_module(name)
            ok(f"{name} {getattr(mod, '__version__', '?')}")
        except ImportError:
            fix = f"{PIP} install -r requirements.txt"
            (bad if required else warn)(f"{name} is not installed", fix)


def check_display():
    print("Plot window")
    try:
        import matplotlib
        import matplotlib.pyplot as plt
        fig = plt.figure()
        plt.close(fig)
        backend = matplotlib.get_backend()
    except Exception as exc:                      # noqa: BLE001
        warn(f"matplotlib could not start a figure ({exc})")
        return
    if backend.lower() in {"agg", "pdf", "svg", "ps", "cairo", "pgf", "template"}:
        fix = None
        if IS_LINUX and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
            fix = "No display detected (SSH/server?). That is fine: figures are saved as PNG in docs/images/"
        elif IS_LINUX:
            fix = "To get windows: sudo apt install python3-tk   (Fedora: sudo dnf install python3-tkinter)"
        warn(f"matplotlib backend is '{backend}' (no window): plots will be saved as PNG files instead", fix)
    else:
        ok(f"matplotlib backend '{backend}' can open windows")


def check_project():
    print("Project")
    try:
        from config import Config
        from src.environment import CityEnvironment
        from src.planning.aco import ACOPlanner
        from src.planning.baselines import nearest_neighbor
        from src.planning.utils import is_valid_route, route_cost

        t0 = time.perf_counter()
        env = CityEnvironment(Config(num_customers=10))
        ids = list(range(11))
        m = env.cost_matrix(ids)
        cost = lambda a, b: float(m[a, b])
        route = ACOPlanner(10, 20, seed=1).plan(0, ids[1:], cost)
        nn = nearest_neighbor(0, ids[1:], cost)
        if not is_valid_route(route, 0, ids[1:]):
            bad("ACO returned an invalid route")
            return
        ok(f"city + ACO work ({time.perf_counter() - t0:.2f}s): ACO {route_cost(route, cost):.0f}s "
           f"vs Nearest Neighbor {route_cost(nn, cost):.0f}s")
    except Exception as exc:                      # noqa: BLE001
        bad(f"project smoke test failed: {type(exc).__name__}: {exc}",
            f"Run this from the project folder ({ROOT}) after: {PIP} install -r requirements.txt")


def check_paths():
    print("Folder")
    try:
        probe = ROOT / "docs" / "images" / ".write_test"
        probe.parent.mkdir(parents=True, exist_ok=True)
        probe.write_text("x", encoding="utf-8")
        probe.unlink()
        ok(f"project folder is writable: {ROOT}")
    except OSError as exc:
        bad(f"cannot write inside the project folder ({exc})",
            "Move the project out of protected folders (e.g. Program Files, OneDrive-locked or read-only drives)")
    if IS_WINDOWS and len(str(ROOT)) > 200:
        warn("Project path is very long; Windows may fail on long paths", "Move the folder closer to C:\\")


def main():
    print(f"Smart Delivery setup check  ({ROOT})\n")
    check_python()
    check_packages()
    check_display()
    check_paths()
    check_project()
    print()
    if problems:
        print(f"RESULT: {len(problems)} problem(s) found - fix the [FAIL] lines above, then run this again.")
        return 1
    print("RESULT: everything works." + (f" ({len(warnings)} warning(s), not blocking)" if warnings else ""))
    print("Next:  python main.py   |   pytest -q   |   python -m experiments.aco_tuning --quick")
    return 0


if __name__ == "__main__":
    sys.exit(main())
