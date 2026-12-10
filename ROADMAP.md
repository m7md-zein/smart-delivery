# 🚚 Smart Delivery System — Project Roadmap

**المادة:** Agent-Based Systems  |  **الدرجة:** 10  |  **عدد الفريق:** 5  |  **اللغة:** Python 3.10+ (VS Code)

> الملف ده هو **المرجع الوحيد** للفريق. كل عضو يقرأه كله، وبعدين يروح لجزئه (القسم 6) وينفذه بناءً على الـ Contracts اللي في القسم 5.

---

## 0) الحالة الحالية وتسليم الشغل (Handoff)

> **لو انت Claude بتقرأ الملف ده**: صاحب الملف عضو في فريق من 5 طلبة، وبيكمل جزءه من المشروع. معاك الملف ده بس ومعندكش أي سياق من محادثات قبل كده. الأقسام 0 و5 و6 هي اللي تعتمد عليها. **اللي مكتوب هنا هو الكود الحقيقي الموجود في الـ Repo**، فاتبعه لو لقيت أي اختلاف مع باقي الملف.

### الحالة

| الجزء | الحالة |
|---|---|
| `config.py`, `src/models.py`, `src/environment.py`, `src/visualization.py`, `src/agents/base.py`, `tests/test_environment.py` | ✅ خلصوا (عضو 1)، 7 اختبارات بتنجح |
| `README.md`، `main.py`، `check_setup.py`، `tests/conftest.py`، `tests/test_visualization.py`، `.gitattributes`، توافق ويندوز/لينكس | ✅ (اتكمّلوا مع عضو 2) |
| `planning/aco.py`, `planning/baselines.py`, `planning/utils.py`, `experiments/aco_tuning.py`, `tests/test_planning.py` | ✅ خلصوا (عضو 2)، 22 اختبار بينجحوا (إجمالي 31 مع اختبارات الرسم) |
| `agents/utility.py`, `delivery_agent.py`, `dispatcher.py`, `messaging.py` | ⬜ عضو 3 (الملفات فاضية) |
| `simulation.py`, `metrics.py`, `experiments/compare.py` | ⬜ عضو 4 (الملفات فاضية) |
| `tests/` الباقي، التقرير، Slides، تحديث ملف الـ Word | ⬜ عضو 5 |

الـ Repo: `https://github.com/m7md-zein/smart-delivery` (Private). الفرع الرئيسي `main`.

### الكود الموجود فعلًا (الـ API الحقيقي)

**`config.py`**: `Config` dataclass و`DEFAULT_CONFIG = Config()`. أهم الحقول (الوحدات: متر / ثانية / لتر):
`seed=42`, `block_cols=6`, `block_rows=4`, `buildings_per_block=4`, `building_size=50`, `street_width=60`, `lanes=2`, `num_customers=20`, `demand_min=1`, `demand_max=5`, `num_vehicles=3`, `vehicle_capacity=25`, `speed_mps=8`, `fuel_l_per_km=0.12`, `tick_seconds=5`, `traffic_noise_std`, `jam_probability=0.02`, `jam_factor=3`, `jam_duration=15`, `traffic_max=5`, `sensor_radius=300`, `reward_per_delivery=100`, `w_distance=1`, `w_time=2`, `w_fuel=3`, `w_late=10`, `aco_ants=20`, `aco_iterations=50`, `aco_alpha=1`, `aco_beta=3`, `aco_rho=0.5`, `aco_q=100`, `max_ticks=500`, `replan_threshold=0.3`.
خصائص محسوبة: `block_size`, `pitch`, `utility_weights` (dict: `reward, w_d, w_t, w_f, w_late`).

**`src/models.py`**: `Node = tuple[int,int]`، ثوابت الحالات `PENDING / ASSIGNED / DELIVERED / FAILED`، وثوابت الرسائل `TRAFFIC_UPDATE / ORDER_REASSIGN / STATUS`، و dataclasses:
`Building(id, block_id, slot, x, y, access_node)`, `Location(id, building_id, x, y, name="")`, `Order(id, location_id, demand, created_at=0, deadline=None, status=PENDING, delivered_at=None)`, `Message(sender, receiver, type, payload={})`.

**`src/environment.py`**: `CityEnvironment(config=DEFAULT_CONFIG)` و`edge_key(u, v)` (مفتاح ثابت للشارع).
- `env.locations[0]` = الـ Depot، و`env.locations[1..N]` = العملاء. **رقم الـ location = مكانه في القايمة** (0 = Depot).
- `env.orders`: أوردر لكل عميل، و`order.id == order.location_id`.
- `env.depot_id = 0`, `env.t`, `env.graph` (networkx، عقد = تقاطعات `(i,j)`، حواف فيها `length, traffic, base, jam_until`), `env.blocks`, `env.buildings`.
- `env.step(t)`: يحدّث المرور (لازم تتنادي مرة في كل tick).
- `env.travel_time(i, j, traffic=None)`: زمن بالثواني. `traffic=None` معناها المرور **الحقيقي**، وغير كده `traffic` = dict `{edge_key: factor}` وهو **تقدير الـ Agent** (الشوارع اللي مش فيه = 1.0).
- `env.true_travel_time(i, j)`: نفس الحقيقي. الـ Agent **مايستخدمهاش** (بتكسّر Partial Observability).
- `env.distance(i, j)`: متر على الشوارع (مش بتتأثر بالمرور).
- `env.shortest_path(i, j, traffic=None) -> list[Node]`: التقاطعات اللي بيعدّي عليها المسار (من غير الـ Driveway).
- `env.cost_matrix(location_ids, traffic=None) -> np.ndarray`: مصفوفة زمن بين مجموعة مواقع. **استخدمها مع ACO** بدل ما تنادي `travel_time` كل مرة (الأسرع).
- `env.observe(location_id, radius=None) -> dict` و`env.observe_xy(x, y, radius=None)`: المرور **الحقيقي** للشوارع القريبة بس `{edge_key: factor}` (Partial Observability).
- `env.traffic_snapshot()` و`env.jammed_edges()`: للرسم والتجارب فقط، مش للـ Agent.
- `env.node_xy(node)`, `env.summary()`.

