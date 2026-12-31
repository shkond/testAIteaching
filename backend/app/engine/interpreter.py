from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone

from app.engine.rule_engine import DIR_LABELS, analyze_program, block_label_ja
from app.minecraft.manager import BridgeManager
from app.minecraft.stages import block_info
from app.models.ast_models import BlockNode, ProgramAST
from app.models.world_models import ExecutionLogEntry, StepResult

EventEmitter = Callable[[dict[str, object]], Awaitable[None]]


class StopExecution(Exception):
    """Internal control-flow signal for immediate stop/reset cancellation."""


class StepLimitReached(Exception):
    """Internal signal when execution exceeds max_steps_per_run."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DebugSessionRunner:
    """Executes a Blockly ProgramAST step-by-step with 0.5s automatic waits, highlighting, and live narration."""

    def __init__(
        self,
        bridge_manager: BridgeManager,
        emit: EventEmitter,
        step_delay_ms: int = 500,
        max_steps_per_run: int = 100,
    ) -> None:
        self._bridge = bridge_manager
        self._emit = emit
        self._step_delay_ms = max(0, min(5000, step_delay_ms))
        self._max_steps = max(10, min(500, max_steps_per_run))

        self._stop_event = asyncio.Event()
        self._resume_event = asyncio.Event()
        self._resume_event.set()
        self._step_mode = False
        self._step_number = 0
        self._logs: list[ExecutionLogEntry] = []
        self._running = False
        self._paused = False
        self._active_task: asyncio.Task[None] | None = None
        self._last_program: ProgramAST | None = None

    @property
    def step_delay_ms(self) -> int:
        return self._step_delay_ms

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def logs(self) -> list[ExecutionLogEntry]:
        return list(self._logs)

    def set_delay_ms(self, delay_ms: int) -> None:
        self._step_delay_ms = max(0, min(5000, int(delay_ms)))

    async def start(self, program: ProgramAST, step_mode: bool = False) -> None:
        await self.stop(silent=True)
        self._stop_event.clear()
        self._step_mode = step_mode
        self._paused = step_mode
        if step_mode:
            self._resume_event.clear()
        else:
            self._resume_event.set()
        self._step_number = 0
        self._logs = []
        self._last_program = program
        self._running = True
        self._active_task = asyncio.create_task(self._run_program(program))

    async def pause(self) -> None:
        if self._running:
            self._paused = True
            self._resume_event.clear()
            await self._emit({"type": "status", "run_state": "paused", "step_mode": self._step_mode})

    async def resume(self) -> None:
        if self._running:
            self._step_mode = False
            self._paused = False
            self._resume_event.set()
            await self._emit({"type": "status", "run_state": "running", "step_mode": False})

    async def step_next(self) -> None:
        if self._running:
            self._step_mode = True
            self._paused = False
            self._resume_event.set()

    async def stop(self, silent: bool = False) -> None:
        self._stop_event.set()
        self._resume_event.set()
        task = self._active_task
        if task is not None and not task.done():
            try:
                await asyncio.wait_for(task, timeout=2.0)
            except asyncio.TimeoutError:
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass
        self._active_task = None
        self._running = False
        self._paused = False
        if not silent:
            await self._emit({"type": "block_highlight", "block_id": None})
            await self._emit({"type": "status", "run_state": "stopped", "step_mode": False})

    async def _check_gate(self) -> None:
        if self._stop_event.is_set():
            raise StopExecution()
        if not self._resume_event.is_set():
            await self._emit({"type": "status", "run_state": "paused", "step_mode": self._step_mode})
            while not self._resume_event.is_set():
                if self._stop_event.is_set():
                    raise StopExecution()
                try:
                    await asyncio.wait_for(self._resume_event.wait(), timeout=0.1)
                except asyncio.TimeoutError:
                    continue
            if self._stop_event.is_set():
                raise StopExecution()
            await self._emit({"type": "status", "run_state": "running", "step_mode": self._step_mode})

    async def _after_step_wait(self) -> None:
        if self._stop_event.is_set():
            raise StopExecution()
        if self._step_mode:
            self._paused = True
            self._resume_event.clear()
            await self._emit({"type": "status", "run_state": "paused", "step_mode": True})
            return
        delay_sec = self._step_delay_ms / 1000.0
        if delay_sec <= 0:
            return
        try:
            await asyncio.wait_for(self._stop_event.wait(), timeout=delay_sec)
            raise StopExecution()
        except asyncio.TimeoutError:
            return

    def _increment_step(self, block_id: str | None) -> int:
        self._step_number += 1
        if self._step_number > self._max_steps:
            raise StepLimitReached(block_id or "")
        return self._step_number

    async def _emit_log(
        self,
        block_id: str | None,
        block_label: str,
        category: str,
        message: str,
        outcome: str | None = None,
        condition_result: bool | None = None,
        details: dict[str, object] | None = None,
        count_step: bool = True,
    ) -> ExecutionLogEntry:
        step = self._increment_step(block_id) if count_step else self._step_number
        entry = ExecutionLogEntry(
            step=step,
            timestamp=_now_iso(),
            block_id=block_id,
            block_label=block_label,
            category=category,  # type: ignore[arg-type]
            message=message,
            outcome=outcome,
            condition_result=condition_result,
            details=details or {},
        )
        self._logs.append(entry)
        await self._emit({"type": "log", "entry": entry.model_dump()})
        return entry

    async def _run_program(self, program: ProgramAST) -> None:
        final_state = "completed"
        last_world: StepResult | None = None
        try:
            await self._emit({"type": "status", "run_state": "running", "step_mode": self._step_mode})

            if not program.entry_blocks:
                await self._emit_log(
                    None,
                    "システム",
                    "warning",
                    "「スタートしたとき」につながった実行ブロックがありません。",
                    outcome="empty_program",
                    count_step=False,
                )
                final_state = "completed"
                return

            await self._emit_log(
                None,
                "システム",
                "system",
                f"デバッグ実行を開始しました（1ステップ待機: {self._step_delay_ms / 1000:.1f}秒）",
                outcome="started",
                count_step=False,
            )

            # Fetch fresh initial world state before running actions
            last_world = await self._bridge.execute_action("get_state")
            await self._emit({"type": "world_state", "state": last_world.model_dump()})

            last_world = await self._exec_list(program.entry_blocks, last_world)

            if last_world and last_world.goal_reached:
                await self._emit_log(
                    None,
                    "ゴール",
                    "goal",
                    "おめでとうございます！金のゴールブロックに到達しました！",
                    outcome="goal_reached",
                    count_step=False,
                )
            else:
                await self._emit_log(
                    None,
                    "システム",
                    "system",
                    "すべてのブロックの実行が完了しました。",
                    outcome="completed",
                    count_step=False,
                )
        except StopExecution:
            final_state = "stopped"
            await self._emit_log(
                None,
                "システム",
                "system",
                "実行を停止しました。",
                outcome="stopped",
                count_step=False,
            )
        except StepLimitReached as exc:
            final_state = "error"
            block_id = str(exc) or None
            await self._emit_log(
                block_id,
                "安全装置",
                "error",
                f"最大ステップ数（{self._max_steps}回）に達したため、無限ループ防止のため停止しました。",
                outcome="step_limit_reached",
                count_step=False,
            )
        except Exception as exc:
            final_state = "error"
            await self._emit_log(
                None,
                "通信エラー",
                "error",
                f"実行中にエラーが発生しました: {exc}",
                outcome="error",
                count_step=False,
            )
        finally:
            self._running = False
            self._paused = False
            await self._emit({"type": "block_highlight", "block_id": None})
            analysis = analyze_program(program, self._logs, last_world or self._bridge.last_state)
            await self._emit({"type": "diagnostics", "analysis": analysis.model_dump()})
            await self._emit({"type": "status", "run_state": final_state, "step_mode": False})

    async def _exec_list(
        self,
        nodes: list[BlockNode],
        last_world: StepResult | None,
    ) -> StepResult | None:
        current = last_world
        for node in nodes:
            if self._stop_event.is_set():
                raise StopExecution()
            current = await self._exec_node(node, current)
        return current

    async def _exec_node(
        self,
        node: BlockNode,
        last_world: StepResult | None,
    ) -> StepResult | None:
        await self._check_gate()
        await self._emit({"type": "block_highlight", "block_id": node.block_id})
        t = node.type

        if t in ("mc_move_forward", "mc_move_back", "mc_turn_right", "mc_turn_left", "mc_break_block"):
            action_map = {
                "mc_move_forward": "move_forward",
                "mc_move_back": "move_back",
                "mc_turn_right": "turn_right",
                "mc_turn_left": "turn_left",
                "mc_break_block": "break_block",
            }
            res = await self._bridge.execute_action(action_map[t])
            await self._emit({"type": "world_state", "state": res.model_dump()})
            cat = "action"
            if res.outcome in ("blocked_wall", "blocked_boundary", "blocked_hazard", "blocked_protected"):
                cat = "warning"
            elif res.goal_reached and t in ("mc_move_forward", "mc_move_back"):
                cat = "goal"
            await self._emit_log(
                node.block_id,
                block_label_ja(node),
                cat,
                res.message,
                outcome=res.outcome,
                details={
                    "x": res.agent.x,
                    "y": res.agent.y,
                    "z": res.agent.z,
                    "facing": res.agent.facing.value,
                    "facing_label": res.agent.facing_label,
                },
            )
            await self._after_step_wait()
            return res

        if t == "mc_place_block":
            target = str(node.fields.get("TARGET", "front_floor"))
            material = str(node.fields.get("MATERIAL", "OAK_PLANKS"))
            res = await self._bridge.execute_action(
                "place_block",
                {"target": target, "material": material},
            )
            await self._emit({"type": "world_state", "state": res.model_dump()})
            cat = "action" if res.outcome == "placed" else "warning"
            await self._emit_log(
                node.block_id,
                block_label_ja(node),
                cat,
                res.message,
                outcome=res.outcome,
                details={"target": target, "material": material},
            )
            await self._after_step_wait()
            return res

        if t == "mc_inspect_log":
            direction = str(node.fields.get("DIRECTION", "front"))
            res = await self._bridge.execute_action("inspect")
            await self._emit({"type": "world_state", "state": res.model_dump()})
            target_info = getattr(res.surroundings, direction, res.surroundings.front)
            dir_label = DIR_LABELS.get(direction, "前")
            await self._emit_log(
                node.block_id,
                block_label_ja(node),
                "condition",
                f"🔍 [観察] {dir_label}のブロックは「{target_info.label}」（{target_info.material}）です",
                outcome="inspected",
                condition_result=target_info.material != "AIR",
                details={"direction": direction, "material": target_info.material},
            )
            await self._after_step_wait()
            return res

        if t == "mc_wait":
            secs = float(node.fields.get("SECONDS", 0.5) or 0.5)
            secs = max(0.1, min(5.0, secs))
            await self._emit_log(
                node.block_id,
                block_label_ja(node),
                "action",
                f"{secs:.1f}秒待機します",
                outcome="waited",
            )
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=secs)
                raise StopExecution()
            except asyncio.TimeoutError:
                return last_world

        if t == "mc_repeat_times":
            times = int(float(node.fields.get("TIMES", 3) or 0))
            times = max(0, min(50, times))
            current = last_world
            for idx in range(1, times + 1):
                await self._check_gate()
                await self._emit({"type": "block_highlight", "block_id": node.block_id})
                await self._emit_log(
                    node.block_id,
                    block_label_ja(node),
                    "system",
                    f"くり返し {idx} / {times} 回目",
                    outcome="loop_iteration",
                    details={"iteration": idx, "total": times},
                )
                await self._after_step_wait()
                current = await self._exec_list(node.body, current)
            return current

        if t in ("mc_if_do", "mc_if_else"):
            cond = node.inputs.get("COND")
            if cond is None:
                await self._emit_log(
                    node.block_id,
                    block_label_ja(node),
                    "warning",
                    "条件ブロックが未接続のため FALSE（いいえ）として扱いました。",
                    outcome="missing_condition",
                    condition_result=False,
                )
                await self._after_step_wait()
                result, current = False, last_world
            else:
                result, current = await self._eval_condition_with_log(cond)

            if result:
                current = await self._exec_list(node.body, current)
            elif t == "mc_if_else":
                current = await self._exec_list(node.else_body, current)
            return current

        if t == "mc_repeat_until":
            cond = node.inputs.get("COND")
            if cond is None:
                await self._emit_log(
                    node.block_id,
                    block_label_ja(node),
                    "warning",
                    "終了条件が未接続のため、このくり返しをスキップしました。",
                    outcome="missing_condition",
                    condition_result=False,
                )
                await self._after_step_wait()
                return last_world
            current = last_world
            while True:
                reached, current = await self._eval_condition_with_log(cond, prefix="終了判定")
                if reached:
                    await self._emit_log(
                        node.block_id,
                        block_label_ja(node),
                        "system",
                        "終了条件が TRUE（はい）になったため、くり返しを終了します。",
                        outcome="loop_exit",
                        condition_result=True,
                    )
                    break
                current = await self._exec_list(node.body, current)
            return current

        await self._emit_log(
            node.block_id,
            t,
            "warning",
            f"未対応のブロックタイプをスキップしました: {t}",
            outcome="skipped",
        )
        return last_world

    async def _eval_condition_with_log(
        self,
        cond: BlockNode,
        prefix: str = "判定",
    ) -> tuple[bool, StepResult]:
        await self._check_gate()
        await self._emit({"type": "block_highlight", "block_id": cond.block_id})
        world = await self._bridge.execute_action("inspect")
        await self._emit({"type": "world_state", "state": world.model_dump()})
        value, reason = self._eval_condition_pure(cond, world)
        bool_ja = "はい (TRUE)" if value else "いいえ (FALSE)"
        await self._emit_log(
            cond.block_id,
            block_label_ja(cond),
            "condition",
            f"🔍 [{prefix}] {reason} → 結果: {bool_ja}",
            outcome="condition_eval",
            condition_result=value,
        )
        await self._after_step_wait()
        return value, world

    def _eval_condition_pure(self, cond: BlockNode, world: StepResult) -> tuple[bool, str]:
        t = cond.type
        if t == "mc_has_block":
            direction = str(cond.fields.get("DIRECTION", "front"))
            dir_label = DIR_LABELS.get(direction, "前")
            info = getattr(world.surroundings, direction, world.surroundings.front)
            present = info.material != "AIR" and (info.solid if direction != "front_floor" else True)
            if direction in ("front_floor", "down"):
                present = info.material != "AIR"
            if present:
                return True, f"{dir_label}にブロックがあるか調べる → 「{info.label}」あり"
            return False, f"{dir_label}にブロックがあるか調べる → 「{info.label}」（ブロックなし）"

        if t == "mc_block_is":
            direction = str(cond.fields.get("DIRECTION", "front_floor"))
            expected = str(cond.fields.get("MATERIAL", "WATER")).strip().upper()
            dir_label = DIR_LABELS.get(direction, "前の足元")
            expected_label = block_info(expected).label
            actual = getattr(world.surroundings, direction, world.surroundings.front_floor)
            matched = actual.material.upper() == expected
            return matched, f"{dir_label}が「{expected_label}」か調べる → 実際は「{actual.label}」"

        if t == "mc_is_on_goal":
            if world.goal_reached:
                return True, "ゴール（金ブロック）の上にいるか調べる → 到達中"
            return False, f"ゴール（金ブロック）の上にいるか調べる → 足元は「{world.surroundings.down.label}」"

        if t == "mc_not":
            inner = cond.inputs.get("BOOL")
            if inner is None:
                return True, "（条件なし）の反転"
            val, msg = self._eval_condition_pure(inner, world)
            return not val, f"否定（ではない）: [{msg}]"

        if t == "mc_and_or":
            op = str(cond.fields.get("OP", "AND")).upper()
            left_node = cond.inputs.get("A")
            right_node = cond.inputs.get("B")
            lv, lm = self._eval_condition_pure(left_node, world) if left_node else (False, "未接続")
            rv, rm = self._eval_condition_pure(right_node, world) if right_node else (False, "未接続")
            if op == "AND":
                return (lv and rv), f"「{lm}」({lv}) かつ 「{rm}」({rv})"
            return (lv or rv), f"「{lm}」({lv}) または 「{rm}」({rv})"

        return False, f"未対応の条件ブロック: {t}"
