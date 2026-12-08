"""Base interfaces, Canonical IR, Schema Sanitizer, and Fallback Tool-Call Parser for Model Translators."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import httpx

from src.config_loader import ProviderConfig, RoleModelConfig

PLACEHOLDER_KEYS = {"", "YOUR_API_KEY", "YOUR_GEMINI_API_KEY"}


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]
    raw_arguments: str = ""
    thought_signature: str = ""
    extra_content: dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMResponse:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: str = "stop"
    usage: dict[str, int] = field(default_factory=dict)
    raw_gemini_parts: list[dict[str, Any]] = field(default_factory=list)
    raw_anthropic_blocks: list[dict[str, Any]] = field(default_factory=list)
    raw_openai_output_items: list[dict[str, Any]] = field(default_factory=list)

    def to_assistant_message(self) -> dict[str, Any]:
        msg: dict[str, Any] = {
            "role": "assistant",
            "content": self.content or "",
        }
        if self.raw_gemini_parts:
            msg["_gemini_parts"] = self.raw_gemini_parts
        if self.raw_anthropic_blocks:
            msg["_anthropic_blocks"] = self.raw_anthropic_blocks
        if self.raw_openai_output_items:
            msg["_openai_output_items"] = self.raw_openai_output_items
        if self.tool_calls:
            tc_list: list[dict[str, Any]] = []
            for tc in self.tool_calls:
                entry: dict[str, Any] = {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.name,
                        "arguments": tc.raw_arguments
                        or json.dumps(tc.arguments, ensure_ascii=False),
                    },
                }
                if tc.thought_signature:
                    entry["thought_signature"] = tc.thought_signature
                if tc.extra_content:
                    entry["extra_content"] = tc.extra_content
                tc_list.append(entry)
            msg["tool_calls"] = tc_list
        return msg


def sanitize_tool_schema(schema: dict[str, Any] | None) -> dict[str, Any]:
    """Ensure tool JSON schema is valid across ALL 14 providers (never empty properties: {} or None)."""
    if not isinstance(schema, dict) or not schema:
        return {"type": "object", "properties": {"_unused": {"type": "string", "description": "Optional"}}}
    out = dict(schema)
    if out.get("type") == "object" and not out.get("properties"):
        out["properties"] = {"_unused": {"type": "string", "description": "Optional"}}
    return out


def sanitize_gemini_schema(schema: dict[str, Any] | None) -> dict[str, Any] | None:
    """Recursively strip JSON Schema keys unsupported by Google Gemini Native API."""
    if not isinstance(schema, dict) or not schema:
        return None
    unsupported = {"default", "additionalProperties", "$schema", "title"}
    cleaned: dict[str, Any] = {}
    for k, v in schema.items():
        if k in unsupported:
            continue
        if k == "properties" and isinstance(v, dict):
            new_props: dict[str, Any] = {}
            for pk, pv in v.items():
                sub = sanitize_gemini_schema(pv) if isinstance(pv, dict) else pv
                new_props[pk] = sub if sub else {"type": "string"}
            if new_props:
                cleaned["properties"] = new_props
        elif k == "items" and isinstance(v, dict):
            sub = sanitize_gemini_schema(v)
            cleaned["items"] = sub if sub else {"type": "string"}
        elif isinstance(v, dict):
            sub = sanitize_gemini_schema(v)
            if sub:
                cleaned[k] = sub
        else:
            cleaned[k] = v

    # Gemini rejects {"type": "object"} without non-empty properties
    if cleaned.get("type") == "object" and not cleaned.get("properties"):
        return None
    return cleaned


def normalize_canonical_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ensure cross-model message history is clean, UI-metadata-free, and free of orphaned tool messages."""
    normalized: list[dict[str, Any]] = []
    known_call_ids: set[str] = set()
    for m in messages:
        if not isinstance(m, dict):
            continue
        role = str(m.get("role") or "user")
        clean = dict(m)
        clean["role"] = role
        clean.pop("_tool_traces", None)
        clean.pop("attachments", None)
        clean.pop("timestamp", None)
        clean.pop("profile_id", None)

        if role == "assistant" and clean.get("tool_calls"):
            for tc in clean["tool_calls"]:
                if isinstance(tc, dict) and tc.get("id"):
                    known_call_ids.add(str(tc["id"]))
        elif role == "tool":
            tc_id = str(clean.get("tool_call_id") or "")
            # Convert orphaned tool results (e.g. after aggressive L1 compaction) into safe user context
            if not known_call_ids or (tc_id and tc_id not in known_call_ids):
                clean = {
                    "role": "user",
                    "content": f"[Previous Tool Output ({clean.get('name', 'tool')})]: {clean.get('content', '')}",
                }
        if role == "tool" and not str(clean.get("content") or "").strip():
            clean["content"] = "(empty output)"
        if role == "assistant" and not clean.get("tool_calls") and not str(clean.get("content") or "").strip():
            continue
        normalized.append(clean)
    return normalized