**`src/visualization.py`**: `draw_city(env, ax=None, routes=None, show_traffic=True, title=None)` و`show()`. `routes` = `{"V1": [0, 3, 7, 0], ...}` (قوايم location ids، تبدأ وتنتهي بـ 0).

**`src/agents/base.py`**: `Agent(agent_id)` (abstract) فيه `inbox` و`perceive(env)` و`decide()` و`act(env, bus=None)` و`step(env, bus=None)`.

**`src/planning/aco.py`** (عضو 2):
`ACOPlanner(n_ants=20, n_iter=50, alpha=1.0, beta=3.0, rho=0.5, q=100.0, seed=None, *, elitist=2.0, local_search=True)`
- `plan(start: int, targets: list[int], cost_fn: Callable[[int,int], float]) -> list[int]` بترجّع Route `[start, ..., start]` فيه كل الأهداف مرة واحدة بالظبط. لو `targets` فاضية بترجّع `[start, start]`. التكرار وإن الـ `start` يكون جوه `targets` بيتشال تلقائي. `start` ممكن يكون أي location مش بس 0.
- بعد كل `plan()`: `planner.history` (أحسن طول لحد كل iteration، بتنزل أو بتثبت)، `planner.iter_best` (أحسن طول جوه كل iteration)، `planner.last_cost` (تكلفة الـ Route المرجّع) — لرسم الـ Convergence.
- `cost_fn` لازم ترجّع أرقام محدودة وغير سالبة (غير كده `ValueError`). بتتنادي مرة لكل زوج (n² مرة) فاستخدم `cost_matrix` زي القرار رقم 3: `lambda a, b: M[idx[a], idx[b]]` (لو `targets` هي `ids[1:]` ومصفوفة `M` متبنية على `ids` بنفس الترتيب، `idx` هي نفسها `ids`).
- `seed` بيعمل `np.random.default_rng` واحد للـ planner: نفس الـ seed ونفس تسلسل النداءات = نفس النتيجة. نداءات `plan()` المتتالية على نفس الـ planner بتدّي نتايج مختلفة (بتكمل الـ stream)، فكل Agent ياخد planner خاص بيه أو seed مختلف.
- `elitist` (وزن ترسيب أحسن Route، 0 = Ant System عادي) و`local_search` (2-opt على أحسن نملة في كل iteration) كلمات مفتاحية بس، والـ Contract الأصلي ماتغيّرش.
- زمن الحساب: حوالي 0.2 ث لـ 20 عميل و0.3 ث لـ 30 عميل (20 نملة × 50 iteration) من غير حساب `cost_matrix`.

**`src/planning/baselines.py`**: `nearest_neighbor(start, targets, cost_fn) -> list[int]` و`random_route(start, targets, cost_fn=None, seed=None) -> list[int]` — نفس شكل الـ Route `[start, ..., start]`.

**`src/planning/utils.py`**: `route_cost(route, cost_fn) -> float`، `clean_targets(start, targets) -> list[int]`، `is_valid_route(route, start, targets) -> bool`، والنوع `CostFn`.

**`experiments/aco_tuning.py`**: `python -m experiments.aco_tuning` بيطلّع `docs/images/aco_convergence.png` و`docs/aco_tuning.md`.

**التوافق مع ويندوز/لينكس (اتراجع واتجرّب):**
- `src/visualization.py`: `show(save_path=None, force_save=False) -> str | None`. لو مفيش نافذة (Backend زي Agg، أو سيرفر، أو `SMART_DELIVERY_NO_SHOW=1`) بتحفظ PNG في `docs/images/city.png` بدل ما تفشل بصمت وبترجّع المسار. استخدمها بدل `plt.show()` في أي كود جديد.
- `python main.py --no-show` بيحفظ الرسم بدون نافذة. `python check_setup.py` بيفحص Python والمكتبات والنافذة وبيشغّل تجربة صغيرة ويطبع الحل لو فيه مشكلة.
- `experiments/aco_tuning.py` بيشتغل من أي مجلد (ROOT محسوب من مكان الملف)، و`--quick` بيحفظ في ملفات `*_quick`.
- `tests/conftest.py` بيفرض Agg وبيضمن الـ `sys.path`، فالاختبارات بتشتغل من غير شاشة. `src/__init__.py` فيه رسالة واضحة لو Python قديم.
- **قواعد للكل:** افتح أي ملف نصي بـ `encoding="utf-8"` صراحةً، وابنِ المسارات بـ `pathlib` (`Path(__file__)`) مش بـ `"docs/x"` نسبية، وماتطبعش حروف عربية في `print` (كونسول ويندوز بيبوّظها) واستخدم رسايل إنجليزي، وماتستخدمش `plt.show()` مباشرة.

