"""Comprehensive Multi-Tier Model Catalog (Legacy, Mid-Tier, Previous-Gen, 2026 Frontier, Local) + Live /models Fetcher."""

from __future__ import annotations

from typing import Any

import httpx

# Covers ALL tiers so users are never limited to only bleeding-edge or only legacy models.
MODEL_CATALOG: list[dict[str, str]] = [
    # --- Google Gemini (All Active & Previous Tiers) ---
    {"model": "gemini-4-hydrogen", "vendor": "Google Gemini", "tier": "2026 Flagship", "protocol": "gemini", "default_url": "https://generativelanguage.googleapis.com/v1beta"},
    {"model": "gemini-4-argon", "vendor": "Google Gemini", "tier": "2026 Flagship", "protocol": "gemini", "default_url": "https://generativelanguage.googleapis.com/v1beta"},
    {"model": "gemini-3.6-flash", "vendor": "Google Gemini", "tier": "Fast / Mid-Tier", "protocol": "gemini", "default_url": "https://generativelanguage.googleapis.com/v1beta"},
    {"model": "gemini-3.5-flash-lite", "vendor": "Google Gemini", "tier": "Budget / Ultra-Fast", "protocol": "gemini", "default_url": "https://generativelanguage.googleapis.com/v1beta"},
    {"model": "gemini-3.1-flash-lite-preview", "vendor": "Google Gemini", "tier": "Budget / Preview Lite", "protocol": "gemini", "default_url": "https://generativelanguage.googleapis.com/v1beta"},
    {"model": "gemini-3-pro", "vendor": "Google Gemini", "tier": "Previous-Gen Pro", "protocol": "gemini", "default_url": "https://generativelanguage.googleapis.com/v1beta"},
    {"model": "gemini-3-flash", "vendor": "Google Gemini", "tier": "Previous-Gen Fast", "protocol": "gemini", "default_url": "https://generativelanguage.googleapis.com/v1beta"},
    {"model": "gemini-2.0-flash", "vendor": "Google Gemini", "tier": "Legacy Fast", "protocol": "gemini", "default_url": "https://generativelanguage.googleapis.com/v1beta"},
    # --- Google Gemini Live API (Real-time Bidirectional Audio / Voice) ---
    {"model": "gemini-4-live", "vendor": "Google Gemini Live", "tier": "2026 Flagship Voice", "protocol": "gemini_live", "default_url": "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"},
    {"model": "gemini-4-live-translate", "vendor": "Google Gemini Live", "tier": "2026 Live Translate", "protocol": "gemini_live", "default_url": "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"},
    {"model": "gemini-3.8-live", "vendor": "Google Gemini Live", "tier": "2026 Flagship Voice", "protocol": "gemini_live", "default_url": "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"},
    {"model": "gemini-3.8-live-extended-thinking", "vendor": "Google Gemini Live", "tier": "Voice + Deep Thinking", "protocol": "gemini_live", "default_url": "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"},
    {"model": "gemini-3.1-flash-live-preview", "vendor": "Google Gemini Live", "tier": "Gemini 3 Flash Live", "protocol": "gemini_live", "default_url": "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"},
    {"model": "gemini-3.5-transcribe-live", "vendor": "Google Gemini Live", "tier": "Realtime STT", "protocol": "gemini_live", "default_url": "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"},
    {"model": "gemini-3.5-live-translate", "vendor": "Google Gemini Live", "tier": "Realtime Voice Translate", "protocol": "gemini_live", "default_url": "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"},

    # --- OpenAI (GPT-6.2, GPT-5, o-series, GPT-4.1, GPT-4o) ---
    {"model": "gpt-realtime-2.1", "vendor": "OpenAI Realtime", "tier": "2026 Flagship Voice", "protocol": "openai_realtime", "default_url": "https://api.openai.com/v1"},
    {"model": "gpt-realtime-2.1-mini", "vendor": "OpenAI Realtime", "tier": "Fast Realtime Voice", "protocol": "openai_realtime", "default_url": "https://api.openai.com/v1"},
    {"model": "gpt-6.2-astra", "vendor": "OpenAI", "tier": "2026 Flagship", "protocol": "openai_responses", "default_url": "https://api.openai.com/v1"},
    {"model": "gpt-6.2-sol", "vendor": "OpenAI", "tier": "2026 Balanced", "protocol": "openai_responses", "default_url": "https://api.openai.com/v1"},
    {"model": "gpt-5", "vendor": "OpenAI", "tier": "Previous-Gen Flagship", "protocol": "openai_responses", "default_url": "https://api.openai.com/v1"},
    {"model": "gpt-5-mini", "vendor": "OpenAI", "tier": "Mid-Tier Fast", "protocol": "openai_responses", "default_url": "https://api.openai.com/v1"},
    {"model": "o3", "vendor": "OpenAI", "tier": "Reasoning", "protocol": "openai_responses", "default_url": "https://api.openai.com/v1"},
    {"model": "o4-mini", "vendor": "OpenAI", "tier": "Fast Reasoning", "protocol": "openai_responses", "default_url": "https://api.openai.com/v1"},
    {"model": "gpt-4.1", "vendor": "OpenAI", "tier": "Classic Coding", "protocol": "openai_compatible", "default_url": "https://api.openai.com/v1"},
    {"model": "gpt-4.1-mini", "vendor": "OpenAI", "tier": "Classic Budget", "protocol": "openai_compatible", "default_url": "https://api.openai.com/v1"},
    {"model": "gpt-4o", "vendor": "OpenAI", "tier": "Legacy Multimodal", "protocol": "openai_compatible", "default_url": "https://api.openai.com/v1"},
    {"model": "gpt-4o-mini", "vendor": "OpenAI", "tier": "Legacy Budget", "protocol": "openai_compatible", "default_url": "https://api.openai.com/v1"},

    # --- Anthropic Claude (3.5, 3.7, 4, 4.5, 5, 5.5, Fable/Mythos 5.2) ---
    {"model": "claude-opus-5-5", "vendor": "Anthropic", "tier": "2026 Flagship", "protocol": "anthropic", "default_url": "https://api.anthropic.com/v1"},
    {"model": "claude-sonnet-5-5", "vendor": "Anthropic", "tier": "2026 Balanced", "protocol": "anthropic", "default_url": "https://api.anthropic.com/v1"},
    {"model": "claude-haiku-5-5", "vendor": "Anthropic", "tier": "2026 Fast/Small", "protocol": "anthropic", "default_url": "https://api.anthropic.com/v1"},
    {"model": "claude-fable-5-2", "vendor": "Anthropic", "tier": "2026 Frontier", "protocol": "anthropic", "default_url": "https://api.anthropic.com/v1"},
    {"model": "claude-sonnet-5", "vendor": "Anthropic", "tier": "Previous-Gen", "protocol": "anthropic", "default_url": "https://api.anthropic.com/v1"},
    {"model": "claude-opus-5", "vendor": "Anthropic", "tier": "Previous-Gen", "protocol": "anthropic", "default_url": "https://api.anthropic.com/v1"},
    {"model": "claude-sonnet-4-5", "vendor": "Anthropic", "tier": "Mid-Tier Classic", "protocol": "anthropic", "default_url": "https://api.anthropic.com/v1"},
    {"model": "claude-haiku-4-5", "vendor": "Anthropic", "tier": "Budget Classic", "protocol": "anthropic", "default_url": "https://api.anthropic.com/v1"},
    {"model": "claude-sonnet-4-20250514", "vendor": "Anthropic", "tier": "Classic 4.0", "protocol": "anthropic", "default_url": "https://api.anthropic.com/v1"},
    {"model": "claude-3-7-sonnet-20250219", "vendor": "Anthropic", "tier": "Legacy 3.7", "protocol": "anthropic", "default_url": "https://api.anthropic.com/v1"},
    {"model": "claude-3-5-sonnet-20241022", "vendor": "Anthropic", "tier": "Legacy 3.5", "protocol": "anthropic", "default_url": "https://api.anthropic.com/v1"},

    # --- xAI Grok ---
    {"model": "grok-4.7", "vendor": "xAI", "tier": "2026 Flagship", "protocol": "xai_grok", "default_url": "https://api.x.ai/v1"},
    {"model": "grok-4.1-fast", "vendor": "xAI", "tier": "Fast / Budget", "protocol": "xai_grok", "default_url": "https://api.x.ai/v1"},
    {"model": "grok-3", "vendor": "xAI", "tier": "Classic", "protocol": "openai_compatible", "default_url": "https://api.x.ai/v1"},
    {"model": "grok-3-mini", "vendor": "xAI", "tier": "Classic Budget", "protocol": "openai_compatible", "default_url": "https://api.x.ai/v1"},

    # --- DeepSeek ---
    {"model": "deepseek-v4", "vendor": "DeepSeek", "tier": "2026 Flagship", "protocol": "deepseek", "default_url": "https://api.deepseek.com/v1"},
    {"model": "deepseek-v4.1-flash", "vendor": "DeepSeek", "tier": "2026 Fast", "protocol": "deepseek", "default_url": "https://api.deepseek.com/v1"},
    {"model": "deepseek-reasoner", "vendor": "DeepSeek", "tier": "Reasoning (R1)", "protocol": "deepseek", "default_url": "https://api.deepseek.com/v1"},
    {"model": "deepseek-chat", "vendor": "DeepSeek", "tier": "Classic V3", "protocol": "deepseek", "default_url": "https://api.deepseek.com/v1"},

    # --- Qwen / Moonshot Kimi / Z.ai GLM ---
    {"model": "qwen3.5-397b-a17b", "vendor": "Alibaba Qwen", "tier": "2026 Flagship", "protocol": "qwen", "default_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"},
    {"model": "qwen3-coder", "vendor": "Alibaba Qwen", "tier": "Coding Specialist", "protocol": "qwen", "default_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"},
    {"model": "qwen-max", "vendor": "Alibaba Qwen", "tier": "Classic Flagship", "protocol": "qwen", "default_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"},
    {"model": "kimi-k3.1-pro", "vendor": "Moonshot Kimi", "tier": "2026 Flagship", "protocol": "moonshot_kimi", "default_url": "https://api.moonshot.ai/v1"},
    {"model": "kimi-k3", "vendor": "Moonshot Kimi", "tier": "2026 Balanced", "protocol": "moonshot_kimi", "default_url": "https://api.moonshot.ai/v1"},
    {"model": "kimi-k2", "vendor": "Moonshot Kimi", "tier": "Classic K2", "protocol": "moonshot_kimi", "default_url": "https://api.moonshot.ai/v1"},
    {"model": "glm-5.3", "vendor": "Z.ai GLM", "tier": "2026 Coding", "protocol": "zhipu_glm", "default_url": "https://api.z.ai/api/paas/v4"},
    {"model": "glm-5.2", "vendor": "Z.ai GLM", "tier": "Previous-Gen", "protocol": "zhipu_glm", "default_url": "https://api.z.ai/api/paas/v4"},
    {"model": "glm-4.5", "vendor": "Z.ai GLM", "tier": "Classic", "protocol": "zhipu_glm", "default_url": "https://api.z.ai/api/paas/v4"},

    # --- Mistral & Cohere ---
    {"model": "devstral-2-123b-instruct-2512", "vendor": "Mistral AI", "tier": "2026 Coding", "protocol": "mistral", "default_url": "https://api.mistral.ai/v1"},
    {"model": "codestral-latest", "vendor": "Mistral AI", "tier": "Fast Coding", "protocol": "mistral", "default_url": "https://api.mistral.ai/v1"},
    {"model": "mistral-large-latest", "vendor": "Mistral AI", "tier": "Flagship", "protocol": "mistral", "default_url": "https://api.mistral.ai/v1"},
    {"model": "command-a-03-2025", "vendor": "Cohere", "tier": "Flagship", "protocol": "cohere", "default_url": "https://api.cohere.com/v2"},
    {"model": "command-r-plus", "vendor": "Cohere", "tier": "Classic", "protocol": "cohere", "default_url": "https://api.cohere.com/v2"},

    # --- Local / Open-Weight (Ollama / LM Studio / vLLM) ---
    {"model": "qwen3:8b", "vendor": "Ollama Local", "tier": "Local Fast", "protocol": "ollama", "default_url": "http://127.0.0.1:11434"},
    {"model": "qwen2.5-coder:7b", "vendor": "Ollama Local", "tier": "Local Classic Coder", "protocol": "ollama", "default_url": "http://127.0.0.1:11434"},
    {"model": "gemma-4-26b-a4b-it", "vendor": "Ollama Local", "tier": "Local 2026 Gemma 4", "protocol": "ollama", "default_url": "http://127.0.0.1:11434"},
    {"model": "llama-3.3-70b-versatile", "vendor": "Meta / Groq", "tier": "Open-Weight Classic", "protocol": "openai_compatible", "default_url": "https://api.groq.com/openai/v1"},
    {"model": "llama-2-13b-chat", "vendor": "Legacy Local", "tier": "Legacy Non-Tool", "protocol": "legacy_prompt", "default_url": "http://127.0.0.1:1234/v1"},
]


