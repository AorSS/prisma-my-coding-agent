"""xAI Grok Translator (Grok 4.7 / Grok 4.1 Fast / Grok 3 — /v1/responses API)."""

from __future__ import annotations

from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.openai_responses_translator import OpenAIResponsesTranslator


class XAIGrokTranslator(OpenAIResponsesTranslator):
    """Translates Canonical IR <-> xAI Grok API (https://api.x.ai/v1/responses)."""

    translator_name = "xai_grok"
    description = "xAI Grok (grok-4.7, grok-4.1-fast, grok-3 via /v1/responses API)"

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        url, headers, payload = super().build_request(model_cfg, messages, tools, temperature)
        # Ensure xAI Grok endpoint always targets /responses cleanly
        if not url.endswith("/responses"):
            url = f"{self.base_url}/responses"
        return url, headers, payload
