"""Alibaba Qwen Translator (qwen3.5-397b-a17b, qwen3.8, qwen3-coder — DashScope compatible)."""

from __future__ import annotations

import re
from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.base import LLMResponse
from src.translators.openai_chat_translator import OpenAIChatTranslator

_THINK_RE = re.compile(r"<think>([\s\S]*?)</think>", flags=re.IGNORECASE)


class QwenTranslator(OpenAIChatTranslator):
    """Translates Canonical IR <-> Alibaba Qwen / DashScope API (Qwen 3 / 3.5 / 3.8 / Qwen3-Coder)."""

    translator_name = "qwen"
    description = "Alibaba Qwen / DashScope (qwen3.5-397b-a17b, qwen3.8, qwen3-coder — handles <think> blocks)"

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        url, headers, payload = super().build_request(model_cfg, messages, tools, temperature)
        for m in payload.get("messages", []):
            for tc in m.get("tool_calls") or []:
                tc.pop("extra_content", None)
        return url, headers, payload

    def parse_response(self, data: dict[str, Any]) -> LLMResponse:
        resp = super().parse_response(data)
        if resp.content and "<think>" in resp.content.lower():
            cleaned = _THINK_RE.sub("", resp.content).strip()
            if cleaned:
                resp.content = cleaned
        return resp
