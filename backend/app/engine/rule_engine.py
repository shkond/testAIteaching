from __future__ import annotations

from app.minecraft.stages import block_info, get_stage
from app.models.ast_models import AnalyzeResponse, BlockNode, DiagnosticItem, ProgramAST
from app.models.world_models import ExecutionLogEntry, StepResult

DIR_LABELS = {
    "front": "前",
    "front_floor": "前の足元",
    "left": "左",
    "right": "右",
    "back": "後ろ",
    "down": "足元",
}

TARGET_LABELS = {
    "front_floor": "前の足元",
    "front": "前",
    "down": "足元",
}

ACTION_TYPES = {
    "mc_move_forward",
    "mc_move_back",
    "mc_turn_right",
    "mc_turn_left",
    "mc_place_block",
    "mc_break_block",
    "mc_inspect_log",
    "mc_wait",
}

CONTROL_TYPES = {"mc_repeat_times", "mc_if_do", "mc_if_else", "mc_repeat_until"}


def block_label_ja(node: BlockNode) -> str:
    t = node.type
    if t == "mc_on_start":
        return "スタートしたとき"
    if t == "mc_move_forward":
        return "前に1マス進む"
    if t == "mc_move_back":
        return "後ろに1マス進む"
    if t == "mc_turn_right":
        return "右を向く"
    if t == "mc_turn_left":
        return "左を向く"
    if t == "mc_place_block":
        target = TARGET_LABELS.get(str(node.fields.get("TARGET", "front_floor")), "前の足元")
        mat = block_info(str(node.fields.get("MATERIAL", "OAK_PLANKS"))).label
        return f"{target}に「{mat}」を置く"
    if t == "mc_break_block":
        return "前のブロックを壊す"
    if t == "mc_inspect_log":
        d = DIR_LABELS.get(str(node.fields.get("DIRECTION", "front")), "前")
        return f"{d}のブロックを調べる（実況）"
    if t == "mc_wait":
        secs = node.fields.get("SECONDS", 0.5)
        return f"{secs}秒まつ"
    if t == "mc_repeat_times":
        times = node.fields.get("TIMES", 3)
        return f"{times}回くり返す"
    if t == "mc_if_do":
        return "もし〜なら"
    if t == "mc_if_else":
        return "もし〜なら／でなければ"
    if t == "mc_repeat_until":
        return "〜までくり返す"
    if t == "mc_has_block":
        d = DIR_LABELS.get(str(node.fields.get("DIRECTION", "front")), "前")
        return f"{d}にブロックがある"
    if t == "mc_block_is":
        d = DIR_LABELS.get(str(node.fields.get("DIRECTION", "front_floor")), "前の足元")
        mat = block_info(str(node.fields.get("MATERIAL", "WATER"))).label
        return f"{d}が「{mat}」である"
    if t == "mc_is_on_goal":
        return "ゴール（金ブロック）の上にいる"
    if t == "mc_not":
        return "〜ではない"
    if t == "mc_and_or":
        op = "かつ" if str(node.fields.get("OP", "AND")).upper() == "AND" else "または"
        return f"条件（{op}）"
    return t


def _format_condition(cond: BlockNode | None) -> str:
    if cond is None:
        return "（条件なし）"
    if cond.type == "mc_not":
        inner = _format_condition(cond.inputs.get("BOOL"))
        return f"（{inner}）ではない"
    if cond.type == "mc_and_or":
        op = "かつ" if str(cond.fields.get("OP", "AND")).upper() == "AND" else "または"
        left = _format_condition(cond.inputs.get("A"))
        right = _format_condition(cond.inputs.get("B"))
        return f"({left} {op} {right})"
    return block_label_ja(cond)


def _format_statements(nodes: list[BlockNode], indent: int = 1) -> list[str]:
    pad = "  " * indent
    lines: list[str] = []
    for node in nodes:
        if node.type == "mc_repeat_times":
            times = node.fields.get("TIMES", 3)
            lines.append(f"{pad}・{times}回くり返す:")
            lines.extend(_format_statements(node.body, indent + 1) or [f"{pad}  （中身が空）"])
        elif node.type == "mc_if_do":
            cond = _format_condition(node.inputs.get("COND"))
            lines.append(f"{pad}・もし {cond} なら:")
            lines.extend(_format_statements(node.body, indent + 1) or [f"{pad}  （中身が空）"])
        elif node.type == "mc_if_else":
            cond = _format_condition(node.inputs.get("COND"))
            lines.append(f"{pad}・もし {cond} なら:")
            lines.extend(_format_statements(node.body, indent + 1) or [f"{pad}  （中身が空）"])
            lines.append(f"{pad}  でなければ:")
            lines.extend(_format_statements(node.else_body, indent + 1) or [f"{pad}  （中身が空）"])
        elif node.type == "mc_repeat_until":
            cond = _format_condition(node.inputs.get("COND"))
            lines.append(f"{pad}・{cond} までくり返す:")
            lines.extend(_format_statements(node.body, indent + 1) or [f"{pad}  （中身が空）"])
        else:
            lines.append(f"{pad}・{block_label_ja(node)}")
    return lines


