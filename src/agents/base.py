"""
base.py
الـ Agent المجرّد: كل Agent في المشروع بيمشي على دورة perceive -> decide -> act.
"""
from abc import ABC, abstractmethod
from typing import Optional


class Agent(ABC):
    def __init__(self, agent_id: str):
        self.id = agent_id
        self.inbox: list = []          # رسائل واصلة للـ Agent

    @abstractmethod
    def perceive(self, env) -> None:
        """الحسّاسات: يجمع Percepts من البيئة والرسائل."""

    @abstractmethod
    def decide(self) -> None:
        """يقرر الخطة (Route) بناءً على اللي عرفه."""

    @abstractmethod
    def act(self, env, bus: Optional[object] = None) -> None:
        """المنفّذات: يتحرك، يسلّم، يحدّث الحالة، يبعت رسايل."""

    def step(self, env, bus=None) -> None:
        """tick واحد كامل."""
        self.perceive(env)
        self.decide()
        self.act(env, bus)