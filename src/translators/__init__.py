"""Universal Modular Model Format Translators Registry — 14 Protocols covering 2026 Frontier & Legacy Models."""

from __future__ import annotations

from typing import Type

from src.translators.anthropic_translator import AnthropicAdapter, AnthropicTranslator
from src.translators.azure_openai_translator import AzureOpenAITranslator
from src.translators.base import (
    PLACEHOLDER_KEYS,
    BaseModelTranslator,
    BaseProviderAdapter,
    LLMResponse,
    ToolCall,
    normalize_canonical_messages,
    parse_fallback_tool_calls,
    sanitize_gemini_schema,
)
from src.translators.cohere_translator import CohereTranslator
from src.translators.deepseek_translator import DeepSeekTranslator
from src.translators.gemini_translator import GeminiNativeAdapter, GeminiNativeTranslator
from src.translators.legacy_prompt_translator import LegacyPromptTranslator
from src.translators.mistral_translator import MistralTranslator
from src.translators.moonshot_kimi_translator import MoonshotKimiTranslator
from src.translators.ollama_translator import OllamaNativeAdapter, OllamaTranslator
from src.translators.openai_chat_translator import OpenAIChatTranslator, OpenAICompatibleAdapter
from src.translators.openai_responses_translator import (
    OpenAIResponsesAdapter,
    OpenAIResponsesTranslator,
)
from src.translators.qwen_translator import QwenTranslator
from src.translators.xai_grok_translator import XAIGrokTranslator
from src.translators.zhipu_glm_translator import ZhipuGLMTranslator

TRANSLATOR_REGISTRY: dict[str, Type[BaseModelTranslator]] = {
    "gemini": GeminiNativeTranslator,
    "openai_responses": OpenAIResponsesTranslator,
    "openai_compatible": OpenAIChatTranslator,
    "openai": OpenAIChatTranslator,
    "anthropic": AnthropicTranslator,
    "xai_grok": XAIGrokTranslator,
    "deepseek": DeepSeekTranslator,
    "qwen": QwenTranslator,
    "moonshot_kimi": MoonshotKimiTranslator,
    "zhipu_glm": ZhipuGLMTranslator,
    "mistral": MistralTranslator,
    "cohere": CohereTranslator,
    "azure_openai": AzureOpenAITranslator,
    "ollama": OllamaTranslator,
    "legacy_prompt": LegacyPromptTranslator,
}

ADAPTER_REGISTRY = TRANSLATOR_REGISTRY


def register_translator(protocol_type: str, translator_cls: Type[BaseModelTranslator]) -> None:
    TRANSLATOR_REGISTRY[protocol_type.strip().lower()] = translator_cls


def detect_protocol_from_model(model_name: str) -> str:
    """Infer recommended translator protocol from any 2026 frontier or legacy model name."""
    low = (model_name or "").strip().lower()
    if low.startswith("gemini") or "gemini-" in low:
        return "gemini"
    if low.startswith("claude") or "claude-" in low:
        return "anthropic"
    if low.startswith("grok") or "grok-" in low:
        return "xai_grok"
    if low.startswith("kimi") or "kimi-" in low:
        return "moonshot_kimi"
    if low.startswith("glm") or "glm-" in low:
        return "zhipu_glm"
    if "deepseek" in low:
        return "deepseek"
    if any(k in low for k in ("mistral", "codestral", "devstral", "pixtral", "ministral")):
        return "mistral"
    if low.startswith("command") or "cohere" in low:
        return "cohere"
    if low.startswith(("gpt-6", "gpt-5", "o1", "o3", "o4")):
        return "openai_responses"
    if any(k in low for k in ("llama-2", "llama2", "alpaca", "vicuna", "gpt-3.5-turbo-instruct")):
        return "legacy_prompt"
    if ":" in low or any(low.startswith(p) for p in ("gemma-4", "llama", "phi")):
        return "ollama"
    if low.startswith("qwen") or "qwen" in low:
        return "qwen"
    return "openai_compatible"


def list_translators() -> list[dict[str, str]]:
    seen: set[type] = set()
    items: list[dict[str, str]] = []
    for key, cls in TRANSLATOR_REGISTRY.items():
        if cls in seen:
            continue
        seen.add(cls)
        items.append(
            {
                "protocol": key,
                "class": cls.__name__,
                "description": getattr(cls, "description", ""),
            }
        )
    return items


__all__ = [
    "ADAPTER_REGISTRY",
    "AnthropicAdapter",
    "AnthropicTranslator",
    "AzureOpenAITranslator",
    "BaseModelTranslator",
    "BaseProviderAdapter",
    "CohereTranslator",
    "DeepSeekTranslator",
    "GeminiNativeAdapter",
    "GeminiNativeTranslator",
    "LLMResponse",
    "LegacyPromptTranslator",
    "MistralTranslator",
    "MoonshotKimiTranslator",
    "OllamaNativeAdapter",
    "OllamaTranslator",
    "OpenAIChatTranslator",
    "OpenAICompatibleAdapter",
    "OpenAIResponsesAdapter",
    "OpenAIResponsesTranslator",
    "PLACEHOLDER_KEYS",
    "QwenTranslator",
    "TRANSLATOR_REGISTRY",
    "ToolCall",
    "XAIGrokTranslator",
    "ZhipuGLMTranslator",
    "detect_protocol_from_model",
    "list_translators",
    "normalize_canonical_messages",
    "parse_fallback_tool_calls",
    "register_translator",
    "sanitize_gemini_schema",
]
