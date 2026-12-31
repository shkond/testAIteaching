from __future__ import annotations

from dataclasses import dataclass

from app.models.world_models import BlockInfo, Direction, StageSummary

GRID_SIZE = 9
FLOOR_Y = 0
BODY_Y = 1

BLOCK_META: dict[str, tuple[str, bool, bool]] = {
    "AIR": ("空気", False, False),
    "GRASS_BLOCK": ("草ブロック", True, False),
    "STONE": ("石", True, False),
    "STONE_BRICKS": ("石レンガ", True, False),
    "OAK_PLANKS": ("オークの板材", True, False),
    "GLASS": ("ガラス", True, False),
    "GOLD_BLOCK": ("金ブロック（ゴール）", True, False),
    "GLOWSTONE": ("グロウストーン", True, False),
    "WATER": ("水", False, True),
    "LAVA": ("溶岩", False, True),
    "BEDROCK": ("岩盤（境界）", True, False),
}


def block_info(material: str) -> BlockInfo:
    key = (material or "AIR").strip().upper()
    if key in ("CAVE_AIR", "VOID_AIR"):
        key = "AIR"
    if key in BLOCK_META:
        label, solid, hazard = BLOCK_META[key]
        return BlockInfo(material=key, label=label, solid=solid, hazard=hazard)
    return BlockInfo(material=key, label=key, solid=True, hazard=False)


def boundary_block() -> BlockInfo:
    return block_info("BEDROCK")


@dataclass(frozen=True)
class StagePreset:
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
    floor: list[list[str]]
    body: list[list[str]]

    def summary(self) -> StageSummary:
        return StageSummary(
            id=self.id,
            name=self.name,
            description=self.description,
            start_x=self.start_x,
            start_y=self.start_y,
            start_z=self.start_z,
            start_facing=self.start_facing,
            goal_x=self.goal_x,
            goal_y=self.goal_y,
            goal_z=self.goal_z,
        )


def _fill_grid(material: str) -> list[list[str]]:
    return [[material for _ in range(GRID_SIZE)] for _ in range(GRID_SIZE)]


def _build_presets() -> dict[str, StagePreset]:
    # Stage 1: Basic movement & L-turn
    s1_floor = _fill_grid("GRASS_BLOCK")
    s1_body = _fill_grid("AIR")
    s1_floor[3][4] = "GOLD_BLOCK"
    s1_body[0][0] = "STONE_BRICKS"
    s1_body[0][8] = "STONE_BRICKS"
    s1_body[8][0] = "STONE_BRICKS"
    s1_body[8][8] = "STONE_BRICKS"
    s1_body[4][2] = "STONE"
    s1_body[5][2] = "STONE"
    s1_body[6][2] = "STONE"

    # Stage 2: Obstacle wall sensing & detour
    s2_floor = _fill_grid("GRASS_BLOCK")
    s2_body = _fill_grid("AIR")
    s2_floor[4][7] = "GOLD_BLOCK"
    s2_body[3][4] = "STONE"
    s2_body[4][4] = "STONE"
    s2_body[5][4] = "STONE"

    # Stage 3: Water river bridging
    s3_floor = _fill_grid("GRASS_BLOCK")
    s3_body = _fill_grid("AIR")
    for z in range(GRID_SIZE):
        s3_floor[z][3] = "WATER"
        s3_floor[z][4] = "WATER"
    s3_floor[4][6] = "GOLD_BLOCK"

    # Stage 4: Sandbox
    s4_floor = _fill_grid("GRASS_BLOCK")
    s4_body = _fill_grid("AIR")
    s4_floor[1][4] = "GOLD_BLOCK"

    presets = [
        StagePreset(
            id="stage1_basic",
            name="ステージ1: はじめての移動",
            description="前に進んで右を向き、金のゴールブロックを目指しましょう。",
            start_x=1,
            start_y=1,
            start_z=6,
            start_facing=Direction.NORTH,
            goal_x=4,
            goal_y=0,
            goal_z=3,
            floor=s1_floor,
            body=s1_body,
        ),
        StagePreset(
            id="stage2_obstacle",
            name="ステージ2: 壁を調べてよけよう",
            description="正面の石の壁を「前にブロックがあるか調べる」で検知してよけましょう。",
            start_x=1,
            start_y=1,
            start_z=4,
            start_facing=Direction.EAST,
            goal_x=7,
            goal_y=0,
            goal_z=4,
            floor=s2_floor,
            body=s2_body,
        ),
        StagePreset(
            id="stage3_bridge",
            name="ステージ3: 水をこえて橋をかけよう",
            description="前の足元を調べて水のときにブロックを置き、橋を作って進みましょう。",
            start_x=1,
            start_y=1,
            start_z=4,
            start_facing=Direction.EAST,
            goal_x=6,
            goal_y=0,
            goal_z=4,
            floor=s3_floor,
            body=s3_body,
        ),
        StagePreset(
            id="stage4_sandbox",
            name="フリーステージ: 自由実験",
            description="ブロックを置いたり壊したりしながら自由にプログラムを試せます。",
            start_x=4,
            start_y=1,
            start_z=4,
            start_facing=Direction.NORTH,
            goal_x=4,
            goal_y=0,
            goal_z=1,
            floor=s4_floor,
            body=s4_body,
        ),
    ]
    return {p.id: p for p in presets}


STAGE_PRESETS: dict[str, StagePreset] = _build_presets()


def get_stage(stage_id: str | None) -> StagePreset:
    if stage_id and stage_id in STAGE_PRESETS:
        return STAGE_PRESETS[stage_id]
    return STAGE_PRESETS["stage1_basic"]


def list_stages() -> list[StageSummary]:
    return [preset.summary() for preset in STAGE_PRESETS.values()]
