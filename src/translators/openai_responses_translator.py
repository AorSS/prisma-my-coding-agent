"""OpenAI Responses API Translator (/responses for reasoning & next-gen OpenAI models)."""

from __future__ import annotations

import json
from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.base import BaseModelTranslator, LLMResponse, ToolCall, sanitize_tool_schema


class OpenAIResponsesTranslator(BaseModelTranslator):
    """Translates Canonical IR <-> OpenAI /responses API format."""

    translator_name = "openai_responses"
    description = "OpenAI Responses API (/responses — GPT-6.2 Astra/Sol, GPT-5, o3/o4 with reasoning passthrough & no-temperature guard)"

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        url = f"{self.base_url}/responses"
        headers = {
            "Authorization": f"Bearer {self.provider_config.resolved_api_key()}",
            "Content-Type": "application/json",
        }
        instructions = ""
        input_items: list[dict[str, Any]] = []
        for msg in messages:
            role = msg.get("role")
            if role == "system":
                instructions = (instructions + "\n\n" + str(msg.get("content") or "")).strip()
            elif role == "assistant" and isinstance(msg.get("_openai_output_items"), list) and msg["_openai_output_items"]:
                # Preserve GPT-6.2 encrypted reasoning + function_call items verbatim
                input_items.extend(msg["_openai_output_items"])
            elif role == "assistant" and msg.get("tool_calls"):
                if msg.get("content"):
                    input_items.append({"role": "assistant", "content": str(msg["content"])})
                for tc in msg.get("tool_calls") or []:
                    fn = tc.get("function") or {}
                    input_items.append(
                        {
                            "type": "function_call",
                            "call_id": tc.get("id", "call_1"),
                            "name": fn.get("name", ""),
                            "arguments": str(fn.get("arguments") or "{}"),
                        }
                    )
            elif role == "tool":
                input_items.append(
                    {
                        "type": "function_call_output",
                        "call_id": msg.get("tool_call_id", "call_1"),
                        "output": str(msg.get("content") or ""),
                    }
                )
            else:
                input_items.append({"role": role, "content": str(msg.get("content") or "")})

        payload: dict[str, Any] = {"model": model_cfg.model, "input": input_items}
        if instructions:
            payload["instructions"] = instructions
        low_m = (model_cfg.model or "").lower()
        is_no_temp = low_m.startswith(("gpt-6", "gpt-5", "o1", "o3", "o4"))
        if model_cfg.supports_temperature and not is_no_temp:
            payload["temperature"] = temperature
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "name": t["function"]["name"],
                    "description": t["function"].get("description", ""),
                    "parameters": t["function"].get(
                        "parameters", {"type": "object", "properties": {}}
                    ),
                }
                for t in tools
            ]
        payload.update(model_cfg.extra_params)
        return url, headers, payload

    def parse_response(self, data: dict[str, Any]) -> LLMResponse:
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for item in data.get("output") or []:
            itype = item.get("type")
            if itype == "message":
                for block in item.get("content") or []:
                    if block.get("type") in ("output_text", "text"):
                        text_parts.append(str(block.get("text", "")))
            elif itype == "function_call":
                raw_args = str(item.get("arguments") or "{}")
                try:
                    args_dict = json.loads(raw_args)
                except json.JSONDecodeError:
                    args_dict = {"_raw_invalid_json": raw_args}
                tool_calls.append(
                    ToolCall(
                        id=str(
                            item.get("call_id")
                            or item.get("id")
                            or f"call_{len(tool_calls) + 1}"
                        ),
                        name=str(item.get("name", "")),
                        arguments=args_dict,
                        raw_arguments=raw_args,
                    )
                )
        if not text_parts and data.get("output_text"):
            text_parts.append(str(data["output_text"]))
        raw_out = [it for it in (data.get("output") or []) if isinstance(it, dict) and it.get("type") in ("reasoning", "function_call", "message")]
        return LLMResponse(
            content="\n".join(text_parts).strip(),
            tool_calls=tool_calls,
            finish_reason=str(data.get("status") or "stop"),
            usage=data.get("usage") or {},
            raw_openai_output_items=raw_out,
        )


OpenAIResponsesAdapter = OpenAIResponsesTranslator