### قرارات تصميم لازم الكل يلتزم بيها

1. **الزمن بالثواني، والـ tick = `cfg.tick_seconds` ثواني.** حوّل لـ ticks في الـ Simulation بس.
2. **الـ Agent مايشوفش المرور الحقيقي مباشرة.** يخزّن `known_traffic: dict[edge_key, float]`، ويحدّثه من `env.observe(...)` ومن رسائل `TRAFFIC_UPDATE`. المعلومة القديمة ممكن ترجّع تدريجيًا لـ 1.0.
3. **تكلفة ACO تيجي من `cost_matrix` بتقدير الـ Agent:** `M = env.cost_matrix(ids, traffic=agent.known_traffic)` ثم `cost_fn = lambda a, b: M[idx[a], idx[b]]`.
4. **البنزين** = `distance_km * cfg.fuel_l_per_km` (ممكن يتضرب في متوسط المرور). عضو 3 يقرر ويوثّق في الكود.
5. **كل التجارب بـ `seed`** علشان النتايج تتكرر.
6. **المدينة 6×4 بلوك (96 مبنى، 20 عميل، 3 عربيات)** هي الإعداد الافتراضي. التجارب الأكبر بتغيّر `Config(...)` بس.
7. **ACO بتخطّط Route واحد بس لمجموعة أهداف** (بدون سعة). تقسيم الأوردرات على العربيات واحترام السعة شغل الـ Dispatcher (عضو 3)، وبعدين كل Agent بيستدعي `plan()` على أوردراته.
8. **قيم ACO الافتراضية في `config.py` اتأكدت بالتجارب** (`docs/aco_tuning.md`): alpha=1, beta=3, rho=0.5, 20 نملة, 50 iteration هي الأحسن أو متعادلة مع الأحسن في كل جدول. التحسين المحلي 2-opt شغال افتراضيًا (بيسرّع الوصول للحل الجيد ومش بيغيّر الشكل العام). للمقارنة النظيفة مع الـ Baselines في التقرير ممكن تعمل `local_search=False`.
9. **تهيئة الفيرمون مرتبطة بحجم المسألة** (`tau0 = q / طول_Nearest_Neighbor`)، فالنتيجة مش بتتأثر لو التكلفة بالثواني أو بالمتر أو بأي وحدة.

### تعليمات لأي Claude بيساعد عضو في الفريق

- ساعد **خطوة بخطوة**: خطوة صغيرة، كود جاهز للنسخ واللصق، أمر اختبار واضح، ثم انتظر النتيجة قبل ما تكمل.
- اللغة: **عامية مصرية** مع الإبقاء على المصطلحات التقنية بالإنجليزي. البيئة: **Windows + VS Code + PowerShell + Python 3.11**، والمشروع بـ Python فقط.
- اشتغل في **ملفات صاحب الجزء بس** (القسم 6)، ومتغيّرش ملفات الباقي أو الـ Contracts (القسم 5) من غير ما تقول للمستخدم يبلّغ الجروب.
- اللي مش مكتوب هنا مش موجود: متفترضش دوال أو حقول مش مذكورة، وافتح الملف الحقيقي لو محتاج تتأكد.
- قبل كل Push: شغّل `pytest -q` و`python main.py`، واعمل `git pull origin main` الأول، واشتغل على فرع باسم الجزء مثل `member2-aco`.
- كل جزء لازم يجيله اختبارات في `tests/test_<الجزء>.py`.

### لما تخلّص جزءك: حدّث القسم 0 (إجباري)

علشان العضو اللي بعدك (و Claude بتاعه) يشتغل على الكود الحقيقي مش على التخمين، قبل الـ Pull Request:

1. غيّر صف جزءك في جدول **الحالة** من ⬜ لـ ✅، واكتب اسمك لو حبيت.
2. ضيف تحت **"الكود الموجود فعلًا"** فقرة قصيرة لجزءك فيها: أسماء الكلاسات والدوال **بالـ signatures الحقيقية** (المعاملات وقيم الإرجاع) وأي حاجة مهمة (مثلًا: ACO بترجّع route بيبدأ وينتهي بـ 0).
3. لو اتخذت قرار تصميم جديد (مثلًا معادلة البنزين)، ضيفه في **"قرارات تصميم"**.
4. لو غيّرت شيئًا في الـ Contracts (القسم 5) بعد اتفاق الجروب، صحّحه هناك كمان.
5. اعمل Commit للتعديل مع الكود في نفس الـ Pull Request.

**Prompt لـ Claude بتاعك في الآخر:**
```
خلّصت جزئي. اقرأ الكود اللي كتبته في ملفاتي، وحدّث القسم 0 في ROADMAP.md
(الحالة + الـ API الحقيقي + أي قرارات تصميم جديدة) بنفس أسلوب الأقسام الموجودة.
```

### Prompt جاهز لبداية الشغل (كل عضو ينسخه لـ Claude بتاعه)

```
أنا عضو رقم <X> في مشروع Smart Delivery (مادة Agent-Based، 5 أعضاء). مرفق ملف ROADMAP.md.
اقرأه كله خصوصًا القسم 0 (الكود الموجود فعلًا) والقسم 6 (جزئي).
نزّلت المشروع من GitHub وشغّلته وpytest عدّى (7 passed).
ساعدني أنفّذ جزئي خطوة بخطوة، وابعتلي الكود لأنسخه في VS Code.
ابدأ بالخطوة الأولى.
```