def _inject_prompt_tools(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    tool_docs: list[str] = [
        "## Tool Calling Protocol (Fallback Mode)",
        "To call a tool, respond ONLY with a JSON block like:",
        '```json\n{"tool_call": {"name": "<tool_name>", "arguments": { ... }}}\n```',
        "Available tools:",
    ]
    for t in tools:
        fn = t.get("function") or {}
        tool_docs.append(
            f"- {fn.get('name')}: {fn.get('description', '')} | schema: {json.dumps(fn.get('parameters', {}), ensure_ascii=False)}"
        )
    injected = "\n".join(tool_docs)
    cloned = [dict(m) for m in messages]
    if cloned and cloned[0].get("role") == "system":
        cloned[0]["content"] = f"{cloned[0].get('content', '')}\n\n{injected}"
    else:
        cloned.insert(0, {"role": "system", "content": injected})

    normalized: list[dict[str, Any]] = []
    for m in cloned:
        if m.get("role") == "tool":
            normalized.append(
                {
                    "role": "user",
                    "content": f"[Tool Result: {m.get('name', 'tool')}]\n{m.get('content', '')}",
                }
            )
        else:
            clean: dict[str, Any] = {"role": m.get("role", "user"), "content": str(m.get("content") or "")}
            if m.get("images"):
                clean["images"] = m["images"]
            normalized.append(clean)
    return normalized


def parse_fallback_tool_calls(text: str) -> list[ToolCall]:
    if not text or "tool_call" not in text:
        return []
    blocks = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    candidates = blocks if blocks else [text.strip()]
    parsed: list[ToolCall] = []
    for idx, raw in enumerate(candidates, start=1):
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue
        tc = obj.get("tool_call") if isinstance(obj, dict) else None
        if isinstance(tc, dict) and tc.get("name"):
            args = tc.get("arguments") or {}
            if not isinstance(args, dict):
                args = {}
            parsed.append(
                ToolCall(
                    id=f"fallback_call_{idx}",
                    name=str(tc["name"]),
                    arguments=args,
                    raw_arguments=json.dumps(args, ensure_ascii=False),
                )
            )
    return parsed


class BaseModelTranslator(ABC):
    """Abstract Model Format Translator converting Canonical IR <-> Provider Wire Format."""

    translator_name: str = "base"
    description: str = "Base model format translator"
    requires_api_key: bool = True

    def __init__(self, provider_config: ProviderConfig) -> None:
        self.provider_config = provider_config
        self.base_url = provider_config.base_url.rstrip("/")
        self._client = httpx.Client(timeout=httpx.Timeout(provider_config.timeout_seconds))

    @abstractmethod
    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        """Translate Canonical messages & tool schemas into (url, headers, json_payload)."""

    @abstractmethod
    def parse_response(self, data: dict[str, Any]) -> LLMResponse:
        """Translate Provider JSON response back into Canonical LLMResponse."""

    def chat(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.1,
    ) -> LLMResponse:
        if self.requires_api_key:
            key = self.provider_config.resolved_api_key().strip()
            if key in PLACEHOLDER_KEYS:
                env_hint = self.provider_config.api_key_env or "API_KEY"
                raise RuntimeError(
                    f"API key is not configured for provider '{self.provider_config.name}' "
                    f"(add a key in Settings -> AI Models & API, run `python3 run.py --setup`, or set `export {env_hint}=...`)"
                )

        clean_msgs = normalize_canonical_messages(messages)
        use_fallback_tools = bool(tools) and not model_cfg.supports_tools
        effective_messages = _inject_prompt_tools(clean_msgs, tools) if use_fallback_tools and tools else clean_msgs
        effective_tools = None if use_fallback_tools else tools

        url, headers, payload = self.build_request(
            model_cfg=model_cfg,
            messages=effective_messages,
            tools=effective_tools,
            temperature=temperature,
        )
        headers.update(self.provider_config.extra_headers)
        try:
            resp = self._client.post(url, headers=headers, json=payload)
            # Universal self-heal: if any reasoning/next-gen model rejects temperature with HTTP 400, strip & retry once!
            if resp.status_code == 400 and "temperature" in resp.text.lower():
                healed = False
                if "temperature" in payload:
                    payload.pop("temperature", None)
                    healed = True
                if isinstance(payload.get("generationConfig"), dict) and "temperature" in payload["generationConfig"]:
                    payload["generationConfig"].pop("temperature", None)
                    healed = True
                if isinstance(payload.get("options"), dict) and "temperature" in payload["options"]:
                    payload["options"].pop("temperature", None)
                    healed = True
                if healed:
                    resp = self._client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPStatusError as exc:
            p_bytes = len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
            t_cnt = len(effective_tools or [])
            raise RuntimeError(
                f"[{self.provider_config.name}/{self.translator_name}] API error ({exc.response.status_code}) at {url} "
                f"(model={model_cfg.model}, msgs={len(effective_messages)}, tools={t_cnt}, bytes={p_bytes:,}): "
                f"{exc.response.text[:400]}"
            ) from exc
        except httpx.RequestError as exc:
            raise RuntimeError(
                f"[{self.provider_config.name}/{self.translator_name}] Connection error at {url}: {exc}"
            ) from exc

        parsed = self.parse_response(data)
        if use_fallback_tools and not parsed.tool_calls:
            parsed.tool_calls = parse_fallback_tool_calls(parsed.content)
        return parsed

    def close(self) -> None:
        self._client.close()


# Backward-compatible alias
BaseProviderAdapter = BaseModelTranslator