def ast_to_pseudocode(program: ProgramAST) -> str:
    if program.total_blocks == 0:
        return "（まだブロックが置かれていません）"
    lines: list[str] = []
    if program.has_start_block:
        lines.append("スタートしたとき:")
        lines.extend(_format_statements(program.entry_blocks, 1) or ["  （中身が空）"])
    elif program.entry_blocks:
        lines.append("実行ブロック（スタートなし）:")
        lines.extend(_format_statements(program.entry_blocks, 1))
    else:
        lines.append("（スタートブロックにつながった処理がありません）")

    if program.orphan_trees:
        lines.append("")
        lines.append("つながっていないブロック:")
        for tree in program.orphan_trees:
            lines.extend(_format_statements(tree, 1))
    return "\n".join(lines)


def _contains_action(nodes: list[BlockNode]) -> bool:
    for node in nodes:
        if node.type in ACTION_TYPES:
            return True
        if _contains_action(node.body) or _contains_action(node.else_body):
            return True
    return False


def _collect_stats(nodes: list[BlockNode], stats: dict[str, int]) -> None:
    for node in nodes:
        stats["total_statements"] += 1
        if node.type in ACTION_TYPES:
            stats["actions"] += 1
        if node.type in ("mc_repeat_times", "mc_repeat_until"):
            stats["loops"] += 1
        if node.type in ("mc_if_do", "mc_if_else"):
            stats["conditions"] += 1
        if node.type in ("mc_has_block", "mc_block_is", "mc_is_on_goal"):
            stats["sensors"] += 1
        for inp in node.inputs.values():
            if inp.type in ("mc_has_block", "mc_block_is", "mc_is_on_goal"):
                stats["sensors"] += 1
        _collect_stats(node.body, stats)
        _collect_stats(node.else_body, stats)


def _check_node_list(
    nodes: list[BlockNode],
    diagnostics: list[DiagnosticItem],
    has_seen_repeat_hint: list[bool],
) -> None:
    # Detect 3+ identical consecutive move/turn blocks
    run_type: str | None = None
    run_ids: list[str] = []
    repeatable = {"mc_move_forward", "mc_move_back", "mc_turn_right", "mc_turn_left"}

    def flush_run() -> None:
        if run_type and len(run_ids) >= 3 and not has_seen_repeat_hint[0]:
            label = "前に1マス進む" if run_type == "mc_move_forward" else (
                "後ろに1マス進む" if run_type == "mc_move_back" else (
                    "右を向く" if run_type == "mc_turn_right" else "左を向く"
                )
            )
            diagnostics.append(
                DiagnosticItem(
                    code="REPEATED_SEQUENCE",
                    severity="info",
                    title="「くり返し」でスッキリ書けます",
                    message=f"「{label}」が{len(run_ids)}回連続しています。「せいぎょ」の「◯回くり返す」ブロックを使うと読みやすくなります。",
                    block_ids=list(run_ids),
                )
            )
            has_seen_repeat_hint[0] = True

    for node in nodes:
        if node.type == run_type and node.type in repeatable:
            run_ids.append(node.block_id)
        else:
            flush_run()
            run_type = node.type if node.type in repeatable else None
            run_ids = [node.block_id] if run_type else []

        if node.type in ("mc_if_do", "mc_if_else", "mc_repeat_until"):
            if "COND" not in node.inputs or node.inputs["COND"] is None:
                diagnostics.append(
                    DiagnosticItem(
                        code="MISSING_CONDITION",
                        severity="error",
                        title="条件ブロックが抜けています",
                        message=f"「{block_label_ja(node)}」に調べる条件（ひし形・六角形ブロック）が入っていません。",
                        block_ids=[node.block_id],
                    )
                )

        if node.type in CONTROL_TYPES:
            if not node.body:
                diagnostics.append(
                    DiagnosticItem(
                        code="EMPTY_CONTROL_BODY",
                        severity="warning",
                        title="中身が空の制御ブロックがあります",
                        message=f"「{block_label_ja(node)}」の中に実行するブロックが入っていません。",
                        block_ids=[node.block_id],
                    )
                )
            elif node.type == "mc_repeat_until" and not _contains_action(node.body):
                diagnostics.append(
                    DiagnosticItem(
                        code="INFINITE_LOOP_RISK",
                        severity="warning",
                        title="無限ループになる可能性があります",
                        message="「〜までくり返す」の中に行動ブロック（進む・回る・置く・壊すなど）がありません。状況が変わらず止まらなくなる恐れがあります。",
                        block_ids=[node.block_id],
                    )
                )

        if node.body:
            _check_node_list(node.body, diagnostics, has_seen_repeat_hint)
        if node.else_body:
            _check_node_list(node.else_body, diagnostics, has_seen_repeat_hint)

    flush_run()