---

## 1) وصف المشروع

الـ Assignments (PEAS / ODESDA / Agent Type) اتحلت في ملف الـ Word، ودلوقتي بنحوّلها لـ **نظام شغال بالكود**.

**الفكرة:** مدينة فيها مخزن (Depot) وعدد من العملاء. فيه أكتر من عربية توصيل، وكل عربية **Agent** بيستقبل معلومات (Percepts) ويقرر ويتحرك. الهدف إن كل الأوردرات توصل بأقل مسافة ووقت وبنزين، من غير ما نتخطى سعة العربية، والـ Agents يتواصلوا مع بعض.

**القرارات الأساسية (جاية من الـ Assignments):**

| العنصر | القرار |
|---|---|
| نوع الـ Agent | **Utility-Based Agent** (بيقارن الخطط ويختار الأعلى Utility) |
| خوارزمية التخطيط | **Ant Colony Optimization (ACO)** — أداة للـ Agent، مش نوع Agent |
| البيئة | Partially Observable, Stochastic, Sequential, Dynamic, Mixed |
| Multi-Agent | أكتر من عربية + Dispatcher + رسائل بين الـ Agents |
| Baselines للمقارنة | Nearest Neighbor + Random Route |
| المدينة | شبكة كبيرة من البلوكات السكنية، كل بلوك فيه 4 مباني (2×2)، وبينها شوارع واسعة. العربيات بتمشي على الشوارع بس |

**مواصفات المدينة (City Spec):**

```
░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░   ░ = شارع (واسع، ممكن حارتين)
░░┌─────┬─────┐░░░┌─────┬─────┐░░░
░░│ B1  │ B2  │░░░│ B1  │ B2  │░░░   كل بلوك = 4 مباني (B1..B4)
░░├─────┼─────┤░░░├─────┼─────┤░░░
░░│ B3  │ B4  │░░░│ B3  │ B4  │░░░
░░└─────┴─────┘░░░└─────┴─────┘░░░
░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░
```

- المدينة = `BLOCK_COLS × BLOCK_ROWS` بلوك (مثلًا 6×4 = 24 بلوك = 96 مبنى؛ ممكن نكبّرها من `config.py`).
- كل بلوك فيه `BUILDINGS_PER_BLOCK = 4` مباني (2×2).
- الشوارع أوسع من المباني في الرسم (`STREET_WIDTH` أكبر من `BUILDING_SIZE`)، ولها حارتين (`LANES = 2`). الحارات بتقلل تأثير الزحمة، وبعد الحوادث الشارع بيبقى حارة واحدة.
- الأوردرات والعملاء على **مباني** (مش بلوكات)، وممكن يكون في أكتر من عميل في نفس البلوك.
- كل مبنى بيتوصل بأقرب تقاطع بشارع قصير (Driveway). الـ Depot مبنى مخصص في أحد البلوكات.
- المسافة بين أي مبنيين = أقصر مسار على الشوارع (Dijkstra) بعد تأثير المرور.

**المشروع بيثبت إيه؟** إن الـ Utility-Based Agent مع ACO بيدي نتايج أحسن من الـ Baselines، وده بيتقاس بأرقام ورسومات حقيقية.

---

## 2) ربط الـ Assignments بالكود (مهم للدكتور)

| من الـ Assignment | بيظهر في الكود إزاي |
|---|---|
| **P** (Performance) | دالة `utility()` + ملف `metrics.py` (مسافة، وقت، بنزين، نسبة التسليم) |
| **E** (Environment) | `environment.py` — مدينة، عملاء، Depot، مرور متغير |
| **A** (Actuators) | `act()` في الـ Agent: يتحرك، يختار Route، يحدّث حالة الأوردر، يبعت رسالة |
| **S** (Sensors) | `perceive()`: موقع GPS، المرور القريب، تفاصيل الأوردرات، حمولة العربية |
| Partially Observable | الـ Agent بيشوف المرور القريب منه بس + اللي يوصله من رسائل |
| Stochastic | المرور بيتغير عشوائي + حوادث (Traffic Jam) |
| Sequential | كل محطة بتأثر على اللي بعدها (الـ Route) |
| Dynamic | البيئة بتتغير أثناء التوصيل → Replanning |
| Mixed (Discrete/Continuous) | العملاء/الأوردرات Discrete، المسافة والزمن Continuous |
| Utility-Based | `agents/utility.py` + اختيار أحسن Route بالـ Utility |

---

## 3) فلو النظام (Architecture)

```
Simulation (loop بالـ ticks)
   │
   ├── CityEnvironment  ← بيحدّث المرور + الحوادث + أوردرات جديدة (اختياري)
   │
   ├── Dispatcher Agent ← يوزّع الأوردرات على العربيات (مع احترام السعة)
   │
   └── DeliveryAgent × N (كل واحد):
          perceive()  → بيجمع Percepts (حسّاسات)
          decide()    → ACOPlanner يقترح Routes + utility() يختار الأحسن
          act()       → يتحرك / يسلّم / يبعت رسالة
```

**ترتيب الـ tick الواحد:** البيئة تتحدّث → كل Agent يعمل `perceive` → `decide` (لو محتاج Replanning) → `act` → نسجّل الـ Metrics.

---

## 4) هيكل المشروع

