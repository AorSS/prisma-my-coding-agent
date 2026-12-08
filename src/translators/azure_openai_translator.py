"""Azure OpenAI Service Translator (deployments/<model>/chat/completions?api-version=...)."""

from __future__ import annotations

from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.openai_chat_translator import OpenAIChatTranslator


class AzureOpenAITranslator(OpenAIChatTranslator):
    """Translates Canonical IR <-> Azure OpenAI Service REST API format."""

    translator_name = "azure_openai"
    description = "Azure OpenAI Service (api-key header, deployments/{model}/chat/completions)"

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        _, _, payload = super().build_request(model_cfg, messages, tools, temperature)
        api_version = str(model_cfg.extra_params.get("api_version") or "2024-10-21")
        payload.pop("api_version", None)
        base = self.base_url.rstrip("/")
        if "/deployments/" in base:
            url = f"{base}/chat/completions?api-version={api_version}"
        else:
            url = f"{base}/openai/deployments/{model_cfg.model}/chat/completions?api-version={api_version}"
        headers = {
            "api-key": self.provider_config.resolved_api_key(),
            "Content-Type": "application/json",
        }
        return url, headers, payload
