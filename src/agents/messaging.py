"""
messaging.py
MessageBus: قناة الرسايل بين الـ Agents (العربيات + الـ Dispatcher).

  - كل Agent بيتسجّل بـ register(agent)، والرسالة بتتحط في agent.inbox مباشرة.
  - receiver = اسم Agent معيّن، أو "ALL" (Broadcast لكل الناس ما عدا المرسل).
  - أنواع الرسايل (من models.py): TRAFFIC_UPDATE / ORDER_REASSIGN / STATUS.
  - الـ payload بيتشارك بين المستقبلين (نفس الـ dict) فالمستقبل يقراه بس ومايعدّلوش.
"""
from typing import Optional

from src.models import Message, ORDER_REASSIGN, STATUS, TRAFFIC_UPDATE

DISPATCHER_ID = "DISPATCHER"      # اسم الـ Dispatcher على الـ Bus
BROADCAST = "ALL"                 # receiver لكل الـ Agents


class MessageBus:
    def __init__(self, keep_history: bool = True):
        self._agents: dict[str, object] = {}
        self.keep_history = keep_history
        self.history: list[Message] = []          # كل الرسايل اللي اتبعتت (لو keep_history)
        self.sent = 0                             # عدد الرسايل المبعوتة
        self.delivered = 0                        # عدد التسليمات (Broadcast = أكتر من تسليم)
        self.dropped = 0                          # رسايل لمستقبل مش موجود
        self.by_type: dict[str, int] = {TRAFFIC_UPDATE: 0, ORDER_REASSIGN: 0, STATUS: 0}

    # ---------------------------------------------------------------- التسجيل
    def register(self, agent) -> None:
        if agent.id in self._agents:
            raise ValueError(f"Agent '{agent.id}' متسجّل قبل كده")
        self._agents[agent.id] = agent

    def register_all(self, agents) -> None:
        for a in agents:
            self.register(a)

    def unregister(self, agent_id: str) -> None:
        self._agents.pop(agent_id, None)

    @property
    def agent_ids(self) -> list[str]:
        return list(self._agents)

    # ---------------------------------------------------------------- الإرسال
    def send(self, message: Message) -> int:
        """يوصّل الرسالة. بيرجّع عدد المستقبلين اللي وصلتلهم (0 لو المستقبل مش موجود)."""
        self.sent += 1
        self.by_type[message.type] = self.by_type.get(message.type, 0) + 1
        if self.keep_history:
            self.history.append(message)

        if message.receiver == BROADCAST:
            targets = [a for aid, a in self._agents.items() if aid != message.sender]
        else:
            a = self._agents.get(message.receiver)
            targets = [a] if a is not None else []

        if not targets:
            self.dropped += 1
            return 0
        for a in targets:
            a.inbox.append(message)
        self.delivered += len(targets)
        return len(targets)

    def broadcast(self, sender: str, type: str, payload: Optional[dict] = None) -> int:
        return self.send(Message(sender, BROADCAST, type, payload or {}))

    # ---------------------------------------------------------------- إحصائيات
    def stats(self) -> dict:
        return {"sent": self.sent, "delivered": self.delivered, "dropped": self.dropped,
                **{f"type_{k}": v for k, v in self.by_type.items()}}
