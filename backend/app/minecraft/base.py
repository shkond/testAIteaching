from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.world_models import StepResult


class MinecraftBridge(ABC):
    mode: str

    @abstractmethod
    async def connect(self) -> None:
        ...

    @abstractmethod
    async def disconnect(self) -> None:
        ...

    @abstractmethod
    def is_connected(self) -> bool:
        ...

    @abstractmethod
    async def execute_action(
        self,
        action: str,
        params: dict[str, object] | None = None,
    ) -> StepResult:
        ...
