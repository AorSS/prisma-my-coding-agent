"""Legacy & Prompt-Tool-Call Translator (older GPT-3.5 / Llama 2 / Mixtral / GGUF / LM Studio without native tools)."""

from __future__ import annotations

from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.base import (
    LLMResponse,
    _inject_prompt_tools,
    parse_fallback_tool_calls,
)
from src.translators.openai_chat_translator import OpenAIChatTranslator


class LegacyPromptTranslator(OpenAIChatTranslator):
    """Forces universal prompt-based JSON tool calling for older or local models that lack native tool-calling APIs."""

    translator_name = "legacy_prompt"
    description = "Legacy / Non-Tool Models (Llama 2, older Mixtral/GGUF/LM Studio — automatic prompt JSON tool calling)"
    requires_api_key = False

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        effective_msgs = _inject_prompt_tools(messages, tools) if tools else messages
        url, headers, payload = super().build_request(model_cfg, effective_msgs, None, temperature)
        payload.pop("tools", None)
        payload.pop("tool_choice", None)
        if not self.provider_config.resolved_api_key():
            headers.pop("Authorization", None)
        return url, headers, payload

    def parse_response(self, data: dict[str, Any]) -> LLMResponse:
        resp = super().parse_response(data)
        if not resp.tool_calls and resp.content:
            resp.tool_calls = parse_fallback_tool_calls(resp.content)
        return resp
