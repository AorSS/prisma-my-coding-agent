"""Multi-Provider LLM Router backed by Modular Model Format Translators (src/translators/)."""

from __future__ import annotations

import logging
import os
import time
from typing import Any

from src.ops.ai_governance import BudgetGuardrail, scrub_pii_and_secrets
from src.ops.metrics import GLOBAL_METRICS
from src.ops.resilience import CircuitBreaker, DeadLetterQueue
from src.ops.trace_context import get_request_id

_logger = logging.getLogger('prisma.llm_client')

from src.config_loader import APIConfig, AppConfig, ProviderConfig, RoleModelConfig
from src.core.key_router import GLOBAL_KEY_ROUTER
from src.translators import (
    ADAPTER_REGISTRY,
    AnthropicAdapter,
    AnthropicTranslator,
    BaseModelTranslator,
    BaseProviderAdapter,
    GeminiNativeAdapter,
    GeminiNativeTranslator,
    LLMResponse,
    OllamaNativeAdapter,
    OllamaTranslator,
    OpenAIChatTranslator,
    OpenAICompatibleAdapter,
    OpenAIResponsesAdapter,
    OpenAIResponsesTranslator,
    PLACEHOLDER_KEYS,
    TRANSLATOR_REGISTRY,
    ToolCall,
    detect_protocol_from_model,
    list_translators,
    parse_fallback_tool_calls,
    register_translator,
    sanitize_gemini_schema,
)


def register_adapter(adapter_type: str, adapter_cls: type[BaseModelTranslator]) -> None:
    register_translator(adapter_type, adapter_cls)


