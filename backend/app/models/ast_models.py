from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.models.world_models import ExecutionLogEntry, StepResult


class BlockNode(BaseModel):
    block_id: str
    type: str
    fields: dict[str, object] = Field(default_factory=dict)
    inputs: dict[str, BlockNode] = Field(default_factory=dict)
    body: list[BlockNode] = Field(default_factory=list)
    else_body: list[BlockNode] = Field(default_factory=list)


class ProgramAST(BaseModel):
    stage_id: str = "stage1_basic"
    entry_blocks: list[BlockNode] = Field(default_factory=list)
    orphan_trees: list[list[BlockNode]] = Field(default_factory=list)
    total_blocks: int = 0
    has_start_block: bool = False


class DiagnosticItem(BaseModel):
    code: str
    severity: Literal["info", "warning", "error", "success"]
    title: str
    message: str
    block_ids: list[str] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    program: ProgramAST
    recent_logs: list[ExecutionLogEntry] = Field(default_factory=list)
    world_state: StepResult | None = None


class AnalyzeResponse(BaseModel):
    diagnostics: list[DiagnosticItem]
    pseudocode: str
    stats: dict[str, object]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    program: ProgramAST
    recent_logs: list[ExecutionLogEntry] = Field(default_factory=list)
    world_state: StepResult | None = None


class ChatResponse(BaseModel):
    reply: str
    source: Literal["local_llm", "rule_fallback"]
    model: str
    diagnostics: list[DiagnosticItem]
    llm_error: str | None = None