def fetch_remote_models(
    protocol: str,
    base_url: str,
    api_key: str = "",
    timeout_seconds: int = 12,
) -> list[str]:
    """Live-fetch available model IDs directly from a user's Proxy, Ollama, Gemini, OpenAI, or OpenRouter endpoint."""
    proto = (protocol or "openai_compatible").strip().lower()
    base = (base_url or "").strip().rstrip("/")
    if not base:
        raise ValueError("กรุณาใส่ Base URL / Endpoint ก่อนดึงรายชื่อโมเดล")

    headers: dict[str, str] = {"Accept": "application/json"}
    if proto == "ollama":
        url = f"{base}/api/tags"
        resp = httpx.get(url, headers=headers, timeout=timeout_seconds)
        resp.raise_for_status()
        return sorted({str(m.get("name", "")) for m in (resp.json().get("models") or []) if m.get("name")})

    if proto == "gemini":
        url = f"{base}/models"
        if api_key:
            headers["x-goog-api-key"] = api_key
        resp = httpx.get(url, headers=headers, timeout=timeout_seconds)
        resp.raise_for_status()
        out = []
        for m in resp.json().get("models") or []:
            name = str(m.get("name", ""))
            if name.startswith("models/"):
                name = name[len("models/") :]
            if name:
                out.append(name)
        return sorted(set(out))

    # OpenAI-compatible / Proxy / OpenRouter / Anthropic / DeepSeek / Mistral / xAI / Kimi / GLM
    url = f"{base}/models"
    if proto == "anthropic":
        if api_key:
            headers["x-api-key"] = api_key
        headers["anthropic-version"] = "2023-06-01"
    elif api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    resp = httpx.get(url, headers=headers, timeout=timeout_seconds)
    resp.raise_for_status()
    data = resp.json()
    raw_list = data.get("data") or data.get("models") or []
    return sorted({str(item.get("id") or item.get("name") or "") for item in raw_list if isinstance(item, dict) and (item.get("id") or item.get("name"))})
