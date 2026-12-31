from __future__ import annotations

from typing import Literal

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    minecraft_mode: Literal["simulator", "papermc"] = "simulator"
    minecraft_ws_url: str = "ws://127.0.0.1:8765"
    minecraft_timeout_sec: float = 5.0
    default_step_delay_ms: int = 500
    max_steps_per_run: int = 100

    llm_base_url: str = "http://127.0.0.1:11434/v1"
    llm_api_key: str = "ollama"
    llm_model: str = "qwen2.5:7b"
    llm_timeout_sec: float = 30.0


class MinecraftSettingsUpdate(BaseModel):
    minecraft_mode: Literal["simulator", "papermc"]
    minecraft_ws_url: str
    minecraft_timeout_sec: float = 5.0


class LLMSettingsUpdate(BaseModel):
    llm_base_url: str
    llm_api_key: str = "ollama"
    llm_model: str
    llm_timeout_sec: float = 30.0


class RuntimeConfig:
    """Mutable in-memory settings wrapper updated live via REST settings endpoints."""

    def __init__(self, initial: AppSettings | None = None) -> None:
        base = initial or AppSettings()
        self.minecraft_mode: Literal["simulator", "papermc"] = base.minecraft_mode
        self.minecraft_ws_url: str = base.minecraft_ws_url
        self.minecraft_timeout_sec: float = base.minecraft_timeout_sec
        self.default_step_delay_ms: int = base.default_step_delay_ms
        self.max_steps_per_run: int = base.max_steps_per_run

        self.llm_base_url: str = base.llm_base_url
        self.llm_api_key: str = base.llm_api_key
        self.llm_model: str = base.llm_model
        self.llm_timeout_sec: float = base.llm_timeout_sec

    def update_minecraft(self, payload: MinecraftSettingsUpdate) -> None:
        self.minecraft_mode = payload.minecraft_mode
        self.minecraft_ws_url = payload.minecraft_ws_url.strip()
        self.minecraft_timeout_sec = max(1.0, min(30.0, payload.minecraft_timeout_sec))

    def update_llm(self, payload: LLMSettingsUpdate) -> None:
        self.llm_base_url = payload.llm_base_url.strip().rstrip("/")
        self.llm_api_key = payload.llm_api_key.strip() or "ollama"
        self.llm_model = payload.llm_model.strip()
        self.llm_timeout_sec = max(3.0, min(120.0, payload.llm_timeout_sec))

    def to_public_dict(self) -> dict[str, object]:
        return {
            "minecraft_mode": self.minecraft_mode,
            "minecraft_ws_url": self.minecraft_ws_url,
            "minecraft_timeout_sec": self.minecraft_timeout_sec,
            "default_step_delay_ms": self.default_step_delay_ms,
            "max_steps_per_run": self.max_steps_per_run,
            "llm_base_url": self.llm_base_url,
            "llm_api_key_set": bool(self.llm_api_key),
            "llm_model": self.llm_model,
            "llm_timeout_sec": self.llm_timeout_sec,
        }
