# 🚚 Smart Delivery System

نظام توصيل ذكي (Agent-Based): عربيات توصيل كل واحدة **Utility-Based Agent** بتستخدم
**Ant Colony Optimization (ACO)** علشان تلاقي أحسن Route، في مدينة فيها مرور عشوائي
وزحمة ومعلومات ناقصة (Partial Observability).

> مادة Agent-Based Systems — فريق من 5 أعضاء. المرجع الكامل: [`ROADMAP.md`](ROADMAP.md)

## المتطلبات

- **Python 3.10 أو أحدث** (ويندوز / لينكس / ماك). الرابط: https://www.python.org/downloads/
  ويندوز: وإنت بتنزّله علّم على **Add python.exe to PATH**.
- الإنترنت مرة واحدة بس لتنزيل المكتبات (numpy, matplotlib, networkx, pytest, pillow).

## التشغيل

**ويندوز (PowerShell أو CMD)**

```powershell
cd smart-delivery
py -m venv venv
venv\Scripts\activate            # لو ظهر خطأ Execution Policy شوف قسم المشاكل تحت
python -m pip install -r requirements.txt
python check_setup.py             # فحص إن كل حاجة جاهزة
python main.py
python -m pytest -q
```

**لينكس / ماك**

```bash
cd smart-delivery
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
python check_setup.py
python main.py
python -m pytest -q
```

| الأمر | بيعمل إيه |
|---|---|
| `python check_setup.py` | يفحص جهازك ويقولك الحل لو فيه مشكلة |
| `python main.py` | يشغّل محاكاة كاملة (سيناريو `normal` بـ ACO) ويطبع جدول الـ metrics |
| `python main.py --scenario breakdown --planner nn --seed 7` | السيناريو: `normal` / `heavy_traffic` / `breakdown` / `rush_orders` / `large_city`. الـ planner: `aco` / `nn` / `random`. وفيه كمان `--customers` و`--vehicles` |
| `python main.py --scenario breakdown --animate` | أنيميشن للمحاكاة في نافذة (العربيات بتتحرك، الزحمة بالأحمر، العملاء بيخضّروا لما يتسلّموا) |
| `python main.py --save out.json` | يحفظ النتيجة كاملة JSON |
| `python -m experiments.compare --quick` | مقارنة سريعة بين الـ planners (ثواني) |
| `python -m experiments.compare --workers 4` | المقارنة الكاملة (600 تشغيل): `results/compare.csv` و`results/summary.md` وصور في `docs/images/compare_*.png` |
| `python -m experiments.scalability` | الوقت والجودة مع زيادة العملاء وحجم المدينة (`results/scalability.csv` + `docs/images/scalability.png`) |
| `python -m experiments.profile_sim` | يوضّح الوقت بيروح فين في المحاكاة (`results/profile.txt`) |
| `python -m pytest -q` | الاختبارات (118) |
| `python -m experiments.aco_tuning` | رسم الـ Convergence + جداول ضبط ACO في `docs/` (1–2 دقيقة) |
| `python -m experiments.aco_tuning --quick` | نسخة سريعة (3 seeds) وبتحفظ في ملفات `*_quick` علشان ماتمسحش نتايج التقرير |

> الأوامر بتشتغل من **أي مجلد**، والصور والجداول بتتحفظ دايمًا جوه مجلد المشروع. بعد تفعيل الـ venv استخدم `python` على أي نظام.

## لو واجهتك مشكلة

| المشكلة | الحل |
|---|---|
| `python` مش معروف على ويندوز | جرّب `py` بدلها، أو أعد تنزيل Python وعلّم **Add to PATH** |
| ويندوز: `running scripts is disabled on this system` عند تفعيل الـ venv | في نفس نافذة PowerShell: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` ثم فعّل الـ venv تاني. أو استخدم **CMD** بدل PowerShell |
| `ModuleNotFoundError: numpy/matplotlib/networkx/PIL` | الـ venv مش متفعّل، أو لسه ماعملتش `python -m pip install -r requirements.txt` |
| `ModuleNotFoundError: config` أو `src` | شغّل الأوامر من مجلد المشروع، أو استخدم `python -m ...` زي الجدول فوق |
| لينكس: `ensurepip is not available` / `No module named venv` | `sudo apt install python3-venv python3-pip` |
| لينكس: `--animate` مابيفتحش نافذة | `sudo apt install python3-tk`. لو على SSH/سيرفر من غير شاشة فده طبيعي، احفظ الأنيميشن ملف GIF من كود Python: `animate(result, save_path="run.gif")` |
| ماك: matplotlib مابيفتحش نافذة | `python -m pip install --upgrade matplotlib` |
| `pytest` غير موجود | `python -m pip install -r requirements.txt` ثم استخدم `python -m pytest` |
| الكونسول بيعرض الحروف العربية ????? | طبيعي في ويندوز القديم؛ الرسايل الإنجليزي بس هي المهمة. النتايج مش بتتأثر |
| `Python 3.10 or newer` عند التشغيل | نزّل Python أحدث (النسخة القديمة 3.8 وأقل مش مدعومة) |
| تشغيل التجارب بطيء | استخدم `--quick`، أو `--workers 4` في `compare`، أو قلّل `num_customers` في `Config` |

## الحالة

| الجزء | الحالة |
|---|---|
| البيئة + Models + Config + Agent المجرّد | ✅ |
| ACO + Baselines | ✅ |
| Utility + DeliveryAgent + Dispatcher + Messaging | ✅ |
| Simulation + Scenarios + Metrics | ✅ |
| Visualization (animate / dashboard) + Experiments (compare / scalability / profile) + CI | ✅ |

## نتايج ACO (10 Seeds لكل حجم، متوسط ± انحراف)

| عدد العملاء | Random | Nearest Neighbor | ACO |
|---|---|---|---|
| 10 | 986 ± 98 s | 654 ± 69 s | **602 ± 36 s** |
| 20 | 1928 ± 143 s | 1000 ± 61 s | **912 ± 45 s** |
| 30 | 2819 ± 179 s | 1315 ± 56 s | **1175 ± 31 s** |

ACO أحسن من Nearest Neighbor بنسبة 8–11% وأسرع من 0.5 ثانية حساب. التفاصيل في [`docs/aco_tuning.md`](docs/aco_tuning.md)،
ورسم الـ Convergence في `docs/images/aco_convergence.png`.

## الهيكل

```
config.py              كل الإعدادات
main.py                تشغيل محاكاة من سطر الأوامر
src/models.py          Building, Location, Order, Message
src/environment.py     CityEnvironment (مدينة + مرور + حسّاسات)
src/planning/          aco.py (ACOPlanner) · baselines.py · utils.py
src/agents/            base.py · utility.py · delivery_agent.py · dispatcher.py · messaging.py
src/simulation.py      Simulation (الـ loop الكامل)
src/scenarios.py       السيناريوهات والأحداث
src/metrics.py         حساب الـ metrics
src/visualization.py   رسم الخريطة · animate · plot_dashboard · plot_comparison
check_setup.py         فحص الجهاز
experiments/           aco_tuning · compare · scalability · profile_sim
tests/                 اختبارات pytest
results/               جداول CSV وملخصات
docs/                  رسومات وجداول
.github/workflows/     CI (pytest على كل push)
```