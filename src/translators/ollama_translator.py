"""Ollama Native API Translator (/api/chat for local models — no API key required)."""

from __future__ import annotations

import json
from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.base import BaseModelTranslator, LLMResponse, ToolCall


class OllamaTranslator(BaseModelTranslator):
    """Translates Canonical IR <-> Local Ollama /api/chat format."""

    translator_name = "ollama"
    description = "Local Ollama Native API (/api/chat, no API key required, supports images & tools)"
    requires_api_key = False

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        url = f"{self.base_url}/api/chat"
        headers = {"Content-Type": "application/json"}
        ollama_msgs: list[dict[str, Any]] = []
        for m in messages:
            entry: dict[str, Any] = {
                "role": m.get("role", "user"),
                "content": str(m.get("content") or ""),
            }
            if m.get("role") == "assistant" and m.get("tool_calls"):
                ol_tcs: list[dict[str, Any]] = []
                for tc in m["tool_calls"]:
                    fn = tc.get("function") or {}
                    raw_args = fn.get("arguments") or {}
                    if isinstance(raw_args, str):
                        try:
                            args_obj = json.loads(raw_args) if raw_args.strip() else {}
                        except json.JSONDecodeError:
                            args_obj = {}
                    else:
                        args_obj = raw_args if isinstance(raw_args, dict) else {}
                    ol_tcs.append({"function": {"name": fn.get("name", ""), "arguments": args_obj}})
                entry["tool_calls"] = ol_tcs
            imgs = [im["data"] for im in (m.get("images") or []) if im.get("data")]
            if imgs:
                entry["images"] = imgs
            ollama_msgs.append(entry)
        payload: dict[str, Any] = {
            "model": model_cfg.model,
            "messages": ollama_msgs,
            "stream": False,
        }
        if model_cfg.supports_temperature:
            payload["options"] = {"temperature": temperature}
        if tools:
            payload["tools"] = tools
        payload.update(model_cfg.extra_params)
        return url, headers, payload

    def parse_response(self, data: dict[str, Any]) -> LLMResponse:
        msg = data.get("message") or {}
        tool_calls: list[ToolCall] = []
        for raw_tc in msg.get("tool_calls") or []:
            fn = raw_tc.get("function") or {}
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {"_raw_invalid_json": args}
            tool_calls.append(
                ToolCall(
                    id=f"ollama_call_{len(tool_calls) + 1}",
                    name=str(fn.get("name", "")),
                    arguments=args if isinstance(args, dict) else {},
                    raw_arguments=json.dumps(args, ensure_ascii=False),
                )
            )
        return LLMResponse(
            content=str(msg.get("content") or ""),
            tool_calls=tool_calls,
            finish_reason="stop",
            usage={},
        )


OllamaNativeAdapter = OllamaTranslator
