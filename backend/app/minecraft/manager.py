from __future__ import annotations

from app.config import RuntimeConfig
from app.minecraft.base import MinecraftBridge
from app.minecraft.paper_ws import PaperWebSocketBridge
from app.minecraft.simulator import SimulatorBridge
from app.models.world_models import StepResult


class BridgeManager:
    """Routes commands to either the built-in SimulatorBridge or PaperWebSocketBridge."""

    def __init__(self, config: RuntimeConfig) -> None:
        self._config = config
        self._simulator = SimulatorBridge("stage1_basic")
        self._paper = PaperWebSocketBridge(
            ws_url=config.minecraft_ws_url,
            timeout_sec=config.minecraft_timeout_sec,
        )
        self._last_state: StepResult | None = None
        self._last_error: str | None = None

    @property
    def active_bridge(self) -> MinecraftBridge:
        if self._config.minecraft_mode == "papermc":
            return self._paper
        return self._simulator

    @property
    def last_state(self) -> StepResult | None:
        return self._last_state

    @property
    def last_error(self) -> str | None:
        return self._last_error

    async def apply_config(self) -> None:
        await self._paper.disconnect()
        self._paper.update_target(
            ws_url=self._config.minecraft_ws_url,
            timeout_sec=self._config.minecraft_timeout_sec,
        )
        self._last_error = None

    def connection_status(self) -> dict[str, object]:
        bridge = self.active_bridge
        return {
            "mode": self._config.minecraft_mode,
            "connected": bridge.is_connected(),
            "ws_url": self._config.minecraft_ws_url,
            "error": self._last_error,
        }

    async def execute_action(
        self,
        action: str,
        params: dict[str, object] | None = None,
    ) -> StepResult:
        try:
            result = await self.active_bridge.execute_action(action, params)
            self._last_state = result
            self._last_error = None
            return result
        except Exception as exc:
            self._last_error = str(exc)
            raise

    async def shutdown(self) -> None:
        await self._paper.disconnect()
        await self._simulator.disconnect()
