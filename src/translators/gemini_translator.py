"""Google Gemini Native Translator (v1beta / Gemini 2.x / Gemini 3.x with thoughtSignature & schema sanitizer)."""

from __future__ import annotations

import json
from typing import Any

from src.config_loader import RoleModelConfig
from src.translators.base import (
    BaseModelTranslator,
    LLMResponse,
    ToolCall,
    sanitize_gemini_schema,
)


class GeminiNativeTranslator(BaseModelTranslator):
    """Translates Canonical IR <-> Google Gemini Native generateContent format."""

    translator_name = "gemini"
    description = "Google Gemini Native (v1beta, Gemini 2.x/3.x thoughtSignature, schema sanitizer, inlineData)"

    def build_request(
        self,
        model_cfg: RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        url = f"{self.base_url}/models/{model_cfg.model}:generateContent"
        headers = {
            "x-goog-api-key": self.provider_config.resolved_api_key(),
            "Content-Type": "application/json",
        }
        system_parts: list[str] = []
        contents: list[dict[str, Any]] = []
        call_id_to_name: dict[str, str] = {}

        for msg in messages:
            role = msg.get("role")
            if role == "system":
                system_parts.append(str(msg.get("content") or ""))
            elif role == "assistant":
                for _tc in msg.get("tool_calls") or []:
                    _fn = (_tc.get("function") or {}) if isinstance(_tc, dict) else {}
                    if _tc.get("id") and _fn.get("name"):
                        call_id_to_name[str(_tc["id"])] = str(_fn["name"])
                raw_parts = msg.get("_gemini_parts")
                if isinstance(raw_parts, list) and raw_parts:
                    contents.append({"role": "model", "parts": raw_parts})
                else:
                    parts: list[dict[str, Any]] = []
                    if msg.get("content"):
                        parts.append({"text": str(msg["content"])})
                    for tc in msg.get("tool_calls") or []:
                        fn = tc.get("function") or {}
                        try:
                            args = json.loads(fn.get("arguments") or "{}")
                        except json.JSONDecodeError:
                            args = {}
                        fc_part: dict[str, Any] = {
                            "functionCall": {"name": fn.get("name", ""), "args": args}
                        }
                        sig = (
                            tc.get("thought_signature")
                            or tc.get("thoughtSignature")
                            or ((tc.get("extra_content") or {}).get("google") or {}).get("thought_signature")
                            or "skip_thought_signature_validator"
                        )
                        fc_part["thoughtSignature"] = str(sig)
                        parts.append(fc_part)
                    contents.append({"role": "model", "parts": parts or [{"text": ""}]})
            elif role == "tool":
                fr_part = {
                    "functionResponse": {
                        "name": msg.get("name") or call_id_to_name.get(str(msg.get("tool_call_id") or ""), "tool"),
                        "response": {"result": str(msg.get("content") or "")},
                    }
                }
                # Group consecutive tool responses into a single Gemini user turn
                if (
                    contents
                    and contents[-1]["role"] == "user"
                    and any("functionResponse" in p for p in contents[-1]["parts"])
                ):
                    contents[-1]["parts"].append(fr_part)
                else:
                    contents.append({"role": "user", "parts": [fr_part]})
            else:
                u_parts: list[dict[str, Any]] = [{"text": str(msg.get("content") or "")}]
                for im in msg.get("images") or []:
                    if im.get("data"):
                        u_parts.append(
                            {
                                "inlineData": {
                                    "mimeType": im.get("mime_type", "image/png"),
                                    "data": im["data"],
                                }
                            }
                        )
                if (
                    contents
                    and contents[-1]["role"] == "user"
                    and not any("functionResponse" in p for p in contents[-1]["parts"])
                ):
                    contents[-1]["parts"].extend(u_parts)
                else:
                    contents.append({"role": "user", "parts": u_parts})

        # v66 Guard: Gemini Native API strictly rejects requests ending with a model turn (HTTP 400)
        if contents and contents[-1].get("role") == "model":
            contents.append({"role": "user", "parts": [{"text": "กรุณาดำเนินการต่อและสรุปผลลัพธ์ให้ครบถ้วนครับ"}]})

        payload: dict[str, Any] = {"contents": contents}
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
        if model_cfg.supports_temperature:
            payload["generationConfig"] = {"temperature": temperature}
        if tools:
            declarations: list[dict[str, Any]] = []
            for t in tools:
                fn = t["function"]
                decl: dict[str, Any] = {
                    "name": fn["name"],
                    "description": fn.get("description", ""),
                }
                clean_params = sanitize_gemini_schema(fn.get("parameters"))
                if clean_params:
                    decl["parameters"] = clean_params
                declarations.append(decl)
            payload["tools"] = [{"functionDeclarations": declarations}]
        payload.update(model_cfg.extra_params)
        return url, headers, payload

    def parse_response(self, data: dict[str, Any]) -> LLMResponse:
        candidates = data.get("candidates") or []
        if not candidates:
            block_reason = (data.get("promptFeedback") or {}).get("blockReason", "UNKNOWN")
            return LLMResponse(
                content=f"(Gemini blocked or returned empty response: {block_reason})",
                finish_reason=str(block_reason),
            )
        cand = candidates[0]
        content_obj = cand.get("content") or {}
        raw_parts = list(content_obj.get("parts") or [])
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for part in raw_parts:
            if "text" in part and not part.get("thought"):
                text_parts.append(str(part["text"]))
            elif "functionCall" in part:
                fc = part["functionCall"]
                args = fc.get("args") or {}
                sig = str(part.get("thoughtSignature") or part.get("thought_signature") or "")
                tool_calls.append(
                    ToolCall(
                        id=f"gemini_call_{len(tool_calls) + 1}",
                        name=str(fc.get("name", "")),
                        arguments=args if isinstance(args, dict) else {},
                        raw_arguments=json.dumps(args, ensure_ascii=False),
                        thought_signature=sig,
                    )
                )
        return LLMResponse(
            content="\n".join(text_parts).strip(),
            tool_calls=tool_calls,
            finish_reason=str(cand.get("finishReason") or "STOP"),
            usage=data.get("usageMetadata") or {},
            raw_gemini_parts=raw_parts,
        )


GeminiNativeAdapter = GeminiNativeTranslator
