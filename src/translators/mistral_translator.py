"""Mistral AI Native Translator (handles strict 9-char alphanumeric tool_call_id normalization)."""

from __future__ import annotations

import hashlib
from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.openai_chat_translator import OpenAIChatTranslator


def _mistral_safe_id(raw_id: str) -> str:
    """Mistral API requires tool_call_id to be strictly 9 alphanumeric characters [a-zA-Z0-9]{9}."""
    alnum = "".join(ch for ch in str(raw_id or "") if ch.isalnum())
    if len(alnum) == 9:
        return alnum
    return hashlib.sha256(str(raw_id or "call").encode("utf-8")).hexdigest()[:9]


class MistralTranslator(OpenAIChatTranslator):
    """Translates Canonical IR <-> Mistral AI API (/v1/chat/completions) with strict tool_call_id normalization."""

    translator_name = "mistral"
    description = "Mistral AI (Mistral Large / Codestral / Devstral — strict 9-char tool_call_id normalizer)"

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        url, headers, payload = super().build_request(model_cfg, messages, tools, temperature)
        for m in payload.get("messages", []):
            if m.get("tool_calls"):
                for tc in m["tool_calls"]:
                    tc["id"] = _mistral_safe_id(tc.get("id", ""))
                    tc.pop("extra_content", None)
            if m.get("role") == "tool" and m.get("tool_call_id"):
                m["tool_call_id"] = _mistral_safe_id(m["tool_call_id"])
        return url, headers, payload
