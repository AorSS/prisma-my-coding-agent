"""Z.ai / Zhipu GLM Translator (glm-5.3, glm-5.2, glm-4.5 — https://api.z.ai/api/paas/v4)."""

from __future__ import annotations

from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.openai_chat_translator import OpenAIChatTranslator


class ZhipuGLMTranslator(OpenAIChatTranslator):
    """Translates Canonical IR <-> Z.ai GLM Coding & Agent API (glm-5.3, glm-5.2)."""

    translator_name = "zhipu_glm"
    description = "Z.ai / Zhipu GLM (glm-5.3, glm-5.2 via https://api.z.ai/api/paas/v4)"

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