```
smart-delivery/
├── README.md
├── ROADMAP.md                  ← الملف ده
├── requirements.txt            ← numpy, matplotlib, networkx, pytest
├── main.py                     ← تشغيل سيناريو كامل
├── config.py                   ← كل الإعدادات (حجم المدينة، عدد العملاء، عربيات، أوزان، ACO params)
├── src/
│   ├── models.py               ← Building, Location, Order, Message (dataclasses)
│   ├── environment.py          ← CityEnvironment
│   ├── agents/
│   │   ├── base.py             ← Agent (abstract: perceive/decide/act)
│   │   ├── delivery_agent.py   ← DeliveryAgent (Utility-Based)
│   │   ├── dispatcher.py       ← توزيع الأوردرات
│   │   ├── utility.py          ← دالة الـ Utility
│   │   └── messaging.py        ← MessageBus
│   ├── planning/
│   │   ├── aco.py              ← ACOPlanner
│   │   └── baselines.py        ← nearest_neighbor, random_route
│   ├── simulation.py           ← Simulation loop
│   ├── metrics.py              ← حساب ومقارنة النتايج
│   └── visualization.py        ← رسم الخريطة والـ Routes والمخططات
├── experiments/
│   └── compare.py              ← ACO vs Baselines (تجارب متكررة)
├── tests/
└── docs/                       ← التقرير + الـ Slides + الصور
```

---

## 5) الـ Contracts (الواجهات اللي الكل يلتزم بيها)

> الأسماء والـ signatures دي **ثابتة**. أي حد يحب يغيّر حاجة يبلّغ الفريق الأول. ده اللي بيخلي 5 أشخاص يشتغلوا من غير ما الكود يتعارض.

**`models.py`**
```python
Building(id: int, block_id: int, slot: int, x: float, y: float, access_node: tuple[int,int])
      # slot: 0..3 (مكانه داخل البلوك 2×2)؛ access_node = أقرب تقاطع
Location(id: int, building_id: int, x: float, y: float, name: str = "")   # مبنى عليه عميل أو Depot
Order(id: int, location_id: int, demand: int, created_at: int = 0,
      deadline: int | None = None, status: str = "pending")
      # status: pending | assigned | delivered | failed
Message(sender: str, receiver: str, type: str, payload: dict)
      # type: TRAFFIC_UPDATE | ORDER_REASSIGN | STATUS
```

**`environment.py` — `CityEnvironment`**
```python
step(t: int) -> None                         # يحدّث المرور والحوادث على الشوارع
travel_time(i, j, traffic=None) -> float     # ثواني؛ traffic=None = الحقيقي، dict = تقدير الـ Agent
true_travel_time(i, j) -> float              # الحقيقي (الـ Agent مايستخدمهاش مباشرة)
distance(i, j) -> float                      # متر على الشوارع
shortest_path(i, j, traffic=None) -> list[tuple[int,int]]   # تقاطعات الطريق (للرسم والحركة)
cost_matrix(location_ids, traffic=None) -> np.ndarray       # للاستخدام مع ACO
observe(location_id, radius=None) -> dict    # {edge_key: traffic_factor} للشوارع القريبة بس
graph: networkx.Graph  # عقد = تقاطعات، حواف = شوارع (length, traffic)
blocks: dict[int, list[int]]      # block_id -> [building_ids] (4 مباني لكل بلوك)
buildings: dict[int, Building]
depot_id: int ;  locations: list[Location]   # كل Location = مبنى عليه عميل + أقرب تقاطع ليه
```

**`planning/aco.py`**
```python
ACOPlanner(n_ants, n_iter, alpha, beta, rho, q, seed=None, *, elitist=2.0, local_search=True)   # الكلمات المفتاحية الإضافية اختيارية
plan(start: int, targets: list[int], cost_fn: Callable[[int,int], float]) -> list[int]
# بترجّع route مرتّب: [start, ..., start]. cost_fn هو اللي بيربط ACO بالـ Agent.
```

**`planning/baselines.py`**
```python
nearest_neighbor(start, targets, cost_fn) -> list[int]
random_route(start, targets, cost_fn, seed=None) -> list[int]
```

**`agents/utility.py`**
```python
route_metrics(route, cost_fn_time, dist_fn, fuel_rate) -> dict  # distance, time, fuel
utility(metrics: dict, weights: dict, delivered: int, late: int) -> float
# U = reward*delivered - (w_d*distance + w_t*time + w_f*fuel + w_late*late)
```

**`agents/base.py` + `delivery_agent.py`**
```python
class Agent: perceive(env) ; decide() ; act(env, bus)
DeliveryAgent(id, capacity, depot_id, weights, planner)
   .assigned_orders ; .known_traffic ; .current_location ; .route ; .load
```

**`agents/dispatcher.py`**
```python
assign_orders(orders, agents) -> dict[agent_id, list[Order]]   # sum(demand) <= capacity
```

**`simulation.py`**
```python
Simulation(config).run() -> dict    # يرجّع كل الـ Metrics + سجلّ الـ Routes
```

---

## 6) توزيع الأدوار على الـ 5

| # | العضو | المسؤولية الرئيسية | بيعتمد على |
|---|---|---|---|
| 1 | **انت (الأول)** | الأساس: Repo + Models + Environment + هيكل الـ Agent | — |
| 2 | عضو 2 | خوارزمية **ACO** + الـ Baselines + اختبارها | عضو 1 |
| 3 | عضو 3 | **Utility** + DeliveryAgent كامل + Dispatcher + Messaging + Replanning | عضو 1 و 2 |
| 4 | عضو 4 | **Simulation** + Metrics + Visualization + التجارب | الكل |
| 5 | عضو 5 | **Testing** + التقرير + الـ Slides + الدمج النهائي + الـ Demo | الكل |

