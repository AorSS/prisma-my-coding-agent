"""Moonshot AI Kimi Translator (kimi-k3, kimi-k3.1-pro — https://api.moonshot.ai/v1)."""

from __future__ import annotations

import re
from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.base import LLMResponse
from src.translators.openai_chat_translator import OpenAIChatTranslator

_THINK_RE = re.compile(r"<think>([\s\S]*?)</think>", flags=re.IGNORECASE)


class MoonshotKimiTranslator(OpenAIChatTranslator):
    """Translates Canonical IR <-> Moonshot Kimi API (kimi-k3, kimi-k3.1-pro)."""

    translator_name = "moonshot_kimi"
    description = "Moonshot AI Kimi (kimi-k3, kimi-k3.1-pro via https://api.moonshot.ai/v1)"

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        url, headers, payload = super().build_request(model_cfg, messages, tools, temperature)
        # Strip provider-private Google extra_content if switching from Gemini mid-session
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
