from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, patch

import httpx
import pytest
import websockets
from fastapi.testclient import TestClient

from app.config import RuntimeConfig
from app.main import create_app
from app.minecraft.paper_ws import PaperWebSocketBridge
from app.minecraft.simulator import SimulatorBridge


def test_rest_stages_analyze_and_chat_fallback() -> None:
    cfg = RuntimeConfig()
    cfg.llm_base_url = "http://127.0.0.1:1/v1"
    cfg.llm_timeout_sec = 3.0
    app = create_app(cfg)

    with TestClient(app) as client:
        h = client.get("/api/health").json()
        assert h["ok"] is True

        stages = client.get("/api/stages").json()["stages"]
        assert len(stages) == 4

        reset = client.post("/api/reset", json={"stage_id": "stage2_obstacle"}).json()
        assert reset["ok"] is True
        assert reset["state"]["agent"]["x"] == 1
        assert reset["state"]["agent"]["z"] == 4

        chat_resp = client.post(
            "/api/chat",
            json={
                "messages": [{"role": "user", "content": "壁にぶつかる原因は？"}],
                "program": {
                    "stage_id": "stage2_obstacle",
                    "has_start_block": True,
                    "total_blocks": 3,
                    "entry_blocks": [
                        {"block_id": "m1", "type": "mc_move_forward"},
                        {"block_id": "m2", "type": "mc_move_forward"},
                        {"block_id": "m3", "type": "mc_move_forward"},
                    ],
                },
                "recent_logs": [],
            },
        ).json()
        assert chat_resp["source"] == "rule_fallback"
        assert "前にブロックがある" in chat_resp["reply"]


def test_chat_local_llm_openai_compatible_mock() -> None:
    cfg = RuntimeConfig()
    cfg.llm_base_url = "http://mock-llm:11434/v1"
    cfg.llm_model = "qwen2.5:7b"
    app = create_app(cfg)

    mock_response = httpx.Response(
        status_code=200,
        json={"choices": [{"message": {"content": "正面の壁を確認してから曲がりましょう！"}}]},
        request=httpx.Request("POST", "http://mock-llm:11434/v1/chat/completions"),
    )

    with patch("app.ai.tutor.httpx.AsyncClient.post", new=AsyncMock(return_value=mock_response)):
        with TestClient(app) as client:
            res = client.post(
                "/api/chat",
                json={
                    "messages": [{"role": "user", "content": "ヒントをください"}],
                    "program": {
                        "stage_id": "stage2_obstacle",
                        "has_start_block": True,
                        "total_blocks": 1,
                        "entry_blocks": [{"block_id": "m1", "type": "mc_move_forward"}],
                    },
                    "recent_logs": [],
                },
            ).json()
            assert res["source"] == "local_llm"
            assert res["reply"] == "正面の壁を確認してから曲がりましょう！"


def test_websocket_execution_highlight_and_condition_logs() -> None:
    cfg = RuntimeConfig()
    cfg.default_step_delay_ms = 10
    app = create_app(cfg)

    with TestClient(app) as client:
        with client.websocket_connect("/ws/session/test-1") as ws:
            # Receive initial world_state, hello, status
            init_types = [ws.receive_json()["type"] for _ in range(3)]
            assert "world_state" in init_types
            assert "hello" in init_types

            ws.send_json({"type": "reset_stage", "stage_id": "stage2_obstacle"})
            while True:
                ev = ws.receive_json()
                if ev["type"] == "status" and ev["run_state"] == "idle":
                    break

            program = {
                "stage_id": "stage2_obstacle",
                "has_start_block": True,
                "total_blocks": 5,
                "entry_blocks": [
                    {"block_id": "m1", "type": "mc_move_forward"},
                    {"block_id": "m2", "type": "mc_move_forward"},
                    {
                        "block_id": "if1",
                        "type": "mc_if_do",
                        "inputs": {
                            "COND": {
                                "block_id": "cond1",
                                "type": "mc_has_block",
                                "fields": {"DIRECTION": "front"},
                            }
                        },
                        "body": [{"block_id": "t1", "type": "mc_turn_left"}],
                    },
                ],
            }
            ws.send_json({"type": "run_program", "program": program, "step_delay_ms": 10})

            events = []
            while True:
                ev = ws.receive_json()
                events.append(ev)
                if ev["type"] == "status" and ev["run_state"] in ("completed", "error", "stopped"):
                    break

            highlights = [e["block_id"] for e in events if e["type"] == "block_highlight" and e["block_id"]]
            assert "m1" in highlights
            assert "cond1" in highlights
            assert "t1" in highlights

            cond_logs = [
                e["entry"]
                for e in events
                if e["type"] == "log" and e["entry"]["category"] == "condition"
            ]
            assert len(cond_logs) >= 1
            assert cond_logs[0]["condition_result"] is True


def test_websocket_step_mode_and_reset() -> None:
    cfg = RuntimeConfig()
    app = create_app(cfg)

    with TestClient(app) as client:
        with client.websocket_connect("/ws/session/test-step") as ws:
            for _ in range(3):
                ws.receive_json()

            ws.send_json({"type": "reset_stage", "stage_id": "stage1_basic"})
            while True:
                ev = ws.receive_json()
                if ev["type"] == "status" and ev["run_state"] == "idle":
                    break

            program = {
                "stage_id": "stage1_basic",
                "has_start_block": True,
                "total_blocks": 2,
                "entry_blocks": [
                    {"block_id": "s1", "type": "mc_move_forward"},
                    {"block_id": "s2", "type": "mc_move_forward"},
                ],
            }
            ws.send_json({"type": "run_program", "program": program, "step_mode": True})

            # Should pause immediately before s1
            saw_paused = False
            while not saw_paused:
                ev = ws.receive_json()
                if ev["type"] == "status" and ev["run_state"] == "paused":
                    saw_paused = True
            assert saw_paused

            # Advance 1 step
            ws.send_json({"type": "step_next"})
            saw_s1 = False
            while True:
                ev = ws.receive_json()
                if ev["type"] == "log" and ev["entry"]["block_id"] == "s1":
                    saw_s1 = True
                if saw_s1 and ev["type"] == "status" and ev["run_state"] == "paused":
                    break
            assert saw_s1

            # Reset interrupts execution and returns to start (1,1,6)
            ws.send_json({"type": "reset_stage", "stage_id": "stage1_basic"})
            reset_state = None
            while True:
                ev = ws.receive_json()
                if ev["type"] == "world_state":
                    reset_state = ev["state"]
                if ev["type"] == "status" and ev["run_state"] == "idle":
                    break
            assert reset_state is not None
            assert (reset_state["agent"]["x"], reset_state["agent"]["z"]) == (1, 6)


@pytest.mark.asyncio
async def test_paper_websocket_bridge_round_trip() -> None:
    sim = SimulatorBridge("stage1_basic")

    async def mock_paper_handler(websocket):
        async for raw in websocket:
            req = json.loads(raw)
            res = await sim.execute_action(req["action"], req.get("params"))
            payload = res.model_dump()
            payload["request_id"] = req["request_id"]
            await websocket.send(json.dumps(payload, ensure_ascii=False))

    async with websockets.serve(mock_paper_handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        bridge = PaperWebSocketBridge(f"ws://127.0.0.1:{port}", timeout_sec=3.0)
        try:
            r1 = await bridge.execute_action("reset_stage", {"stage_id": "stage1_basic"})
            assert r1.outcome == "reset"
            r2 = await bridge.execute_action("move_forward")
            assert r2.outcome == "moved"
            assert (r2.agent.x, r2.agent.z) == (1, 5)
        finally:
            await bridge.disconnect()
