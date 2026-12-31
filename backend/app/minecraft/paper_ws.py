from __future__ import annotations

import asyncio
import json
import uuid

import websockets
from websockets.asyncio.client import ClientConnection

from app.minecraft.base import MinecraftBridge
from app.models.world_models import StepResult


class PaperConnectionError(RuntimeError):
    """Raised when the FastAPI relay cannot reach the PaperMC WebSocket bridge."""


class PaperWebSocketBridge(MinecraftBridge):
    """Async WebSocket client communicating with the PaperMC McBlocklyBridge plugin."""

    mode = "papermc"

    def __init__(self, ws_url: str, timeout_sec: float = 5.0) -> None:
        self._ws_url = ws_url
        self._timeout_sec = timeout_sec
        self._ws: ClientConnection | None = None
        self._lock = asyncio.Lock()

    @property
    def ws_url(self) -> str:
        return self._ws_url

    def update_target(self, ws_url: str, timeout_sec: float) -> None:
        self._ws_url = ws_url
        self._timeout_sec = timeout_sec

    async def connect(self) -> None:
        if self.is_connected():
            return
        try:
            self._ws = await asyncio.wait_for(
                websockets.connect(self._ws_url),
                timeout=self._timeout_sec,
            )
        except Exception as exc:
            self._ws = None
            raise PaperConnectionError(
                f"PaperMC ({self._ws_url}) へ接続できませんでした: {exc}"
            ) from exc

    async def disconnect(self) -> None:
        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None

    def is_connected(self) -> bool:
        if self._ws is None:
            return False
        state = getattr(self._ws, "state", None)
        if state is not None:
            return getattr(state, "name", "") == "OPEN"
        return not getattr(self._ws, "closed", True)

    async def execute_action(
        self,
        action: str,
        params: dict[str, object] | None = None,
    ) -> StepResult:
        async with self._lock:
            payload = {
                "request_id": f"py-{uuid.uuid4().hex[:10]}",
                "action": action,
                "params": params or {},
            }
            last_error: Exception | None = None
            for attempt in range(2):
                try:
                    await self.connect()
                    assert self._ws is not None
                    await self._ws.send(json.dumps(payload, ensure_ascii=False))
                    while True:
                        raw = await asyncio.wait_for(
                            self._ws.recv(),
                            timeout=self._timeout_sec,
                        )
                        data = json.loads(raw)
                        if data.get("request_id") == payload["request_id"]:
                            if not data.get("ok", False):
                                raise PaperConnectionError(
                                    data.get("message") or data.get("error") or "PaperMCエラー"
                                )
                            return StepResult.model_validate(data)
                except PaperConnectionError:
                    raise
                except Exception as exc:
                    last_error = exc
                    await self.disconnect()
                    if attempt == 1:
                        break
            raise PaperConnectionError(
                f"PaperMC ({self._ws_url}) との通信に失敗しました: {last_error}"
            )
