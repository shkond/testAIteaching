from __future__ import annotations

import pytest

from app.minecraft.simulator import SimulatorBridge
from app.models.world_models import Direction


@pytest.mark.asyncio
async def test_stage1_basic_movement_and_goal() -> None:
    sim = SimulatorBridge("stage1_basic")
    st = await sim.execute_action("reset_stage", {"stage_id": "stage1_basic"})
    assert (st.agent.x, st.agent.y, st.agent.z) == (1, 1, 6)
    assert st.agent.facing == Direction.NORTH
    assert not st.goal_reached

    # Move north 3 times to (1,1,3)
    for _ in range(3):
        st = await sim.execute_action("move_forward")
        assert st.outcome == "moved"
    assert (st.agent.x, st.agent.z) == (1, 3)

    # Turn right to EAST and move 3 times to gold goal at (4,0,3)
    st = await sim.execute_action("turn_right")
    assert st.agent.facing == Direction.EAST
    for _ in range(3):
        st = await sim.execute_action("move_forward")
    assert (st.agent.x, st.agent.z) == (4, 3)
    assert st.goal_reached is True


@pytest.mark.asyncio
async def test_stage2_wall_collision_and_break() -> None:
    sim = SimulatorBridge("stage2_obstacle")
    await sim.execute_action("reset_stage", {"stage_id": "stage2_obstacle"})
    await sim.execute_action("move_forward")  # x=2
    await sim.execute_action("move_forward")  # x=3
    blocked = await sim.execute_action("move_forward")  # hits stone at x=4, z=4
    assert blocked.outcome == "blocked_wall"
    assert blocked.agent.x == 3
    assert blocked.surroundings.front.material == "STONE"

    broken = await sim.execute_action("break_block")
    assert broken.outcome == "broken"
    assert broken.surroundings.front.material == "AIR"

    moved = await sim.execute_action("move_forward")
    assert moved.outcome == "moved"
    assert moved.agent.x == 4


@pytest.mark.asyncio
async def test_stage3_water_hazard_and_bridge() -> None:
    sim = SimulatorBridge("stage3_bridge")
    await sim.execute_action("reset_stage", {"stage_id": "stage3_bridge"})
    await sim.execute_action("move_forward")  # x=2, facing EAST towards water at x=3
    haz = await sim.execute_action("move_forward")
    assert haz.outcome == "blocked_hazard"
    assert haz.agent.x == 2
    assert haz.surroundings.front_floor.material == "WATER"

    placed = await sim.execute_action("place_block", {"target": "front_floor", "material": "OAK_PLANKS"})
    assert placed.outcome == "placed"
    assert placed.surroundings.front_floor.material == "OAK_PLANKS"

    moved = await sim.execute_action("move_forward")
    assert moved.outcome == "moved"
    assert moved.agent.x == 3


@pytest.mark.asyncio
async def test_boundary_and_protected_blocks() -> None:
    sim = SimulatorBridge("stage4_sandbox")
    await sim.execute_action("reset_stage", {"stage_id": "stage4_sandbox"})
    for _ in range(4):
        st = await sim.execute_action("move_forward")
    assert st.agent.z == 0
    edge = await sim.execute_action("move_forward")
    assert edge.outcome == "blocked_boundary"

    # Attempt placing outside bounds
    out = await sim.execute_action("place_block", {"target": "front_floor", "material": "OAK_PLANKS"})
    assert out.outcome == "blocked_boundary"
