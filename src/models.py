"""
models.py
الكائنات الأساسية للمشروع (dataclasses).
الأسماء والحقول هنا ثابتة (Contract) - أي تغيير لازم يتبلّغ للفريق.
"""
from dataclasses import dataclass, field
from typing import Optional

# نقطة تقاطع على شبكة الشوارع: (عمود, صف)
Node = tuple[int, int]

# ---------- حالات الأوردر ----------
PENDING = "pending"
ASSIGNED = "assigned"
DELIVERED = "delivered"
FAILED = "failed"

# ---------- أنواع الرسائل بين الـ Agents ----------
TRAFFIC_UPDATE = "TRAFFIC_UPDATE"
ORDER_REASSIGN = "ORDER_REASSIGN"
STATUS = "STATUS"


@dataclass
class Building:
    """مبنى سكني واحد جوه بلوك (كل بلوك فيه 4 مباني 2x2)."""
    id: int
    block_id: int
    slot: int                  # 0..3 مكان المبنى داخل البلوك (0=فوق شمال, 1=فوق يمين, 2=تحت شمال, 3=تحت يمين)
    x: float                   # مركز المبنى (متر)
    y: float
    access_node: Node          # أقرب تقاطع بيوصل منه للمبنى


@dataclass
class Location:
    """مكان توصيل: مبنى عليه عميل، أو الـ Depot."""
    id: int
    building_id: int
    x: float
    y: float
    name: str = ""


@dataclass
class Order:
    """أوردر توصيل لعميل."""
    id: int
    location_id: int
    demand: int                        # حمولة الأوردر
    created_at: int = 0                # الـ tick اللي ظهر فيه
    deadline: Optional[int] = None     # آخر tick مقبول للتسليم (اختياري)
    status: str = PENDING
    delivered_at: Optional[int] = None


@dataclass
class Message:
    """رسالة بين الـ Agents."""
    sender: str
    receiver: str                      # اسم Agent أو "ALL"
    type: str                          # TRAFFIC_UPDATE | ORDER_REASSIGN | STATUS
    payload: dict = field(default_factory=dict)