"""DeepSeek & Reasoning Model Translator (deepseek-reasoner / R1 / V3 — preserves reasoning_content & handles <think>)."""

from __future__ import annotations

import re
from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.base import LLMResponse
from src.translators.openai_chat_translator import OpenAIChatTranslator

_THINK_RE = re.compile(r"<think>([\s\S]*?)</think>", flags=re.IGNORECASE)


class DeepSeekTranslator(OpenAIChatTranslator):
    """Translates Canonical IR <-> DeepSeek V3 / R1 Reasoning API format."""

    translator_name = "deepseek"
    description = "DeepSeek V3 / R1 Reasoning (reasoning_content passthrough, auto-strip temperature on R1)"

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        url, headers, payload = super().build_request(model_cfg, messages, tools, temperature)
        low_model = (model_cfg.model or "").lower()
        # DeepSeek-R1 / reasoner rejects temperature & requires clean alternation
        if "reasoner" in low_model or "-r1" in low_model or low_model.endswith("r1"):
            payload.pop("temperature", None)
        return url, headers, payload

    def parse_response(self, data: dict[str, Any]) -> LLMResponse:
        resp = super().parse_response(data)
        # Strip inline <think>...</think> blocks from visible content if present while preserving answer
        if resp.content and "<think>" in resp.content.lower():
            cleaned = _THINK_RE.sub("", resp.content).strip()
            if cleaned:
                resp.content = cleaned
        return resp
