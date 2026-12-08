"""OpenAI Chat Completions Translator (OpenAI, OpenRouter, DeepSeek, Groq, vLLM, LM Studio, Local Proxy)."""

from __future__ import annotations

import json
from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.base import BaseModelTranslator, LLMResponse, ToolCall


class OpenAIChatTranslator(BaseModelTranslator):
    """Translates Canonical IR <-> OpenAI /chat/completions format with extra_content & image_url support."""

    translator_name = "openai_compatible"
    description = "OpenAI Chat Completions (/chat/completions, Proxies, OpenRouter, DeepSeek, Groq, vLLM)"

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.provider_config.resolved_api_key()}",
            "Content-Type": "application/json",
        }
        clean_msgs: list[dict[str, Any]] = []
        for m in messages:
            role = m.get("role", "user")
            imgs = m.get("images") or []
            if role == "user" and imgs:
                parts: list[dict[str, Any]] = [{"type": "text", "text": str(m.get("content") or "")}]
                for im in imgs:
                    mime = im.get("mime_type", "image/png")
                    b64 = im.get("data", "")
                    if b64:
                        parts.append(
                            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
                        )
                clean_msgs.append({"role": "user", "content": parts})
            else:
                raw_content = m.get("content")
                item: dict[str, Any] = {
                    "role": role,
                    "content": (None if (role == "assistant" and m.get("tool_calls") and not raw_content) else (raw_content or "")),
                }
                if m.get("tool_calls"):
                    clean_tcs: list[dict[str, Any]] = []
                    for tc in m["tool_calls"]:
                        tc_entry: dict[str, Any] = {
                            "id": tc.get("id", "call_1"),
                            "type": tc.get("type", "function"),
                            "function": tc.get("function") or {},
                        }
                        if tc.get("extra_content"):
                            tc_entry["extra_content"] = tc["extra_content"]
                        elif tc.get("thought_signature"):
                            tc_entry["extra_content"] = {
                                "google": {"thought_signature": tc["thought_signature"]}
                            }
                        elif "gemini" in (model_cfg.model or "").lower():
                            tc_entry["extra_content"] = {
                                "google": {"thought_signature": "skip_thought_signature_validator"}
                            }
                        clean_tcs.append(tc_entry)
                    item["tool_calls"] = clean_tcs
                if role == "tool":
                    item["tool_call_id"] = m.get("tool_call_id", "call_1")
                    if m.get("name"):
                        item["name"] = m["name"]
                clean_msgs.append(item)

        # v66 Guard: Gemini OpenAI-compatible proxy strictly rejects requests ending with an assistant/model turn (HTTP 400)
        if clean_msgs and clean_msgs[-1].get("role") == "assistant":
            if clean_msgs[-1].get("tool_calls"):
                clean_msgs[-1] = {
                    "role": "assistant",
                    "content": str(clean_msgs[-1].get("content") or "(ดำเนินการเรียกเครื่องมือ)"),
                }
            clean_msgs.append({"role": "user", "content": "กรุณาดำเนินการต่อและสรุปผลลัพธ์ให้ครบถ้วนครับ"})

        payload: dict[str, Any] = {"model": model_cfg.model, "messages": clean_msgs}
        m_low = (model_cfg.model or "").lower()
        is_reasoning_no_temp = any(
            m_low.startswith(p) or f"/{p}" in m_low
            for p in ("o1", "o3", "o4", "gpt-5", "gpt-6", "deepseek-r1", "deepseek-reasoner", "qwq")
        )
        if model_cfg.supports_temperature and not is_reasoning_no_temp:
            payload["temperature"] = temperature
        if tools:
            clean_tools: list[dict[str, Any]] = []
            for t in tools:
                fn = dict(t.get("function") or {})
                params = fn.get("parameters")
                if isinstance(params, dict) and params.get("type") == "object" and not params.get("properties"):
                    fn["parameters"] = {"type": "object", "properties": {"_unused": {"type": "string", "description": "Optional"}}}
                clean_tools.append({"type": "function", "function": fn})
            payload["tools"] = clean_tools
            payload["tool_choice"] = "auto"
        payload.update(model_cfg.extra_params)
        return url, headers, payload

    def parse_response(self, data: dict[str, Any]) -> LLMResponse:
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError(f"Empty choices in OpenAI response: {data}")
        choice = choices[0]
        message = choice.get("message") or {}
        parsed_calls: list[ToolCall] = []
        for raw_tc in message.get("tool_calls") or []:
            fn = raw_tc.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            if isinstance(raw_args, dict):
                args_dict, raw_args_str = raw_args, json.dumps(raw_args, ensure_ascii=False)
            else:
                raw_args_str = str(raw_args)
                try:
                    args_dict = json.loads(raw_args_str) if raw_args_str.strip() else {}
                except json.JSONDecodeError:
                    args_dict = {"_raw_invalid_json": raw_args_str}
            extra = raw_tc.get("extra_content") or {}
            sig = (
                raw_tc.get("thought_signature")
                or raw_tc.get("thoughtSignature")
                or (extra.get("google") or {}).get("thought_signature")
                or ""
            )
            parsed_calls.append(
                ToolCall(
                    id=raw_tc.get("id") or f"call_{len(parsed_calls) + 1}",
                    name=fn.get("name", ""),
                    arguments=args_dict,
                    raw_arguments=raw_args_str,
                    thought_signature=str(sig),
                    extra_content=dict(extra) if isinstance(extra, dict) else {},
                )
            )
        return LLMResponse(
            content=message.get("content") or "",
            tool_calls=parsed_calls,
            finish_reason=choice.get("finish_reason") or "stop",
            usage=data.get("usage") or {},
        )


OpenAICompatibleAdapter = OpenAIChatTranslator