> عضو 2 وعضو 3 وعضو 4 يقدروا يبدأوا بالتوازي بمجرد ما عضو 1 يرفع الأساس، لأن الـ Contracts ثابتة (يستخدموا Mock/بيانات تجريبية لحد ما الباقي يخلص).

### 👤 عضو 1 — الأساس (Foundation)
- [x] إنشاء الـ Repo على GitHub + هيكل المجلدات (القسم 4) + `requirements.txt` + `.gitignore`
- [x] `models.py`: Building, Location, Order, Message
- [x] `config.py`: حجم المدينة (`BLOCK_COLS`, `BLOCK_ROWS`, `BUILDINGS_PER_BLOCK=4`, `STREET_WIDTH`, `LANES`)، عدد العملاء، عدد العربيات، السعة، أوزان الـ Utility، إعدادات ACO، الـ seed
- [x] `environment.py`: توليد مدينة شبكية كبيرة بـ networkx (بلوكات، كل بلوك 4 مباني، شوارع واسعة بينها)، Depot وعملاء على بعض المباني، مرور (traffic factor) على كل شارع، `step()` للمرور العشوائي + الحوادث، `observe()` للمرور القريب بس (Partial Observability)، `true_travel_time()`
- [x] `agents/base.py`: كلاس `Agent` المجرّد (perceive/decide/act)
- [x] `main.py` بسيط يطبع بيانات المدينة ويتأكد إن البيئة شغالة
- [x] رفع الـ Repo + كتابة README مختصر
- **Definition of Done:** `python main.py` يشتغل، البيئة بتتغير مع الـ ticks، `observe()` بترجّع القريب بس.

### 👤 عضو 2 — خوارزمية ACO
- [x] `ACOPlanner`: Pheromone matrix، احتمال الاختيار `p_ij ∝ τ_ij^α · η_ij^β` حيث `η = 1/cost`، تبخّر `τ ← (1-ρ)τ`، تحديث `τ += Q / L_k`
- [x] الـ Route لازم يبدأ وينتهي في الـ Depot
- [x] `baselines.py`: Nearest Neighbor + Random
- [x] رسم Convergence (أحسن طول Route لكل iteration)
- [x] ضبط الـ Parameters (α, β, ρ, عدد النمل والـ iterations) وتوثيق اللي اخترتوه
- [x] Tests: ACO ≤ Random دايمًا، وغالبًا ≤ Nearest Neighbor
- **Definition of Done:** `plan()` شغالة على 10–30 عميل وبتفوق على الـ Baselines في المتوسط.

### 👤 عضو 3 — عقل الـ Agent (Utility + Multi-Agent)
- [ ] `utility.py`: `route_metrics()` + `utility()` بالأوزان من الـ config
- [ ] `DeliveryAgent`: `perceive()` (يحدّث `known_traffic` من الحسّاسات + الرسائل)، `decide()` (يطلب Routes من ACO بعدة إعدادات ويختار الأعلى Utility)، `act()` (يتحرك، يسلّم، يحدّث status)
- [ ] **Replanning:** لو المرور المعروف اتغير كتير أو حصلت حادثة أو أوردر جديد → إعادة تخطيط
- [ ] `dispatcher.py`: توزيع الأوردرات بين العربيات مع احترام السعة (Greedy أو Sweep أو Auction)
- [ ] `messaging.py`: MessageBus + مشاركة المرور بين العربيات + إعادة توزيع أوردرات عربية تعطلت
- **Definition of Done:** عربيات متعددة بتوصّل كل الأوردرات من غير تخطي السعة، وبتتصرف صح لما المرور يتغير.

### 👤 عضو 4 — المحاكاة والتجارب والرسم
- [ ] `simulation.py`: الـ loop الكامل (القسم 3) + تسجيل كل حاجة
- [ ] `metrics.py`: إجمالي المسافة، الوقت، البنزين، نسبة التسليم، التأخير، زمن الحساب
- [ ] `visualization.py`: خريطة المدينة (بلوكات بـ 4 مباني + شوارع واسعة) + Routes ملوّنة لكل عربية + (اختياري) أنيميشن بـ matplotlib
- [ ] `experiments/compare.py`: تشغيل ACO vs Nearest Neighbor vs Random على عدة Seeds وأحجام (10/20/30 عميل) + جداول ورسومات
- [ ] سيناريوهات: مرور عادي، مرور مزدحم، حادثة في نص التوصيل
- **Definition of Done:** أمر واحد يطلّع الجداول والرسومات اللي تتحط في التقرير.

### 👤 عضو 5 — الجودة والتقرير والتسليم
- [ ] `tests/` بـ pytest: البيئة، ACO (الـ Route صحيح وبيبدأ/بينتهي في الـ Depot)، السعة، الـ Dispatcher، الـ Replanning
- [ ] مراجعة الكود (PRs) وتوحيد الأسلوب والـ docstrings
- [ ] تحديث ملف الـ Word: جدول Team Members (5 أسماء/IDs) + إضافة قسم الـ Implementation
- [ ] التقرير: PEAS/ODESDA/Agent Type + المعمارية + شرح ACO + النتايج والمقارنات + القيود والتحسينات المستقبلية
- [ ] Slides + سيناريو Demo (3–5 دقايق) + تجربة التشغيل من الصفر على جهاز نضيف
- **Definition of Done:** Repo نضيف، `README` فيه خطوات التشغيل، التقرير والـ Slides جاهزين.