def analyze_program(
    program: ProgramAST,
    recent_logs: list[ExecutionLogEntry] | None = None,
    world_state: StepResult | None = None,
) -> AnalyzeResponse:
    logs = recent_logs or []
    diagnostics: list[DiagnosticItem] = []

    stats = {
        "total_blocks": program.total_blocks,
        "total_statements": 0,
        "actions": 0,
        "loops": 0,
        "conditions": 0,
        "sensors": 0,
        "orphan_count": len(program.orphan_trees),
    }
    _collect_stats(program.entry_blocks, stats)

    if program.total_blocks == 0:
        diagnostics.append(
            DiagnosticItem(
                code="EMPTY_PROGRAM",
                severity="info",
                title="ブロックを置いてみましょう",
                message="左のツールボックスから「イベント」→「スタートしたとき」の下に動きブロックをつなげてみましょう。",
                block_ids=[],
            )
        )
    else:
        if not program.has_start_block:
            first_ids = [t[0].block_id for t in program.orphan_trees if t]
            diagnostics.append(
                DiagnosticItem(
                    code="NO_START_BLOCK",
                    severity="warning",
                    title="「スタートしたとき」がありません",
                    message="実行するブロックを「スタートしたとき」の下につなげると、正しく実行されます。",
                    block_ids=first_ids[:3],
                )
            )

        if program.orphan_trees:
            orphan_ids = [tree[0].block_id for tree in program.orphan_trees if tree]
            diagnostics.append(
                DiagnosticItem(
                    code="ORPHAN_BLOCKS",
                    severity="warning",
                    title="つながっていないブロックがあります",
                    message=f"{len(program.orphan_trees)}個のかたまりが「スタートしたとき」につながっていません。実行したい場合は接続してください。",
                    block_ids=orphan_ids,
                )
            )

        has_seen_repeat_hint = [False]
        _check_node_list(program.entry_blocks, diagnostics, has_seen_repeat_hint)

    # Runtime log based diagnostics
    wall_logs = [log for log in logs if log.outcome in ("blocked_wall", "blocked_boundary")]
    if wall_logs:
        last_wall = wall_logs[-1]
        diagnostics.append(
            DiagnosticItem(
                code="WALL_COLLISION",
                severity="error",
                title="壁や境界にぶつかりました",
                message=f"ステップ{last_wall.step}: {last_wall.message} 「しらべる」→「前にブロックがある」で先に確認して向きを変えましょう。",
                block_ids=[last_wall.block_id] if last_wall.block_id else [],
            )
        )

    hazard_logs = [log for log in logs if log.outcome == "blocked_hazard"]
    if hazard_logs:
        last_haz = hazard_logs[-1]
        diagnostics.append(
            DiagnosticItem(
                code="HAZARD_BLOCKED",
                severity="error",
                title="危険な足元（水・溶岩・穴）で止まりました",
                message=f"ステップ{last_haz.step}: {last_haz.message} 「前の足元にブロックを置く」を使って橋をかけると進めます。",
                block_ids=[last_haz.block_id] if last_haz.block_id else [],
            )
        )

    limit_logs = [log for log in logs if log.outcome == "step_limit_reached"]
    if limit_logs:
        diagnostics.append(
            DiagnosticItem(
                code="STEP_LIMIT_REACHED",
                severity="error",
                title="最大ステップ数に達しました",
                message="くり返しの終了条件が満たされなかった可能性があります。終了条件とループ内の動きを見直しましょう。",
                block_ids=[limit_logs[-1].block_id] if limit_logs[-1].block_id else [],
            )
        )

    goal_reached = (world_state is not None and world_state.goal_reached) or any(
        log.category == "goal" for log in logs
    )
    if goal_reached:
        stage = get_stage(program.stage_id)
        diagnostics.append(
            DiagnosticItem(
                code="GOAL_REACHED",
                severity="success",
                title="ゴール達成！",
                message=f"「{stage.name}」の金ブロックに到達しました！さらに短いブロック数で書けるか試してみましょう。",
                block_ids=[],
            )
        )

    if not diagnostics:
        diagnostics.append(
            DiagnosticItem(
                code="ALL_CLEAR",
                severity="success",
                title="構文チェック OK",
                message="ブロックのつながりに問題は見つかりませんでした。「▶ 実行」で0.5秒ごとの動きと実況ログを確認しましょう。",
                block_ids=[],
            )
        )

    return AnalyzeResponse(
        diagnostics=diagnostics,
        pseudocode=ast_to_pseudocode(program),
        stats=stats,
    )