class LLMClient:
    """Multi-Provider Router delegating wire translation to modular src/translators/ modules."""

    def __init__(self, config: AppConfig | APIConfig, profile_id: str | None = None, library_provider: Any = None) -> None:
        self._adapters: dict[str, BaseModelTranslator] = {}
        self._breakers: dict[str, CircuitBreaker] = {}
        self.budget_guardrail: BudgetGuardrail | None = None
        self.dlq: DeadLetterQueue = DeadLetterQueue(max_items=200)
        self.scrub_pii: bool = False
        self._profile_id: str | None = profile_id
        self._library_provider = library_provider
        self.last_used_model: str = ""
        self.last_used_provider: str = ""
        if isinstance(config, AppConfig):
            self.app_config: AppConfig | None = config
            self.default_provider = config.default_provider
            for name, pcfg in config.providers.items():
                self._adapters[name] = self._build_adapter(pcfg)
        else:
            self.app_config = None
            self.default_provider = "local_proxy"
            pcfg = ProviderConfig(
                name="local_proxy",
                type="openai_compatible",
                base_url=config.base_url,
                api_key=config.api_key,
                timeout_seconds=config.timeout_seconds,
            )
            self._adapters["local_proxy"] = self._build_adapter(pcfg)

    @property
    def config(self) -> AppConfig | None:
        return self.app_config

    @staticmethod
    def _build_adapter(pcfg: ProviderConfig) -> BaseModelTranslator:
        cls = TRANSLATOR_REGISTRY.get(pcfg.type.lower())
        if cls is None:
            raise ValueError(
                f"Unknown translator protocol '{pcfg.type}'. Registered protocols: {sorted(TRANSLATOR_REGISTRY.keys())}"
            )
        return cls(pcfg)

    def reload_config(self, config: AppConfig) -> None:
        """Rebuild provider adapters cleanly when config.yaml hot-reloads (updates API key, base URL, and timeout live)."""
        self.app_config = config
        self.default_provider = config.default_provider
        req_timeout = int(getattr(getattr(config, "flow", None), "request_timeout_seconds", 120))
        new_adapters: dict[str, BaseModelTranslator] = {}
        for name, pcfg in config.providers.items():
            eff_cfg = ProviderConfig(
                name=pcfg.name,
                type=pcfg.type,
                base_url=pcfg.base_url,
                api_key=pcfg.api_key,
                api_key_env=pcfg.api_key_env,
                timeout_seconds=max(20, min(300, req_timeout)),
                extra_headers=dict(pcfg.extra_headers),
            )
            new_adapters[name] = self._build_adapter(eff_cfg)
        old_adapters = self._adapters
        self._adapters = new_adapters
        for old in old_adapters.values():
            try:
                old.close()
            except Exception:
                pass

    def get_adapter(self, provider_name: str | None = None) -> BaseModelTranslator:
        key = provider_name or self.default_provider
        if key not in self._adapters:
            raise ValueError(
                f"Provider '{key}' not configured. Available: {sorted(self._adapters.keys())}"
            )
        return self._adapters[key]

    def chat(
        self,
        model: str | RoleModelConfig,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.1,
    ) -> LLMResponse:
        if isinstance(model, RoleModelConfig):
            model_cfg = model
        else:
            if ":" in model and model.split(":", 1)[0] in self._adapters:
                prov, mod = model.split(":", 1)
                model_cfg = RoleModelConfig(provider=prov, model=mod)
            else:
                model_cfg = RoleModelConfig(provider=self.default_provider, model=model)
        adapter = self.get_adapter(model_cfg.provider)
        # 1. Budget Guardrail enforcement (when attached)
        scope_id = model_cfg.provider or "default"
        if self.budget_guardrail is not None:
            bstat = self.budget_guardrail.check_budget(scope_id)
            if not bstat.get("allowed", True):
                GLOBAL_METRICS.inc("prisma_llm_budget_blocked_total")
                raise RuntimeError(f"Daily AI budget limit exceeded for '{scope_id}' ({bstat.get('utilization_pct')}%)")

        # 2. Optional PII/Secret Scrubbing before external dispatch
        dispatch_messages = messages
        if self.scrub_pii or os.environ.get("PRISMA_SCRUB_PII", "").strip().lower() in ("1", "true", "yes"):
            cleaned_msgs: list[dict[str, Any]] = []
            for m in messages:
                if isinstance(m, dict) and isinstance(m.get("content"), str):
                    scrubbed, counts = scrub_pii_and_secrets(m["content"])
                    if counts:
                        GLOBAL_METRICS.inc("prisma_pii_redactions_total", sum(counts.values()))
                    nm = dict(m)
                    nm["content"] = scrubbed
                    cleaned_msgs.append(nm)
                else:
                    cleaned_msgs.append(m)
            dispatch_messages = cleaned_msgs

        # 3. Per-provider CircuitBreaker + Metrics + DLQ capture
        breaker = self._breakers.get(scope_id)
        if breaker is None:
            breaker = CircuitBreaker(name=f"llm:{scope_id}", failure_threshold=5, recovery_seconds=30.0)
            self._breakers[scope_id] = breaker

        # 3b. Multi-Key & Saved-Model Capability Loop + Fallback Chain
        routing_scope = getattr(model_cfg, "profile_id", None) or self._profile_id or "__core__"
        routing = GLOBAL_KEY_ROUTER.get_routing(routing_scope)
        cap_rt = GLOBAL_KEY_ROUTER.get_capability_routing(routing_scope, "chat")
        lib_models: list[dict[str, Any]] = []
        if callable(self._library_provider):
            try:
                lib_models = list(self._library_provider("chat") or [])
            except Exception:
                lib_models = []
        lib_cands = GLOBAL_KEY_ROUTER.select_capability_candidates(routing_scope, "chat", lib_models) if lib_models else []
        p_keys = routing.get("primary_key_ids") or []
        fb_chain = routing.get("fallbacks") or []
        if lib_cands or p_keys or fb_chain:
            candidates: list[tuple[BaseModelTranslator, RoleModelConfig, str | None, bool]] = []
            mode = cap_rt.get("rotation_mode") or "priority"
            if lib_cands:
                for lc in lib_cands:
                    sm = lc["model_entry"]
                    m_prov = str(sm.get("provider") or model_cfg.provider).strip()
                    m_name = str(sm.get("model") or model_cfg.model).strip()
                    base_pcfg = self.app_config.providers.get(m_prov) if isinstance(self.app_config, AppConfig) else None
                    kentry = lc.get("key_entry") or {}
                    eff_ak = str(lc.get("api_key") or (base_pcfg.resolved_api_key() if base_pcfg and hasattr(base_pcfg, "resolved_api_key") else getattr(base_pcfg, "api_key", "")) or "").strip()
                    k_proto = str(sm.get("protocol_type") or kentry.get("protocol_type") or (base_pcfg.type if base_pcfg else detect_protocol_from_model(m_name))).strip()
                    k_url = str(sm.get("base_url") or kentry.get("base_url") or (base_pcfg.base_url if base_pcfg else "")).strip()
                    if k_proto == "gemini" and k_url and ("127.0.0.1" in k_url or "localhost" in k_url) and k_url.rstrip("/").endswith("/v1") and "generativelanguage.googleapis.com" not in k_url:
                        k_proto = "openai_compatible"
                    dyn_pcfg = ProviderConfig(
                        name=f"{m_prov}:{lc['tracker_id']}",
                        type=k_proto,
                        base_url=k_url,
                        api_key=eff_ak,
                        timeout_seconds=base_pcfg.timeout_seconds if base_pcfg else 120,
                    )
                    dyn_mcfg = RoleModelConfig(provider=m_prov, model=m_name, supports_tools=model_cfg.supports_tools)
                    candidates.append((self._build_adapter(dyn_pcfg), dyn_mcfg, lc["tracker_id"], False))
            elif p_keys:
                ordered = GLOBAL_KEY_ROUTER.select_ordered_keys(p_keys, mode=mode, cursor_scope=f"chat:{routing_scope}:{model_cfg.model}")
                base_pcfg = self.app_config.providers.get(model_cfg.provider) if isinstance(self.app_config, AppConfig) else None
                for kentry in ordered:
                    k_prov = kentry.get("provider") or model_cfg.provider
                    k_proto = kentry.get("protocol_type") or (base_pcfg.type if base_pcfg else "gemini")
                    k_url = kentry.get("base_url") or (base_pcfg.base_url if base_pcfg else "")
                    dyn_pcfg = ProviderConfig(
                        name=f"{k_prov}:{kentry['id']}",
                        type=k_proto,
                        base_url=k_url,
                        api_key=kentry["api_key"],
                        timeout_seconds=base_pcfg.timeout_seconds if base_pcfg else 120,
                    )
                    candidates.append((self._build_adapter(dyn_pcfg), model_cfg, kentry["id"], False))
            if not candidates:
                candidates.append((adapter, model_cfg, None, False))
            for fb in fb_chain:
                fb_prov = fb.get("provider") or model_cfg.provider
                fb_mod = fb.get("model") or ""
                if not fb_mod:
                    continue
                fb_cfg = RoleModelConfig(provider=fb_prov, model=fb_mod, supports_tools=model_cfg.supports_tools)
                fb_kid = fb.get("key_id") or ""
                fb_kentry = GLOBAL_KEY_ROUTER.get_key_entry(fb_kid) if fb_kid else None
                if fb_kentry and fb_kentry.get("api_key"):
                    base_fb = self.app_config.providers.get(fb_prov) if isinstance(self.app_config, AppConfig) else None
                    dyn_fb = ProviderConfig(
                        name=f"{fb_prov}:{fb_kentry['id']}",
                        type=fb.get("protocol_type") or fb_kentry.get("protocol_type") or (base_fb.type if base_fb else detect_protocol_from_model(fb_mod)),
                        base_url=fb.get("base_url") or fb_kentry.get("base_url") or (base_fb.base_url if base_fb else ""),
                        api_key=fb_kentry["api_key"],
                        timeout_seconds=base_fb.timeout_seconds if base_fb else 120,
                    )
                    candidates.append((self._build_adapter(dyn_fb), fb_cfg, fb_kentry["id"], True))
                elif fb_prov in self._adapters:
                    candidates.append((self._adapters[fb_prov], fb_cfg, None, True))

            last_exc: Exception | None = None
            resp = None
            for cand_adapter, cand_cfg, cand_kid, is_fb in candidates:
                mlabel = f"{cand_cfg.provider}:{cand_cfg.model}"
                try:
                    resp = cand_adapter.chat(
                        model_cfg=cand_cfg,
                        messages=dispatch_messages,
                        tools=tools,
                        temperature=temperature,
                    )
                    self.last_used_model = cand_cfg.model
                    self.last_used_provider = cand_cfg.provider
                    GLOBAL_KEY_ROUTER.record_success(cand_kid, mlabel, is_fallback=is_fb, capability="chat", routing=cap_rt)
                    break
                except Exception as exc:
                    last_exc = exc
                    cd_s = GLOBAL_KEY_ROUTER.record_error(cand_kid, mlabel, exc, cap_rt, capability="chat")
                    _logger.warning("Routed LLM attempt failed model=%s key=%s cooldown=%ss err=%s", mlabel, cand_kid or "default", cd_s, exc)
                finally:
                    if cand_kid is not None and cand_adapter is not adapter:
                        cand_adapter.close()
            if resp is None:
                GLOBAL_METRICS.inc("prisma_llm_errors_total")
                rid = get_request_id()
                self.dlq.push(
                    source=f"llm:{scope_id}",
                    payload={"model": model_cfg.model, "request_id": rid},
                    error=str(last_exc),
                )
                raise last_exc or RuntimeError("All primary keys and fallback models failed")
        else:
            t0 = time.perf_counter()
            try:
                resp = breaker.call(
                    adapter.chat,
                    model_cfg=model_cfg,
                    messages=dispatch_messages,
                    tools=tools,
                    temperature=temperature,
                )
                GLOBAL_KEY_ROUTER.record_success(None, f"{model_cfg.provider}:{model_cfg.model}", is_fallback=False)
            except Exception as exc:
                GLOBAL_KEY_ROUTER.record_error(None, f"{model_cfg.provider}:{model_cfg.model}", exc, routing)
                GLOBAL_METRICS.inc("prisma_llm_errors_total")
                rid = get_request_id()
                self.dlq.push(
                    source=f"llm:{scope_id}",
                    payload={"model": model_cfg.model, "request_id": rid},
                    error=str(exc),
                )
                _logger.warning("LLM call failed provider=%s model=%s req_id=%s err=%s", scope_id, model_cfg.model, rid, exc)
                raise

        GLOBAL_METRICS.inc("prisma_llm_calls_total")
        if self.budget_guardrail is not None:
            est_toks = max(1, (len(str(resp.content or "")) + len(str(dispatch_messages))) // 4)
            self.budget_guardrail.record_usage(scope_id, tokens=est_toks)
        return resp

    def summarize(self, model: str | RoleModelConfig, prompt: str) -> str:
        response = self.chat(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You are a strict conversation context compressor. Summarize the provided dialogue accurately in the requested Markdown schema. Never reply to the user directly.",
                },
                {"role": "user", "content": prompt},
            ],
            tools=None,
            temperature=0.0,
        )
        return response.content

    def get_breaker(self, provider_name: str | None = None) -> CircuitBreaker:
        key = provider_name or self.default_provider
        if key not in self._breakers:
            self._breakers[key] = CircuitBreaker(name=f'llm:{key}', failure_threshold=5, recovery_seconds=30.0)
        return self._breakers[key]

    def close(self) -> None:
        for adapter in self._adapters.values():
            adapter.close()


__all__ = [
    "ADAPTER_REGISTRY",
    "AnthropicAdapter",
    "AnthropicTranslator",
    "BaseModelTranslator",
    "BaseProviderAdapter",
    "GeminiNativeAdapter",
    "GeminiNativeTranslator",
    "LLMClient",
    "LLMResponse",
    "OllamaNativeAdapter",
    "OllamaTranslator",
    "OpenAIChatTranslator",
    "OpenAICompatibleAdapter",
    "OpenAIResponsesAdapter",
    "OpenAIResponsesTranslator",
    "PLACEHOLDER_KEYS",
    "TRANSLATOR_REGISTRY",
    "ToolCall",
    "detect_protocol_from_model",
    "list_translators",
    "parse_fallback_tool_calls",
    "register_adapter",
    "register_translator",
    "sanitize_gemini_schema",
]