---

## 7) الـ Roadmap (مراحل)

| المرحلة | الشغل | المسؤول |
|---|---|---|
| **0 — Setup** | Repo + هيكل + Models + Config | عضو 1 |
| **1 — البيئة** | CityEnvironment + Partial Observability + Agent المجرّد | عضو 1 |
| **2 — بالتوازي** | ACO + Baselines (عضو 2) · Utility + DeliveryAgent (عضو 3) · Simulation + Metrics شكل أولي (عضو 4) | 2 / 3 / 4 |
| **3 — Multi-Agent** | Dispatcher + Messaging + Replanning | عضو 3 |
| **4 — التجارب** | Visualization + مقارنات + سيناريوهات | عضو 4 |
| **5 — الجودة** | Tests + إصلاح Bugs + مراجعة | عضو 5 + الكل |
| **6 — التسليم** | التقرير + Slides + Demo + نسخة نهائية | عضو 5 + الكل |

---

## 8) طريقة الشغل على GitHub

1. عضو 1 يرفع الأساس على `main`.
2. كل عضو يعمل: `git clone` ثم `git checkout -b member2-aco` (اسم الفرع باسم الجزء).
3. يشتغل في **ملفاته بس** (القسم 6) علشان نتجنب الـ Conflicts.
4. `git pull origin main` قبل الرفع، وبعدين Push + Pull Request، وعضو 5 يراجع قبل الدمج.
5. رسايل الـ commit واضحة، مثال: `aco: add pheromone update`.
6. أي تغيير في الـ Contracts (القسم 5) يتبلّغ للجروب قبل ما يتعمل.
7. قبل الدمج، كل عضو يحدّث **القسم 0** في `ROADMAP.md` (الحالة + الـ API الحقيقي لجزئه).

**تشغيل المشروع:**
```bash
python -m venv venv
venv\Scripts\activate          # ويندوز  |  على ماك/لينكس: source venv/bin/activate
python -m pip install -r requirements.txt
python check_setup.py          # فحص الجهاز
python main.py
python -m pytest
```

---

## 9) المقاييس والتجارب

- **المقاييس:** إجمالي المسافة، إجمالي الوقت، البنزين (مسافة × معدل × تأثير المرور)، نسبة الأوردرات اللي وصلت، عدد التأخيرات، مخالفات السعة (لازم = 0)، زمن حساب الخطة.
- **المقارنة:** ACO vs Nearest Neighbor vs Random، على 10 Seeds على الأقل لكل حجم، والنتايج بمتوسط ± انحراف معياري.
- **السيناريوهات:** مرور عادي / مزدحم / حادثة أثناء التوصيل / (اختياري) عربية تتعطل.

---

## 10) Checklist التسليم النهائي

- [ ] الكود شغال بأمر واحد (`python main.py`) من غير أخطاء
- [ ] الـ Agent فعلًا Utility-Based (الـ Utility ظاهرة في الكود والقرارات)
- [ ] ACO مطبّق ومقارَن بـ Baselines بأرقام ورسومات
- [ ] Partial Observability + Stochastic + Dynamic مطبّقين فعلًا (مش بس مكتوبين في الجدول)
- [ ] Multi-Agent communication شغال
- [ ] Tests بتعدّي
- [ ] ملف الـ Word محدّث بأسماء الـ 5 + التقرير النهائي
- [ ] Slides + Demo جاهزين
- [ ] README فيه خطوات التشغيل ولقطات من النتايج

---

## 11) تحسينات اختيارية (لو في وقت)

- Time Windows لكل أوردر (deadline) مع عقوبة التأخير
- أوردرات جديدة بتوصل أثناء التشغيل (Dynamic orders)
- واجهة Streamlit أو أنيميشن للخريطة
- مقارنة ACO بخوارزمية تانية (Genetic Algorithm أو 2-opt)

## Section 0 addendum - MEMBER 4 DONE (simulation engine)

Status: members 1-4 are done (88 tests pass). Member 5 is next. This addendum is the real API of member 4's code.

### src/scenarios.py
- Event(tick: int, kind: str, payload: dict = {}) and Scenario(name: str, config_overrides: dict = {}, events: list[Event] = []).
- SCENARIO_NAMES = ["normal", "heavy_traffic", "breakdown", "rush_orders", "large_city"]; get_scenario(name) -> Scenario (fresh copy each call, ValueError on unknown name).
- Event kinds: breakdown {"vehicle": "V1"} | new_orders {"count": n, "demand_min"?, "demand_max"?} | jam {"count": n, "duration"?}.
- normal: no change. heavy_traffic: jam_probability=0.3. breakdown: V1 breaks at tick 30. rush_orders: num_customers=10 plus 5 waves of 3 new orders at ticks 10/20/30/40/50 (25 orders total). large_city: block_cols=12, block_rows=8, num_customers=50, num_vehicles=5.

