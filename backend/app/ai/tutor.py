from __future__ import annotations

import json

import httpx

from app.config import RuntimeConfig
from app.engine.rule_engine import analyze_program, ast_to_pseudocode
from app.minecraft.stages import get_stage
from app.models.ast_models import ChatRequest, ChatResponse, DiagnosticItem
from app.models.world_models import ExecutionLogEntry, StepResult

SYSTEM_PROMPT = """あなたは小中学生・プログラミング初学者に寄り添う、Minecraft × Blockly デバッグ専門のAI先生です。
以下のルールで簡潔かつ分かりやすく日本語で答えてください：
1. 答えを丸ごと書くのではなく、「どのブロックを見て」「何を調べるとよいか」をヒント形式で丁寧に導く。
2. 提供された「現在のステージ」「AST擬似コード」「ルールベース診断結果」「直近の実況ログ」を根拠に具体的に説明する。
3. 箇条書きを活用し、3〜6行程度の読みやすい長さにまとめる。
4. 専門用語（AST、Boolean等）を使うときは「はい／いいえ」など身近な言葉を添える。"""


def _build_context_block(
    req: ChatRequest,
    diagnostics: list[DiagnosticItem],
    pseudocode: str,
) -> str:
    stage = get_stage(req.program.stage_id)
    lines = [
        f"## 現在のステージ: {stage.name}",
        f"目標: {stage.description}",
    ]
    if req.world_state:
        ws = req.world_state
        lines.append(
            f"エージェント現在地: ({ws.agent.x}, {ws.agent.y}, {ws.agent.z}) 向き={ws.agent.facing_label} "
            f"ゴール到達={ws.goal_reached}"
        )
        lines.append(
            f"周囲ブロック: 前={ws.surroundings.front.label} / 前の足元={ws.surroundings.front_floor.label} / "
            f"左={ws.surroundings.left.label} / 右={ws.surroundings.right.label} / 足元={ws.surroundings.down.label}"
        )
    lines.append("")
    lines.append("## 現在のプログラム（擬似コード）")
    lines.append(pseudocode)
    lines.append("")
    lines.append("## ルールベース診断結果")
    for d in diagnostics:
        lines.append(f"- [{d.severity}] {d.title}: {d.message}")
    if req.recent_logs:
        lines.append("")
        lines.append("## 直近の実況ログ（最大15件）")
        for log in req.recent_logs[-15:]:
            flag = ""
            if log.condition_result is True:
                flag = " [TRUE]"
            elif log.condition_result is False:
                flag = " [FALSE]"
            lines.append(f"- Step {log.step} ({log.block_label}){flag}: {log.message}")
    lines.append("")
    lines.append("## AST構造（JSON要約）")
    compact_ast = json.dumps(req.program.model_dump(), ensure_ascii=False)
    lines.append(compact_ast[:2500])
    return "\n".join(lines)


def _rule_fallback_reply(
    req: ChatRequest,
    diagnostics: list[DiagnosticItem],
    pseudocode: str,
    world: StepResult | None,
    logs: list[ExecutionLogEntry],
) -> str:
    question = req.messages[-1].content.strip() if req.messages else ""
    parts: list[str] = []

    if "ゴール" in question or (world and world.goal_reached):
        if world and world.goal_reached:
            return "ゴール（金ブロック）に到達できています！素晴らしいですね。\n・次に「くり返し」ブロックを使って、同じ動きをより少ないブロック数で書いてみましょう。"

    error_diags = [d for d in diagnostics if d.severity == "error"]
    warn_diags = [d for d in diagnostics if d.severity == "warning"]
    info_diags = [d for d in diagnostics if d.severity == "info"]

    if error_diags:
        parts.append("見つかった重要なポイントです：")
        for d in error_diags[:2]:
            parts.append(f"・【{d.title}】{d.message}")
    elif warn_diags:
        parts.append("プログラムを見直すヒントです：")
        for d in warn_diags[:2]:
            parts.append(f"・【{d.title}】{d.message}")
    elif info_diags:
        for d in info_diags[:2]:
            parts.append(f"・【{d.title}】{d.message}")
    else:
        parts.append("ブロックのつながりはとてもきれいです！")

    if any(k in question for k in ("壁", "ぶつか", "止ま")):
        parts.append("・「しらべる」の「前にブロックがある」を「もし〜なら」に入れて、壁があるときに右または左へ向きを変えるとよけられます。")
    elif any(k in question for k in ("水", "橋", "落ち", "川")):
        parts.append("・「前の足元が『水』である」を調べて、TRUE（はい）のときに「前の足元にブロックを置く」を使うと橋をかけられます。")
    elif any(k in question for k in ("ヒント", "どう", "次", "わから")):
        stage = get_stage(req.program.stage_id)
        parts.append(f"・現在の目標は「{stage.description}」です。まずは「▶ 実行」または「1ステップ」で実況ログの TRUE/FALSE を見てみましょう。")

    if world:
        parts.append(
            f"（現在地: x={world.agent.x}, z={world.agent.z} / 向き: {world.agent.facing_label} / 前: {world.surroundings.front.label}）"
        )
    elif not parts:
        parts.append(f"現在のプログラム:\n{pseudocode}")

    if logs and logs[-1].category in ("warning", "error"):
        parts.append(f"直前のログ: ステップ{logs[-1].step}「{logs[-1].message}」")

    parts.append("\n※現在ローカルLLM未接続のため、AST解析と実況ログに基づくルールベース応答で回答しています。")
    return "\n".join(parts)


async def generate_tutor_reply(req: ChatRequest, config: RuntimeConfig) -> ChatResponse:
    analysis = analyze_program(req.program, req.recent_logs, req.world_state)
    context_block = _build_context_block(req, analysis.diagnostics, analysis.pseudocode)

    api_messages: list[dict[str, str]] = [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n{context_block}"},
    ]
    for msg in req.messages[-8:]:
        api_messages.append({"role": msg.role, "content": msg.content})

    url = f"{config.llm_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.llm_api_key}",
    }
    payload = {
        "model": config.llm_model,
        "messages": api_messages,
        "temperature": 0.4,
        "max_tokens": 500,
    }

    try:
        async with httpx.AsyncClient(timeout=config.llm_timeout_sec) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            reply = str(data["choices"][0]["message"]["content"]).strip()
            if not reply:
                raise ValueError("LLMから空の応答が返されました")
            return ChatResponse(
                reply=reply,
                source="local_llm",
                model=config.llm_model,
                diagnostics=analysis.diagnostics,
                llm_error=None,
            )
    except Exception as exc:
        fallback = _rule_fallback_reply(
            req,
            analysis.diagnostics,
            analysis.pseudocode,
            req.world_state,
            req.recent_logs,
        )
        return ChatResponse(
            reply=fallback,
            source="rule_fallback",
            model=config.llm_model,
            diagnostics=analysis.diagnostics,
            llm_error=str(exc),
        )


async def test_llm_connection(config: RuntimeConfig) -> dict[str, object]:
    url = f"{config.llm_base_url.rstrip('/')}/models"
    headers = {"Authorization": f"Bearer {config.llm_api_key}"}
    try:
        async with httpx.AsyncClient(timeout=min(config.llm_timeout_sec, 6.0)) as client:
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            models = [m.get("id") for m in data.get("data", []) if isinstance(m, dict) and m.get("id")]
            return {
                "ok": True,
                "url": url,
                "models": models[:20],
                "message": "ローカルLLM（OpenAI互換API）に接続できました。",
            }
    except Exception as exc:
        return {
            "ok": False,
            "url": url,
            "models": [],
            "message": f"接続できませんでした: {exc}",
        }
