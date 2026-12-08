"""Cohere v2 Chat API Translator (/v2/chat — Command R / Command R+ / Command A)."""

from __future__ import annotations

import json
from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.base import BaseModelTranslator, LLMResponse, ToolCall


class CohereTranslator(BaseModelTranslator):
    """Translates Canonical IR <-> Cohere v2 /chat API format."""

    translator_name = "cohere"
    description = "Cohere v2 Chat API (/v2/chat — Command R / Command R+ / Command A)"

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        url = f"{self.base_url}/chat"
        headers = {
            "Authorization": f"Bearer {self.provider_config.resolved_api_key()}",
            "Content-Type": "application/json",
        }
        cohere_msgs: list[dict[str, Any]] = []
        for m in messages:
            role = m.get("role", "user")
            if role == "tool":
                cohere_msgs.append(
                    {
                        "role": "tool",
                        "tool_call_id": m.get("tool_call_id", "call_1"),
                        "content": str(m.get("content") or ""),
                    }
                )
            elif role == "assistant" and m.get("tool_calls"):
                cohere_msgs.append(
                    {
                        "role": "assistant",
                        "tool_calls": m["tool_calls"],
                        "content": str(m.get("content") or ""),
                    }
                )
            else:
                cohere_msgs.append({"role": role, "content": str(m.get("content") or "")})

        payload: dict[str, Any] = {"model": model_cfg.model, "messages": cohere_msgs}
        if model_cfg.supports_temperature:
            payload["temperature"] = temperature
        if tools:
            payload["tools"] = tools
        payload.update(model_cfg.extra_params)
        return url, headers, payload

    def parse_response(self, data: dict[str, Any]) -> LLMResponse:
        msg = data.get("message") or {}
        text_parts: list[str] = []
        for item in msg.get("content") or []:
            if isinstance(item, dict) and item.get("type") == "text":
                text_parts.append(str(item.get("text", "")))
            elif isinstance(item, str):
                text_parts.append(item)
        tool_calls: list[ToolCall] = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function") or {}
            raw_args = str(fn.get("arguments") or "{}")
            try:
                args = json.loads(raw_args) if raw_args.strip() else {}
            except json.JSONDecodeError:
                args = {"_raw_invalid_json": raw_args}
            tool_calls.append(
                ToolCall(
                    id=str(tc.get("id") or f"cohere_call_{len(tool_calls) + 1}"),
                    name=str(fn.get("name", "")),
                    arguments=args if isinstance(args, dict) else {},
                    raw_arguments=raw_args,
                )
            )
        return LLMResponse(
            content="\n".join(text_parts).strip(),
            tool_calls=tool_calls,
            finish_reason=str(data.get("finish_reason") or "COMPLETE"),
            usage=data.get("usage") or {},
        )
