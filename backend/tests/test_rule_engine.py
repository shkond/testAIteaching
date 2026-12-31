from __future__ import annotations

from app.engine.rule_engine import analyze_program
from app.models.ast_models import BlockNode, ProgramAST
from app.models.world_models import ExecutionLogEntry


def test_empty_and_no_start_diagnostics() -> None:
    empty = ProgramAST(stage_id="stage1_basic", total_blocks=0, has_start_block=False)
    res = analyze_program(empty)
    assert any(d.code == "EMPTY_PROGRAM" for d in res.diagnostics)

    orphan = ProgramAST(
        stage_id="stage1_basic",
        has_start_block=False,
        total_blocks=1,
        orphan_trees=[[BlockNode(block_id="b1", type="mc_move_forward")]],
    )
    res2 = analyze_program(orphan)
    assert any(d.code == "NO_START_BLOCK" for d in res2.diagnostics)
    assert any(d.code == "ORPHAN_BLOCKS" for d in res2.diagnostics)


def test_repeated_sequence_and_missing_condition() -> None:
    ast = ProgramAST(
        stage_id="stage1_basic",
        has_start_block=True,
        total_blocks=5,
        entry_blocks=[
            BlockNode(block_id="m1", type="mc_move_forward"),
            BlockNode(block_id="m2", type="mc_move_forward"),
            BlockNode(block_id="m3", type="mc_move_forward"),
            BlockNode(block_id="if1", type="mc_if_do", body=[]),
        ],
    )
    res = analyze_program(ast)
    codes = {d.code for d in res.diagnostics}
    assert "REPEATED_SEQUENCE" in codes
    assert "MISSING_CONDITION" in codes
    assert "EMPTY_CONTROL_BODY" in codes
    assert "前に1マス進む" in res.pseudocode


def test_infinite_loop_and_runtime_log_diagnostics() -> None:
    ast = ProgramAST(
        stage_id="stage2_obstacle",
        has_start_block=True,
        total_blocks=2,
        entry_blocks=[
            BlockNode(
                block_id="loop1",
                type="mc_repeat_until",
                inputs={"COND": BlockNode(block_id="g1", type="mc_is_on_goal")},
                body=[BlockNode(block_id="c1", type="mc_if_do", inputs={"COND": BlockNode(block_id="h1", type="mc_has_block")}, body=[])],
            )
        ],
    )
    logs = [
        ExecutionLogEntry(
            step=2,
            timestamp="",
            block_id="m_bad",
            block_label="前に1マス進む",
            category="warning",
            message="前に「石」がありぶつかりました",
            outcome="blocked_wall",
        )
    ]
    res = analyze_program(ast, logs)
    codes = {d.code for d in res.diagnostics}
    assert "INFINITE_LOOP_RISK" in codes
    assert "WALL_COLLISION" in codes
