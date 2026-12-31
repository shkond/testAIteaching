from __future__ import annotations

import copy
import uuid

from app.minecraft.base import MinecraftBridge
from app.minecraft.stages import (
    BLOCK_META,
    BODY_Y,
    FLOOR_Y,
    GRID_SIZE,
    block_info,
    boundary_block,
    get_stage,
)
from app.models.world_models import (
    AgentState,
    BlockInfo,
    Direction,
    GoalPos,
    GridSnapshot,
    StepResult,
    Surroundings,
)


class SimulatorBridge(MinecraftBridge):
    """Faithful in-memory simulation of the PaperMC 9x9 arena and McBlocklyBridge protocol."""

    mode = "simulator"

    def __init__(self, initial_stage_id: str = "stage1_basic") -> None:
        self._connected = True
        self._stage = get_stage(initial_stage_id)
        self._floor: list[list[str]] = copy.deepcopy(self._stage.floor)
        self._body: list[list[str]] = copy.deepcopy(self._stage.body)
        self._x = self._stage.start_x
        self._y = self._stage.start_y
        self._z = self._stage.start_z
        self._facing = self._stage.start_facing

    async def connect(self) -> None:
        self._connected = True

    async def disconnect(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    async def execute_action(
        self,
        action: str,
        params: dict[str, object] | None = None,
    ) -> StepResult:
        self._connected = True
        req_id = f"sim-{uuid.uuid4().hex[:8]}"
        args = params or {}
        cmd = (action or "").strip().lower()

        if cmd == "reset_stage":
            stage_id = str(args.get("stage_id", self._stage.id))
            self._stage = get_stage(stage_id)
            self._floor = copy.deepcopy(self._stage.floor)
            self._body = copy.deepcopy(self._stage.body)
            self._x = self._stage.start_x
            self._y = self._stage.start_y
            self._z = self._stage.start_z
            self._facing = self._stage.start_facing
            return self._snapshot(
                req_id,
                cmd,
                "reset",
                f"ステージ「{self._stage.name}」を初期化しました",
            )

        if cmd == "move_forward":
            return self._move(req_id, cmd, 1)

        if cmd == "move_back":
            return self._move(req_id, cmd, -1)

        if cmd == "turn_right":
            self._facing = self._facing.turn_right()
            return self._snapshot(
                req_id,
                cmd,
                "turned",
                f"右を向きました（現在: {self._facing.label_ja}）",
            )

        if cmd == "turn_left":
            self._facing = self._facing.turn_left()
            return self._snapshot(
                req_id,
                cmd,
                "turned",
                f"左を向きました（現在: {self._facing.label_ja}）",
            )

        if cmd == "place_block":
            return self._place_block(req_id, args)

        if cmd == "break_block":
            return self._break_block(req_id)

        if cmd == "inspect":
            return self._snapshot(req_id, cmd, "inspected", "周囲のブロックを確認しました")

        if cmd == "get_state":
            return self._snapshot(req_id, cmd, "state", "現在の状態を取得しました")

        return StepResult(
            request_id=req_id,
            ok=False,
            action=cmd,
            outcome="error",
            message=f"未対応のアクション: {cmd}",
            stage_id=self._stage.id,
            stage_name=self._stage.name,
            agent=self._agent_state(),
            goal=self._goal_pos(),
            goal_reached=self._is_goal_reached(),
            surroundings=self._surroundings(),
            grid=self._grid_snapshot(),
            error=f"Unsupported action: {cmd}",
        )

    def _move(self, req_id: str, action: str, multiplier: int) -> StepResult:
        dx, dz = self._facing.delta
        nx = self._x + dx * multiplier
        nz = self._z + dz * multiplier
        step_label = "前" if multiplier > 0 else "後ろ"

        if not self._in_bounds(nx, nz):
            return self._snapshot(
                req_id,
                action,
                "blocked_boundary",
                f"ステージの端（岩盤の境界）のため{step_label}へ進めませんでした",
            )

        body = self._get_block(nx, BODY_Y, nz)
        if body.solid:
            return self._snapshot(
                req_id,
                action,
                "blocked_wall",
                f"{step_label}に「{body.label}」がありぶつかりました",
            )

        floor = self._get_block(nx, FLOOR_Y, nz)
        if floor.hazard or floor.material == "AIR":
            return self._snapshot(
                req_id,
                action,
                "blocked_hazard",
                f"{step_label}の足元が「{floor.label}」のため危険で進めませんでした",
            )

        self._x = nx
        self._z = nz
        if self._is_goal_reached():
            return self._snapshot(
                req_id,
                action,
                "moved",
                f"{step_label}へ1マス進みました！ゴール（金ブロック）に到達しました！",
            )
        return self._snapshot(
            req_id,
            action,
            "moved",
            f"{step_label}へ1マス進みました（現在: {self._x}, {self._y}, {self._z}）",
        )

    def _place_block(self, req_id: str, args: dict[str, object]) -> StepResult:
        target = str(args.get("target", "front_floor")).strip().lower()
        material = str(args.get("material", "OAK_PLANKS")).strip().upper()
        if material not in BLOCK_META:
            material = "OAK_PLANKS"

        dx, dz = self._facing.delta
        if target == "front_floor":
            tx, ty, tz, target_label = self._x + dx, FLOOR_Y, self._z + dz, "前の足元"
        elif target == "front":
            tx, ty, tz, target_label = self._x + dx, BODY_Y, self._z + dz, "前"
        elif target == "down":
            tx, ty, tz, target_label = self._x, FLOOR_Y, self._z, "足元"
        else:
            return self._snapshot(
                req_id,
                "place_block",
                "blocked_invalid",
                f"未対応の設置先: {target}",
            )

        if not self._in_bounds(tx, tz):
            return self._snapshot(
                req_id,
                "place_block",
                "blocked_boundary",
                "ステージ外にはブロックを置けません",
            )

        existing = self._get_block(tx, ty, tz)
        if existing.material in ("GOLD_BLOCK", "BEDROCK"):
            return self._snapshot(
                req_id,
                "place_block",
                "blocked_protected",
                f"「{existing.label}」は上書きできません",
            )

        if ty == FLOOR_Y:
            self._floor[tz][tx] = material
        else:
            self._body[tz][tx] = material
        placed = block_info(material)
        return self._snapshot(
            req_id,
            "place_block",
            "placed",
            f"{target_label}に「{placed.label}」を置きました",
        )

    def _break_block(self, req_id: str) -> StepResult:
        dx, dz = self._facing.delta
        tx, tz = self._x + dx, self._z + dz
        if not self._in_bounds(tx, tz):
            return self._snapshot(
                req_id,
                "break_block",
                "blocked_boundary",
                "ステージ外のブロックは壊せません",
            )

        existing = self._get_block(tx, BODY_Y, tz)
        if existing.material == "AIR":
            return self._snapshot(
                req_id,
                "break_block",
                "nothing_to_break",
                "前に壊せるブロックがありません",
            )
        if existing.material == "BEDROCK":
            return self._snapshot(
                req_id,
                "break_block",
                "blocked_protected",
                "岩盤は壊せません",
            )

        self._body[tz][tx] = "AIR"
        return self._snapshot(
            req_id,
            "break_block",
            "broken",
            f"前の「{existing.label}」を壊しました",
        )

    def _in_bounds(self, x: int, z: int) -> bool:
        return 0 <= x < GRID_SIZE and 0 <= z < GRID_SIZE

    def _get_block(self, x: int, y: int, z: int) -> BlockInfo:
        if not self._in_bounds(x, z):
            return boundary_block()
        if y == FLOOR_Y:
            return block_info(self._floor[z][x])
        if y == BODY_Y:
            return block_info(self._body[z][x])
        return block_info("AIR")

    def _is_goal_reached(self) -> bool:
        return self._get_block(self._x, FLOOR_Y, self._z).material == "GOLD_BLOCK"

    def _agent_state(self) -> AgentState:
        return AgentState(
            x=self._x,
            y=self._y,
            z=self._z,
            facing=self._facing,
            facing_label=self._facing.label_ja,
        )

    def _goal_pos(self) -> GoalPos:
        return GoalPos(x=self._stage.goal_x, y=self._stage.goal_y, z=self._stage.goal_z)

    def _surroundings(self) -> Surroundings:
        fdx, fdz = self._facing.delta
        ldx, ldz = self._facing.turn_left().delta
        rdx, rdz = self._facing.turn_right().delta
        bdx, bdz = self._facing.opposite().delta
        return Surroundings(
            front=self._get_block(self._x + fdx, BODY_Y, self._z + fdz),
            front_floor=self._get_block(self._x + fdx, FLOOR_Y, self._z + fdz),
            left=self._get_block(self._x + ldx, BODY_Y, self._z + ldz),
            right=self._get_block(self._x + rdx, BODY_Y, self._z + rdz),
            back=self._get_block(self._x + bdx, BODY_Y, self._z + bdz),
            down=self._get_block(self._x, FLOOR_Y, self._z),
            up=self._get_block(self._x, BODY_Y + 1, self._z),
        )

    def _grid_snapshot(self) -> GridSnapshot:
        return GridSnapshot(
            width=GRID_SIZE,
            height=GRID_SIZE,
            floor=copy.deepcopy(self._floor),
            body=copy.deepcopy(self._body),
        )

    def _snapshot(self, req_id: str, action: str, outcome: str, message: str) -> StepResult:
        return StepResult(
            request_id=req_id,
            ok=True,
            action=action,
            outcome=outcome,
            message=message,
            stage_id=self._stage.id,
            stage_name=self._stage.name,
            agent=self._agent_state(),
            goal=self._goal_pos(),
            goal_reached=self._is_goal_reached(),
            surroundings=self._surroundings(),
            grid=self._grid_snapshot(),
        )