### src/simulation.py
- VehicleSnap(x, y, status, load, route, next_stop); Snapshot(t, vehicles: dict[str, VehicleSnap], jammed_edges: list, delivered: int, pending: int).
- SimResult(config, planner, scenario, metrics, history, events, raw={}) with .to_dict() -> dict (JSON-serializable). `raw` is an ADDED field (default {}) holding the raw counters compute_metrics reads.
- PLANNERS = ("aco", "nn", "random").
- Simulation(config: Config | None = None, planner: str = "aco", scenario: Scenario | None = None, record: bool = True).run() -> SimResult. scenario.config_overrides are applied to the Config inside Simulation. record=False gives history == [] (faster for big experiments).
- Tick order: env.step(t) -> scheduled events -> dispatcher.step -> agent.step for every vehicle -> record Snapshot. Stops when every order is DELIVERED/FAILED, all vehicles are idle or broken and no events are pending, or at cfg.max_ticks.
- result.events: list of dicts with "t" and "kind": breakdown | new_orders | jam | delivered (n) | replan (vehicle, reason).
- result.raw keys: ticks, finished, total_orders, delivered, failed, makespan_ticks, capacity_violations, messages_sent, bus, weights, agents (agent.stats() per vehicle), dispatcher.

### src/metrics.py
- compute_metrics(result: SimResult) -> dict; METRIC_KEYS (13 keys in order): delivered, failed, delivery_rate, total_distance_km, total_time_s, makespan_ticks, fuel_l, late, capacity_violations, replans, messages_sent, cpu_s, utility_total. Called automatically at the end of Simulation.run(); the result is in result.metrics.

### main.py (fully replaced by member 4)
- python main.py [--scenario S] [--planner aco|nn|random] [--seed N] [--customers N] [--vehicles N] [--save out.json]; prints the metrics table.
- The old --no-show option was removed (the README still mentions it: member 5 must update the README). There is no --animate yet (member 5 adds it).

### Design decisions
10. Planner switch (aco/nn/random) happens in Simulation via make_fleet(planner_factory=...), without editing src/agents/*. aco = default fleet (two ACO planners, Utility picks the better); nn and random = one FunctionPlanner per vehicle (random seed = cfg.seed + 101*k).
11. Events are applied inside Simulation only (environment.py untouched): new orders are appended to env.orders and env.locations with location_id == order.id == list index; jam sets jam_until and updates traffic immediately; event randomness uses random.Random(cfg.seed + 7919), separate from env.rng.
12. cpu_s is NOT deterministic (real time). Any "same seed = same result" comparison must exclude it.
13. The Dispatcher gives new orders only to vehicles idle at the Depot, so a new order may wait until a vehicle returns (member 3 behavior, unchanged).

## Section 0 addendum - MEMBER 5 DONE (analysis, visualization, quality)

Status: members 1-5 are done (118 tests pass, CI green). Real API of member 5's code:

### src/visualization.py (additions only; draw_city and show are unchanged)
- animate(result, save_path=None, interval_ms=100, *, show_window=True, max_frames=300) -> FuncAnimation. Needs a result recorded with record=True. save_path (.gif, uses pillow) saves instead of opening a window; show_window=False only builds the animation (used by tests).
- plot_dashboard(result, ax=None): map of the routes actually driven + metrics panel. ax=None returns the Figure; with ax it draws only the metrics panel and returns that ax. Works even when result.history is empty.
- plot_comparison(rows, metric, path=None, title=None) -> Figure: grouped bars (scenario x planner), mean +/- std over the rows. With path it saves the PNG and closes the figure.

### experiments/
- compare.py: run_one(scenario, planner, seed, customers=None) -> row; run_grid(scenarios, planners, seeds, customers, workers=1, verbose=False) -> list[dict] (row = scenario, planner, seed, customers + the 13 metrics); save_csv(rows, path); summarize(rows) -> list[dict] (<metric>_mean / <metric>_std per scenario, planner, customers, plus n); write_summary_md(summary, path, title).
  CLI: python -m experiments.compare [--quick] [--seeds N] [--customers ...] [--scenarios ...] [--planners ...] [--workers N] [--chart-customers N]. Outputs: results/compare.csv, results/summary.md, docs/images/compare_<metric>.png (quick runs add a _quick suffix).
- scalability.py: python -m experiments.scalability [--quick] [--seeds N]. Customers sweep (10..80, fleet grows) and city-size sweep; results/scalability.csv + docs/images/scalability.png. Runs sequentially on purpose (wall-clock times).
- profile_sim.py: python -m experiments.profile_sim [--quick]. cProfile report in results/profile.txt.

### main.py
- Added --animate (opens the animation window; records history automatically).

### Changes made outside member 5's own files (applied by the project leader, all tests pass)
- src/simulation.py: "new_orders" events now also carry "locations": [[location_id, x, y], ...] (animation needs where new customers appear). No randomness changed.
- src/planning/aco.py: new ACOPlanner._construct_all(weights) builds all ants of an iteration at once (vectorised); _run uses it. _construct is kept. Same algorithm, but the random stream differs, so the same seed gives different routes than before this change.
- src/environment.py: street midpoints are precomputed at the end of __init__ (_obs_keys, _obs_data, _obs_mx, _obs_my) and observe_xy uses them. Results are identical.

### Design decisions
14. Profiling finding: with ACO, ACOPlanner.plan is ~86% of a 50-customer run (numpy call overhead on tiny arrays); shortest-path code is ~1.5%. So path caching in environment.py would not help; vectorising the ants did.
15. Experiment grids use record=False (no history) and are deterministic per seed; cpu_s is the only non-deterministic metric.
16. CI: .github/workflows/tests.yml runs pytest on every push and pull request (Python 3.11, MPLBACKEND=Agg).