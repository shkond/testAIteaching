from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.ai.tutor import generate_tutor_reply, test_llm_connection
from app.config import (
    LLMSettingsUpdate,
    MinecraftSettingsUpdate,
    RuntimeConfig,
)
from app.engine.interpreter import DebugSessionRunner
from app.engine.rule_engine import analyze_program
from app.minecraft.manager import BridgeManager
from app.minecraft.stages import list_stages
from app.models.ast_models import AnalyzeRequest, ChatRequest, ProgramAST


class ResetRequest(BaseModel):
    stage_id: str = "stage1_basic"


def create_app(runtime_config: RuntimeConfig | None = None) -> FastAPI:
    config = runtime_config or RuntimeConfig()
    bridge_manager = BridgeManager(config)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # Ensure initial simulator state is populated
        try:
            await bridge_manager.execute_action("get_state")
        except Exception:
            pass
        yield
        await bridge_manager.shutdown()

    app = FastAPI(
        title="CraftDebug Studio API",
        description="Minecraft (PaperMC) × Blockly デバッグ・AI指導中継サーバー",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.config = config
    app.state.bridge_manager = bridge_manager

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    async def health() -> dict[str, object]:
        return {
            "ok": True,
            "minecraft": bridge_manager.connection_status(),
            "llm_base_url": config.llm_base_url,
            "llm_model": config.llm_model,
        }

    @app.get("/api/stages")
    async def get_stages() -> dict[str, object]:
        return {"stages": [s.model_dump() for s in list_stages()]}

    @app.get("/api/state")
    async def get_state() -> dict[str, object]:
        try:
            state = await bridge_manager.execute_action("get_state")
            return {
                "ok": True,
                "state": state.model_dump(),
                "connection": bridge_manager.connection_status(),
            }
        except Exception as exc:
            return {
                "ok": False,
                "state": bridge_manager.last_state.model_dump() if bridge_manager.last_state else None,
                "connection": bridge_manager.connection_status(),
                "error": str(exc),
            }

    @app.post("/api/reset")
    async def reset_stage(payload: ResetRequest) -> dict[str, object]:
        try:
            state = await bridge_manager.execute_action(
                "reset_stage",
                {"stage_id": payload.stage_id},
            )
            return {
                "ok": True,
                "state": state.model_dump(),
                "connection": bridge_manager.connection_status(),
            }
        except Exception as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/api/analyze")
    async def analyze(payload: AnalyzeRequest) -> dict[str, object]:
        result = analyze_program(
            payload.program,
            payload.recent_logs,
            payload.world_state or bridge_manager.last_state,
        )
        return result.model_dump()

    @app.post("/api/chat")
    async def chat(payload: ChatRequest) -> dict[str, object]:
        response = await generate_tutor_reply(payload, config)
        return response.model_dump()

    @app.get("/api/settings")
    async def get_settings() -> dict[str, object]:
        return {
            "settings": config.to_public_dict(),
            "connection": bridge_manager.connection_status(),
        }

    @app.put("/api/settings/minecraft")
    async def update_minecraft_settings(payload: MinecraftSettingsUpdate) -> dict[str, object]:
        config.update_minecraft(payload)
        await bridge_manager.apply_config()
        state_dump: dict[str, object] | None = None
        connect_error: str | None = None
        try:
            state = await bridge_manager.execute_action("get_state")
            state_dump = state.model_dump()
        except Exception as exc:
            connect_error = str(exc)
        return {
            "ok": connect_error is None,
            "settings": config.to_public_dict(),
            "connection": bridge_manager.connection_status(),
            "state": state_dump,
            "error": connect_error,
        }

    @app.put("/api/settings/llm")
    async def update_llm_settings(payload: LLMSettingsUpdate) -> dict[str, object]:
        config.update_llm(payload)
        return {
            "ok": True,
            "settings": config.to_public_dict(),
        }

    @app.post("/api/settings/llm/test")
    async def llm_test() -> dict[str, object]:
        return await test_llm_connection(config)

    @app.websocket("/ws/session/{session_id}")
    async def debug_session(websocket: WebSocket, session_id: str) -> None:
        await websocket.accept()

        async def emit(event: dict[str, Any]) -> None:
            try:
                await websocket.send_text(json.dumps(event, ensure_ascii=False))
            except Exception:
                pass

        runner = DebugSessionRunner(
            bridge_manager=bridge_manager,
            emit=emit,
            step_delay_ms=config.default_step_delay_ms,
            max_steps_per_run=config.max_steps_per_run,
        )

        # Send initial state snapshot & connection metadata
        try:
            initial_state = await bridge_manager.execute_action("get_state")
            await emit({"type": "world_state", "state": initial_state.model_dump()})
        except Exception as exc:
            await emit(
                {
                    "type": "log",
                    "entry": {
                        "step": 0,
                        "timestamp": "",
                        "block_id": None,
                        "block_label": "接続",
                        "category": "warning",
                        "message": f"接続待機中: {exc}",
                        "outcome": "connection_warning",
                        "condition_result": None,
                        "details": {},
                    },
                }
            )
        await emit(
            {
                "type": "hello",
                "session_id": session_id,
                "step_delay_ms": runner.step_delay_ms,
                "connection": bridge_manager.connection_status(),
            }
        )
        await emit({"type": "status", "run_state": "idle", "step_mode": False})

        try:
            while True:
                raw = await websocket.receive_text()
                msg = json.loads(raw)
                msg_type = str(msg.get("type", "")).strip()

                if msg_type == "run_program":
                    program = ProgramAST.model_validate(msg.get("program", {}))
                    delay_ms = msg.get("step_delay_ms")
                    if delay_ms is not None:
                        runner.set_delay_ms(int(delay_ms))
                    step_mode = bool(msg.get("step_mode", False))
                    await runner.start(program, step_mode=step_mode)

                elif msg_type == "pause":
                    await runner.pause()

                elif msg_type == "resume":
                    await runner.resume()

                elif msg_type == "step_next":
                    if runner.is_running:
                        await runner.step_next()
                    elif "program" in msg:
                        program = ProgramAST.model_validate(msg.get("program", {}))
                        await runner.start(program, step_mode=True)
                        await runner.step_next()

                elif msg_type == "stop":
                    await runner.stop()

                elif msg_type == "set_delay":
                    delay_ms = int(msg.get("step_delay_ms", config.default_step_delay_ms))
                    runner.set_delay_ms(delay_ms)
                    await emit({"type": "delay_updated", "step_delay_ms": runner.step_delay_ms})

                elif msg_type == "reset_stage":
                    stage_id = str(msg.get("stage_id", "stage1_basic"))
                    await runner.stop(silent=True)
                    await emit({"type": "block_highlight", "block_id": None})
                    try:
                        state = await bridge_manager.execute_action(
                            "reset_stage",
                            {"stage_id": stage_id},
                        )
                        await emit({"type": "world_state", "state": state.model_dump()})
                        await emit(
                            {
                                "type": "log",
                                "entry": {
                                    "step": 0,
                                    "timestamp": "",
                                    "block_id": None,
                                    "block_label": "リセット",
                                    "category": "system",
                                    "message": state.message,
                                    "outcome": "reset",
                                    "condition_result": None,
                                    "details": {},
                                },
                            }
                        )
                        await emit({"type": "status", "run_state": "idle", "step_mode": False})
                    except Exception as exc:
                        await emit(
                            {
                                "type": "log",
                                "entry": {
                                    "step": 0,
                                    "timestamp": "",
                                    "block_id": None,
                                    "block_label": "リセット",
                                    "category": "error",
                                    "message": f"リセットに失敗しました: {exc}",
                                    "outcome": "error",
                                    "condition_result": None,
                                    "details": {},
                                },
                            }
                        )
                        await emit({"type": "status", "run_state": "error", "step_mode": False})

                elif msg_type == "get_state":
                    try:
                        state = await bridge_manager.execute_action("get_state")
                        await emit({"type": "world_state", "state": state.model_dump()})
                        await emit({"type": "connection", "connection": bridge_manager.connection_status()})
                    except Exception as exc:
                        await emit({"type": "connection", "connection": bridge_manager.connection_status(), "error": str(exc)})

        except WebSocketDisconnect:
            await runner.stop(silent=True)
        except Exception:
            await runner.stop(silent=True)

    return app


app = create_app()
