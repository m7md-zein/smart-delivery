"""
config.py
كل إعدادات المشروع في مكان واحد.
الوحدات: المسافة بالمتر، الزمن بالثواني، البنزين باللتر.
"""
from dataclasses import dataclass, field


@dataclass
class Config:
    # ---------- عام ----------
    seed: int = 42                      # علشان النتايج تتكرر بنفس الشكل

    # ---------- المدينة (بلوكات + شوارع) ----------
    block_cols: int = 6                 # عدد البلوكات أفقيًا
    block_rows: int = 4                 # عدد البلوكات رأسيًا
    buildings_per_block: int = 4        # كل بلوك فيه 4 مباني (2x2)
    building_size: float = 50.0         # ضلع المبنى (متر)
    street_width: float = 60.0          # عرض الشارع (متر) - أوسع من المبنى
    lanes: int = 2                      # عدد حارات الشارع

    # ---------- الأوردرات والعملاء ----------
    num_customers: int = 20             # عدد العملاء (على مباني)
    demand_min: int = 1                 # أقل حمولة للأوردر
    demand_max: int = 5                 # أكبر حمولة للأوردر

    # ---------- العربيات ----------
    num_vehicles: int = 3
    vehicle_capacity: int = 25          # أقصى حمولة للعربية
    speed_mps: float = 8.0              # السرعة الأساسية (متر/ثانية)
    fuel_l_per_km: float = 0.12         # استهلاك البنزين
    tick_seconds: float = 5.0           # كل tick بيمثل كام ثانية

    # ---------- المرور (Stochastic) ----------
    traffic_noise_std: float = 0.05     # تذبذب عشوائي بسيط في كل tick
    jam_probability: float = 0.02       # احتمال حدوث زحمة جديدة في كل tick
    jam_factor: float = 3.0             # الزحمة بتضاعف الزمن كام مرة
    jam_duration: int = 15              # مدة الزحمة (ticks)
    traffic_max: float = 5.0            # أقصى عامل مرور

    # ---------- الحسّاسات (Partial Observability) ----------
    sensor_radius: float = 300.0        # الـ Agent بيشوف المرور في نطاق (متر)

    # ---------- دالة الـ Utility ----------
    reward_per_delivery: float = 100.0
    w_distance: float = 1.0             # وزن المسافة (لكل كم)
    w_time: float = 2.0                 # وزن الزمن (لكل دقيقة)
    w_fuel: float = 3.0                 # وزن البنزين (لكل لتر)
    w_late: float = 10.0                # عقوبة التأخير

    # ---------- ACO ----------
    aco_ants: int = 20
    aco_iterations: int = 50
    aco_alpha: float = 1.0              # أهمية الفيرمون
    aco_beta: float = 3.0               # أهمية المسافة (heuristic)
    aco_rho: float = 0.5                # معدل التبخر
    aco_q: float = 100.0

    # ---------- المحاكاة ----------
    max_ticks: int = 500
    replan_threshold: float = 0.3       # لو المرور المعروف اتغير أكتر من كده -> Replan

    # ---------- قيم محسوبة ----------
    @property
    def block_size(self) -> float:
        """ضلع البلوك = مبنيين جنب بعض (2x2)."""
        return 2 * self.building_size

    @property
    def pitch(self) -> float:
        """المسافة بين بداية بلوك وبداية اللي بعده = بلوك + شارع."""
        return self.block_size + self.street_width

    @property
    def utility_weights(self) -> dict:
        return {
            "reward": self.reward_per_delivery,
            "w_d": self.w_distance,
            "w_t": self.w_time,
            "w_f": self.w_fuel,
            "w_late": self.w_late,
        }


DEFAULT_CONFIG = Config()