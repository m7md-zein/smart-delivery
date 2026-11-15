# 🚚 Smart Delivery System

نظام توصيل ذكي (Agent-Based): عربيات توصيل كل واحدة **Utility-Based Agent** بتستخدم
**Ant Colony Optimization (ACO)** علشان تلاقي أحسن Route، في مدينة فيها مرور عشوائي
وزحمة ومعلومات ناقصة (Partial Observability).

> مادة Agent-Based Systems — فريق من 5 أعضاء. المرجع الكامل: [`ROADMAP.md`](ROADMAP.md)

## التشغيل

```bash
python -m venv venv
venv\Scripts\activate          # ويندوز  |  ماك/لينكس: source venv/bin/activate
pip install -r requirements.txt
python main.py                 # يطبع بيانات المدينة + مقارنة ACO بالـ Baselines ويرسم الخريطة
pytest -q                      # الاختبارات
python -m experiments.aco_tuning   # رسم الـ Convergence + جداول ضبط ACO (docs/)
```

## الحالة

| الجزء | الحالة |
|---|---|
| البيئة + Models + Config + Agent المجرّد + Visualization | ✅ |
| ACO + Baselines | ✅ |
| Utility + DeliveryAgent + Dispatcher + Messaging | ⬜ |
| Simulation + Metrics + Experiments | ⬜ |
| التقرير + Slides | ⬜ |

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
config.py            كل الإعدادات
main.py              تشغيل تجريبي
src/models.py        Building, Location, Order, Message
src/environment.py   CityEnvironment (مدينة + مرور + حسّاسات)
src/planning/        aco.py (ACOPlanner) · baselines.py · utils.py
src/agents/          base.py (+ باقي الـ Agents)
src/visualization.py رسم الخريطة والـ Routes
experiments/         aco_tuning.py (+ compare.py)
tests/               اختبارات pytest
docs/                جداول ورسومات التقرير
```
