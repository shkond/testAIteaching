from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class Direction(str, Enum):
    NORTH = "NORTH"
    EAST = "EAST"
    SOUTH = "SOUTH"
    WEST = "WEST"

    @property
    def delta(self) -> tuple[int, int]:
        return {
            Direction.NORTH: (0, -1),
            Direction.EAST: (1, 0),
            Direction.SOUTH: (0, 1),
            Direction.WEST: (-1, 0),
        }[self]

    @property
    def yaw(self) -> float:
        return {
            Direction.NORTH: 180.0,
            Direction.EAST: -90.0,
            Direction.SOUTH: 0.0,
            Direction.WEST: 90.0,
        }[self]

    @property
    def label_ja(self) -> str:
        return {
            Direction.NORTH: "北",
            Direction.EAST: "東",
            Direction.SOUTH: "南",
            Direction.WEST: "西",
        }[self]

    def turn_right(self) -> Direction:
        order = [Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST]
        return order[(order.index(self) + 1) % 4]

    def turn_left(self) -> Direction:
        order = [Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST]
        return order[(order.index(self) - 1) % 4]

    def opposite(self) -> Direction:
        return self.turn_right().turn_right()


class BlockInfo(BaseModel):
    material: str
    label: str
    solid: bool
    hazard: bool = False


class AgentState(BaseModel):
    x: int
    y: int
    z: int
    facing: Direction
    facing_label: str


class GoalPos(BaseModel):
    x: int
    y: int
    z: int


class Surroundings(BaseModel):
    front: BlockInfo
    front_floor: BlockInfo
    left: BlockInfo
    right: BlockInfo
    back: BlockInfo
    down: BlockInfo
    up: BlockInfo


class GridSnapshot(BaseModel):
    width: int = 9
    height: int = 9
    floor: list[list[str]]
    body: list[list[str]]


class StageSummary(BaseModel):
    id: str
    name: str
    description: str
    start_x: int
    start_y: int
    start_z: int
    start_facing: Direction
    goal_x: int
    goal_y: int
    goal_z: int


class StepResult(BaseModel):
    request_id: str | None = None
    ok: bool = True
    action: str
    outcome: str
    message: str
    stage_id: str
    stage_name: str
    agent: AgentState
    goal: GoalPos
    goal_reached: bool
    surroundings: Surroundings
    grid: GridSnapshot
    error: str | None = None


LogCategory = Literal["action", "condition", "system", "warning", "error", "goal"]


class ExecutionLogEntry(BaseModel):
    step: int
    timestamp: str
    block_id: str | None = None
    block_label: str
    category: LogCategory
    message: str
    outcome: str | None = None
    condition_result: bool | None = None
    details: dict[str, object] = Field(default_factory=dict)
