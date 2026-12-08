"""Anthropic Claude Native Messages API Translator (/messages with tool_use, thinking blocks & images)."""

from __future__ import annotations

import json
from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.base import BaseModelTranslator, LLMResponse, ToolCall, sanitize_tool_schema


class AnthropicTranslator(BaseModelTranslator):
    """Translates Canonical IR <-> Anthropic Claude /messages API format."""

    translator_name = "anthropic"
    description = "Anthropic Claude (Opus/Sonnet/Haiku 5.5, Fable/Mythos 5.2 — auto 2026-10-21 header & no-temperature guard)"

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        url = f"{self.base_url}/messages"
        low_m = (model_cfg.model or "").lower()
        is_modern_claude = any(k in low_m for k in ("-5", "5.", "4-7", "4.7", "fable", "mythos"))
        api_ver = "2026-10-21" if is_modern_claude else "2023-06-01"
        headers = {
            "x-api-key": self.provider_config.resolved_api_key(),
            "anthropic-version": api_ver,
            "Content-Type": "application/json",
        }
        system_parts: list[str] = []
        anthropic_msgs: list[dict[str, Any]] = []

        for msg in messages:
            role = msg.get("role")
            if role == "system":
                system_parts.append(str(msg.get("content") or ""))
            elif role == "assistant":
                raw_blocks = msg.get("_anthropic_blocks")
                if isinstance(raw_blocks, list) and raw_blocks:
                    anthropic_msgs.append({"role": "assistant", "content": raw_blocks})
                else:
                    blocks: list[dict[str, Any]] = []
                    if msg.get("content"):
                        blocks.append({"type": "text", "text": str(msg["content"])})
                    for tc in msg.get("tool_calls") or []:
                        fn = tc.get("function") or {}
                        try:
                            inp = json.loads(fn.get("arguments") or "{}")
                        except json.JSONDecodeError:
                            inp = {}
                        blocks.append(
                            {
                                "type": "tool_use",
                                "id": tc.get("id", "toolu_1"),
                                "name": fn.get("name", ""),
                                "input": inp,
                            }
                        )
                    anthropic_msgs.append({"role": "assistant", "content": blocks or ""})
            elif role == "tool":
                tr_block = {
                    "type": "tool_result",
                    "tool_use_id": msg.get("tool_call_id", "toolu_1"),
                    "content": str(msg.get("content") or ""),
                }
                # Group consecutive tool_result blocks into one user turn (required by Anthropic)
                if (
                    anthropic_msgs
                    and anthropic_msgs[-1]["role"] == "user"
                    and isinstance(anthropic_msgs[-1]["content"], list)
                    and any(b.get("type") == "tool_result" for b in anthropic_msgs[-1]["content"])
                ):
                    anthropic_msgs[-1]["content"].append(tr_block)
                else:
                    anthropic_msgs.append({"role": "user", "content": [tr_block]})
            else:
                imgs = msg.get("images") or []
                if imgs:
                    u_blocks: list[dict[str, Any]] = [
                        {"type": "text", "text": str(msg.get("content") or "")}
                    ]
                    for im in imgs:
                        if im.get("data"):
                            u_blocks.append(
                                {
                                    "type": "image",
                                    "source": {
                                        "type": "base64",
                                        "media_type": im.get("mime_type", "image/png"),
                                        "data": im["data"],
                                    },
                                }
                            )
                    anthropic_msgs.append({"role": "user", "content": u_blocks})
                else:
                    txt_val = str(msg.get("content") or "")
                    if (
                        anthropic_msgs
                        and anthropic_msgs[-1]["role"] == "user"
                        and isinstance(anthropic_msgs[-1]["content"], str)
                    ):
                        anthropic_msgs[-1]["content"] += "\n\n" + txt_val
                    else:
                        anthropic_msgs.append({"role": "user", "content": txt_val})

        payload: dict[str, Any] = {
            "model": model_cfg.model,
            "max_tokens": model_cfg.max_tokens,
            "messages": anthropic_msgs,
        }
        if system_parts:
            payload["system"] = "\n\n".join(system_parts)
        # Anthropic API version 2026-10-21 (Claude 4.7/5.x) rejects temperature/top_p/top_k with HTTP 400
        if model_cfg.supports_temperature and not is_modern_claude:
            payload["temperature"] = temperature
        if tools:
            payload["tools"] = [
                {
                    "name": t["function"]["name"],
                    "description": t["function"].get("description", ""),
                    "input_schema": t["function"].get(
                        "parameters", {"type": "object", "properties": {}}
                    ),
                }
                for t in tools
            ]
        payload.update(model_cfg.extra_params)
        if is_modern_claude:
            for forbidden in ("temperature", "top_p", "top_k"):
                payload.pop(forbidden, None)
        return url, headers, payload

    def parse_response(self, data: dict[str, Any]) -> LLMResponse:
        raw_blocks = list(data.get("content") or [])
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for block in raw_blocks:
            btype = block.get("type")
            if btype == "text":
                text_parts.append(str(block.get("text", "")))
            elif btype == "tool_use":
                inp = block.get("input") or {}
                tool_calls.append(
                    ToolCall(
                        id=str(block.get("id") or f"toolu_{len(tool_calls) + 1}"),
                        name=str(block.get("name", "")),
                        arguments=inp if isinstance(inp, dict) else {},
                        raw_arguments=json.dumps(inp, ensure_ascii=False),
                    )
                )
        return LLMResponse(
            content="\n".join(text_parts).strip(),
            tool_calls=tool_calls,
            finish_reason=str(data.get("stop_reason") or "stop"),
            usage=data.get("usage") or {},
            raw_anthropic_blocks=raw_blocks,
        )


AnthropicAdapter = AnthropicTranslator
