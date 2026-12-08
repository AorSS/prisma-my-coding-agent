"""Configuration loader supporting Multi-Provider, MCP, Multi-Bot Channels, Security, and Resource/Parallelism limits."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime, timedelta, timezone as _dt_timezone
from typing import Any

_RUNTIME_TIMEZONE: str = "Asia/Bangkok"


def set_runtime_timezone(tz_name: str | None) -> str:
    global _RUNTIME_TIMEZONE
    clean = str(tz_name or "").strip() or "Asia/Bangkok"
    _RUNTIME_TIMEZONE = clean
    return _RUNTIME_TIMEZONE


def get_runtime_timezone() -> str:
    return _RUNTIME_TIMEZONE or "Asia/Bangkok"


def get_tz_now(tz_name: str | None = None) -> datetime:
    tz_str = str(tz_name or _RUNTIME_TIMEZONE or "Asia/Bangkok").strip() or "Asia/Bangkok"
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(tz_str))
    except Exception:
        return datetime.now(_dt_timezone(timedelta(hours=7)))

import yaml

from src.channels.bot_bridge import ChannelConfig
from src.mcp.mcp_client import MCPServerConfig

DEFAULT_MODEL = "gemini-3.5-flash-lite"


@dataclass
class ProviderConfig:
    name: str
    type: str = "gemini"
    base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    api_key: str = "YOUR_API_KEY"
    api_key_env: str = ""
    timeout_seconds: int = 120
    extra_headers: dict[str, str] = field(default_factory=dict)

    def resolved_api_key(self) -> str:
        raw_key = ""
        if self.api_key_env:
            env_val = os.environ.get(self.api_key_env)
            if env_val:
                raw_key = env_val
        if not raw_key:
            raw_key = self.api_key
        if isinstance(raw_key, str) and raw_key.startswith("enc:v1:"):
            from src.security.secret_vault import SecretVault
            return SecretVault().decrypt_secret(raw_key)
        return raw_key


@dataclass
class RoleModelConfig:
    provider: str = "gemini_native"
    model: str = DEFAULT_MODEL
    supports_tools: bool = True
    supports_temperature: bool = True
    max_tokens: int = 4096
    extra_params: dict[str, Any] = field(default_factory=dict)

    @property
    def display_name(self) -> str:
        return f"{self.provider}:{self.model}"


@dataclass
class APIConfig:
    base_url: str = "http://127.0.0.1:8080/v1"
    api_key: str = "YOUR_API_KEY"
    timeout_seconds: int = 120


@dataclass
class ModelsConfig:
    orchestrator: RoleModelConfig = field(default_factory=lambda: RoleModelConfig(model=DEFAULT_MODEL))
    architect: RoleModelConfig = field(default_factory=lambda: RoleModelConfig(model=DEFAULT_MODEL))
    coder: RoleModelConfig = field(default_factory=lambda: RoleModelConfig(model=DEFAULT_MODEL))
    qa_reviewer: RoleModelConfig = field(default_factory=lambda: RoleModelConfig(model=DEFAULT_MODEL))
    compressor: RoleModelConfig = field(
        default_factory=lambda: RoleModelConfig(model=DEFAULT_MODEL, supports_tools=False)
    )
    custom_roles: dict[str, RoleModelConfig] = field(default_factory=dict)

    def for_role(self, role: str) -> RoleModelConfig:
        key = (role or "orchestrator").strip().lower()
        mapping = {
            "orchestrator": self.orchestrator,
            "architect": self.architect,
            "coder": self.coder,
            "qa_reviewer": self.qa_reviewer,
            "compressor": self.compressor,
        }
        if key in mapping:
            return mapping[key]
        if key in self.custom_roles:
            return self.custom_roles[key]
        return self.orchestrator

    def set_role(self, role: str, cfg: RoleModelConfig) -> None:
        key = (role or "orchestrator").strip().lower()
        if key in ("orchestrator", "architect", "coder", "qa_reviewer", "compressor"):
            setattr(self, key, cfg)
        else:
            self.custom_roles[key] = cfg


@dataclass
class ResourcesConfig:
    max_ram_mb: int = 1024
    warn_ram_ratio: float = 0.75
    max_upload_mb: int = 20
    max_parallel_tools: int = 4
    max_parallel_tasks: int = 2


@dataclass
class LimitsConfig:
    max_context_tokens: int = 32000
    max_request_tokens: int = 16000
    compact_threshold_ratio: float = 0.70
    keep_recent_turns: int = 20
    max_tool_output_lines: int = 100
    max_agent_turns: int = 0
    max_verifier_retries: int = 3
    max_delegation_depth: int = 1
    max_concurrent_in_progress_tasks: int = 1
    auto_self_improve: bool = True
    self_evolution_mode: str = "prompt"          # off | prompt | background
    self_evolution_interval: int = 3             # background reflection every N turns
    group_room_evolution: str = "speaker_only"   # speaker_only | off


@dataclass
class IndexerConfig:
    ignore_dirs: list[str] = field(
        default_factory=lambda: [
            ".git",
            "node_modules",
            "venv",
            ".venv",
            "__pycache__",
            "dist",
            "build",
            "workspace_memory",
        ]
    )
    supported_extensions: list[str] = field(
        default_factory=lambda: [
            ".py",
            ".js",
            ".ts",
            ".jsx",
            ".tsx",
            ".go",
            ".rs",
            ".java",
            ".cpp",
            ".h",
        ]
    )


@dataclass
class ShellConfig:
    read_only_whitelist: list[str] = field(
        default_factory=lambda: [
            "ls",
            "dir",
            "pwd",
            "find",
            "tree",
            "cat",
            "head",
            "tail",
            "wc",
            "which",
            "where",
            "stat",
            "file",
            "pytest",
            "git status",
            "git diff",
            "git log",
            "git branch",
            "git show",
            "python -m unittest",
            "python3 -m unittest",
            "ruff check",
            "flake8",
            "mypy",
        ]
    )


@dataclass
class FlowConfig:
    mode: str = "code"                    # chat | code | plan | auto
    depth: str = "normal"                 # fast | normal | high | ultra
    request_timeout_seconds: int = 180    # 30 - 600s API request timeout


FLOW_PROFILES: dict[str, dict[str, dict[str, Any]]] = {
    "chat": {
        "fast":   {"max_turns": 1,  "tool_scope": "none",      "hint": "โหมดพูดคุยเร็ว (Fast): ตอบตรงประเด็นทันที ไม่ต้องเรียกเครื่องมือ"},
        "normal": {"max_turns": 3,  "tool_scope": "read_only", "hint": "โหมดพูดคุยปกติ (Normal): ตอบเป็นธรรมชาติ เรียกเครื่องมืออ่าน/ค้นหาเฉพาะตอนจำเป็น"},
        "high":   {"max_turns": 6,  "tool_scope": "read_only", "hint": "โหมดพูดคุยเชิงลึก (High): ตรวจสอบข้อมูล/โค้ดประกอบอย่างละเอียดก่อนตอบ"},
        "ultra":  {"max_turns": 10, "tool_scope": "core",      "hint": "โหมดพูดคุยขั้นสูง (Ultra): วิเคราะห์เจาะลึกครบทุกมิติ"},
    },
    "code": {
        "fast":   {"max_turns": 4,  "tool_scope": "core",      "hint": "โหมดเขียนโค้ดเร็ว (Fast): อ่านจุดสำคัญและแก้โค้ดตรงเป้าทันที กระชับ"},
        "normal": {"max_turns": 8,  "tool_scope": "core",      "hint": "โหมดเขียนโค้ดปกติ (Normal): อ่านโค้ดจริง แก้ไขอย่างแม่นยำ และตรวจสอบผลลัพธ์"},
        "high":   {"max_turns": 14, "tool_scope": "core_plus", "hint": "โหมดเขียนโค้ดเชิงลึก (High): ตรวจสอบจุดเชื่อมโยง สร้างจุดเซฟ แก้โค้ด และรันเทสต์ยืนยัน"},
        "ultra":  {"max_turns": 24, "tool_scope": "full",      "hint": "โหมดเขียนโค้ดขั้นสูงสุด (Ultra): รีแฟกเตอร์หลายไฟล์อย่างละเอียด ตรวจ edge case และรันเทสต์ครบทุกชุด"},
    },
    "plan": {
        "fast":   {"max_turns": 2,  "tool_scope": "read_only",  "hint": "โหมดวางแผนเร็ว (Fast · Read-Only): ห้ามแก้ไฟล์ สรุปแผนการทำงานแบบกระชับ"},
        "normal": {"max_turns": 5,  "tool_scope": "read_only",  "hint": "โหมดวางแผนปกติ (Normal · Read-Only): สำรวจโครงสร้างไฟล์แล้ววางแผนเป็นขั้นตอนชัดเจน ห้ามแก้ไฟล์"},
        "high":   {"max_turns": 10, "tool_scope": "plan_tools", "hint": "โหมดวางแผนเชิงลึก (High): วิเคราะห์สถาปัตยกรรมและความเสี่ยง แล้วแตกงานลง Roadmap/Todo"},
        "ultra":  {"max_turns": 16, "tool_scope": "plan_tools", "hint": "โหมดวางแผนขั้นสูงสุด (Ultra): ตรวจโค้ดทุกส่วนที่เกี่ยวข้อง ออกแบบสถาปัตยกรรมและแผน DAG Todo ครบถ้วน"},
    },
    "auto": {
        "fast":   {"max_turns": 6,  "tool_scope": "core",      "hint": "โหมดอัตโนมัติเร็ว (Fast): วางแผนสั้นๆ แล้วลงมือทำจนเสร็จในไม่กี่รอบ"},
        "normal": {"max_turns": 12, "tool_scope": "core_plus", "hint": "โหมดอัตโนมัติปกติ (Normal): ทำงานครบวงจร อ่าน-แก้-ตรวจสอบด้วยตัวเอง"},
        "high":   {"max_turns": 20, "tool_scope": "full",      "hint": "โหมดอัตโนมัติเชิงลึก (High): ทำงานหลายขั้นตอนอัตโนมัติพร้อมตรวจสอบและแก้บัคซ้ำจนผ่าน"},
        "ultra":  {"max_turns": 30, "tool_scope": "full",      "hint": "โหมดอัตโนมัติขั้นสูงสุด (Ultra): ลุยงานใหญ่ครบวงจร ใช้ทุกเครื่องมือและตรวจสอบคุณภาพเต็มรูปแบบ"},
    },
}


def resolve_flow_profile(mode: str | None, depth: str | None) -> tuple[str, str, dict[str, Any]]:
    m = (mode or "code").strip().lower()
    if m not in FLOW_PROFILES:
        m = "code"
    d = (depth or "normal").strip().lower()
    if d not in FLOW_PROFILES[m]:
        d = "normal"
    return m, d, FLOW_PROFILES[m][d]


@dataclass
class SecurityConfig:
    allow_external_read: bool = True
    allow_external_write: bool = False
    auto_approve_shell: bool = False


@dataclass
class WebSearchConfig:
    provider: str = "duckduckgo"
    api_key: str = ""
    api_key_env: str = "WEB_SEARCH_API_KEY"
    base_url: str = ""
    timeout_seconds: int = 20


@dataclass
class AppConfig:
    default_provider: str = "gemini_native"
    providers: dict[str, ProviderConfig] = field(default_factory=dict)
    api: APIConfig = field(default_factory=APIConfig)
    models: ModelsConfig = field(default_factory=ModelsConfig)
    mcp_servers: dict[str, MCPServerConfig] = field(default_factory=dict)
    channels: dict[str, ChannelConfig] = field(default_factory=dict)
    resources: ResourcesConfig = field(default_factory=ResourcesConfig)
    limits: LimitsConfig = field(default_factory=LimitsConfig)
    indexer: IndexerConfig = field(default_factory=IndexerConfig)
    shell: ShellConfig = field(default_factory=ShellConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    flow: FlowConfig = field(default_factory=FlowConfig)
    web_search: WebSearchConfig = field(default_factory=WebSearchConfig)
    timezone: str = "Asia/Bangkok"

    def get_provider(self, provider_name: str | None = None) -> ProviderConfig:
        key = provider_name or self.default_provider
        if key in self.providers:
            return self.providers[key]
        if self.providers:
            return next(iter(self.providers.values()))
        return ProviderConfig(
            name=key,
            type="openai_compatible",
            base_url=self.api.base_url,
            api_key=self.api.api_key,
            timeout_seconds=self.api.timeout_seconds,
        )


def _parse_role_model(
    raw_value: Any,
    default_provider: str,
    fallback_model: str,
    default_supports_tools: bool = True,
) -> RoleModelConfig:
    if isinstance(raw_value, str):
        if ":" in raw_value and not raw_value.startswith("http"):
            prov, mod = raw_value.split(":", 1)
            return RoleModelConfig(provider=prov.strip(), model=mod.strip(), supports_tools=default_supports_tools)
        return RoleModelConfig(provider=default_provider, model=raw_value.strip(), supports_tools=default_supports_tools)
    if isinstance(raw_value, dict):
        return RoleModelConfig(
            provider=str(raw_value.get("provider", default_provider)),
            model=str(raw_value.get("model", fallback_model)),
            supports_tools=bool(raw_value.get("supports_tools", default_supports_tools)),
            supports_temperature=bool(raw_value.get("supports_temperature", True)),
            max_tokens=int(raw_value.get("max_tokens", 4096)),
            extra_params=dict(raw_value.get("extra_params") or {}),
        )
    return RoleModelConfig(provider=default_provider, model=fallback_model, supports_tools=default_supports_tools)


def deep_merge_dicts(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Non-destructively deep-merge override dict on top of base dict."""
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge_dicts(out[k], v)
        else:
            out[k] = v
    return out


def load_yaml_dict(path: str | Path | None) -> dict[str, Any]:
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    try:
        loaded = yaml.safe_load(p.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else {}
    except Exception:
        return {}


def save_yaml_dict(path: str | Path | None, data: dict[str, Any] | None) -> None:
    if not path:
        return
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    dumped = yaml.safe_dump(dict(data or {}), allow_unicode=True, sort_keys=False)
    p.write_text(dumped, encoding="utf-8")


def load_config(config_path: str | Path) -> AppConfig:
    """Load config.yaml supporting multi-provider, MCP, channels, security, and all limits/RAM settings."""
    return load_config_from_dict(load_yaml_dict(config_path))


def load_profile_config(core_config_path: str | Path | None, profile_config_path: str | Path | None) -> AppConfig:
    """Load effective AppConfig for an isolated profile: Core config.yaml deep-merged with agents/<profile>/config.yaml."""
    core_raw = load_yaml_dict(core_config_path)
    prof_raw = load_yaml_dict(profile_config_path)
    merged = deep_merge_dicts(core_raw, prof_raw) if prof_raw else core_raw
    return load_config_from_dict(merged)


def load_config_from_dict(raw: dict[str, Any]) -> AppConfig:
    """Parse raw YAML dict into AppConfig."""

    default_provider = str(raw.get("default_provider", "gemini_native"))
    providers: dict[str, ProviderConfig] = {}

    raw_providers = raw.get("providers") or {}
    if isinstance(raw_providers, dict):
        for name, pdata in raw_providers.items():
            if not isinstance(pdata, dict):
                continue
            base_url = str(pdata.get("base_url", APIConfig.base_url))
            if name == default_provider:
                base_url = os.environ.get("AGENT_API_BASE_URL", base_url)
            providers[name] = ProviderConfig(
                name=name,
                type=str(pdata.get("type", "openai_compatible")).lower(),
                base_url=base_url,
                api_key=str(pdata.get("api_key", "")),
                api_key_env=str(pdata.get("api_key_env", "")),
                timeout_seconds=int(pdata.get("timeout_seconds", 120)),
                extra_headers=dict(pdata.get("extra_headers") or {}),
            )

    api_raw = raw.get("api") or {}
    if not providers:
        default_provider = "local_proxy"
        providers[default_provider] = ProviderConfig(
            name=default_provider,
            type="openai_compatible",
            base_url=os.environ.get("AGENT_API_BASE_URL", api_raw.get("base_url", APIConfig.base_url)),
            api_key=os.environ.get("AGENT_API_KEY", api_raw.get("api_key", APIConfig.api_key)),
            api_key_env="AGENT_API_KEY",
            timeout_seconds=int(api_raw.get("timeout_seconds", APIConfig.timeout_seconds)),
        )

    primary_prov = providers.get(default_provider) or next(iter(providers.values()))
    api_cfg = APIConfig(
        base_url=primary_prov.base_url,
        api_key=primary_prov.resolved_api_key(),
        timeout_seconds=primary_prov.timeout_seconds,
    )

    models_raw = raw.get("models") or {}
    builtin_roles = {"orchestrator", "architect", "coder", "qa_reviewer", "compressor"}
    custom_roles: dict[str, RoleModelConfig] = {}
    if isinstance(models_raw, dict):
        for rname, rval in models_raw.items():
            rk = str(rname).strip().lower()
            if rk not in builtin_roles:
                custom_roles[rk] = _parse_role_model(rval, default_provider, DEFAULT_MODEL, True)

    models_cfg = ModelsConfig(
        orchestrator=_parse_role_model(models_raw.get("orchestrator"), default_provider, DEFAULT_MODEL, True),
        architect=_parse_role_model(models_raw.get("architect"), default_provider, DEFAULT_MODEL, True),
        coder=_parse_role_model(models_raw.get("coder"), default_provider, DEFAULT_MODEL, True),
        qa_reviewer=_parse_role_model(models_raw.get("qa_reviewer"), default_provider, DEFAULT_MODEL, True),
        compressor=_parse_role_model(models_raw.get("compressor"), default_provider, DEFAULT_MODEL, False),
        custom_roles=custom_roles,
    )

    mcp_servers: dict[str, MCPServerConfig] = {}
    for mname, mdata in (raw.get("mcp_servers") or {}).items():
        if not isinstance(mdata, dict):
            continue
        mcp_servers[mname] = MCPServerConfig(
            name=mname,
            transport=str(mdata.get("transport", "http")).lower(),
            enabled=bool(mdata.get("enabled", False)),
            url=str(mdata.get("url", "")),
            command=str(mdata.get("command", "")),
            args=list(mdata.get("args") or []),
            env=dict(mdata.get("env") or {}),
            headers=dict(mdata.get("headers") or {}),
            timeout_seconds=int(mdata.get("timeout_seconds", 30)),
        )

    channels: dict[str, ChannelConfig] = {}
    for cname, cdata in (raw.get("channels") or {}).items():
        if not isinstance(cdata, dict):
            continue
        channels[cname] = ChannelConfig(
            name=cname,
            type=str(cdata.get("type", "custom")).lower(),
            enabled=bool(cdata.get("enabled", False)),
            bot_token=str(cdata.get("bot_token", "")),
            bot_token_env=str(cdata.get("bot_token_env", "")),
            channel_secret=str(cdata.get("channel_secret", "")),
            verify_token=str(cdata.get("verify_token", "")),
            default_role=str(cdata.get("default_role", "prisma")),
            mode=str(cdata.get("mode", "polling" if str(cdata.get("type", "")).lower() == "telegram" else "webhook")).lower(),
            public_base_url=str(cdata.get("public_base_url", "")),
            extra=dict(cdata.get("extra") or {}),
        )

    res_raw = raw.get("resources") or {}
    resources_cfg = ResourcesConfig(
        max_ram_mb=int(res_raw.get("max_ram_mb", ResourcesConfig.max_ram_mb)),
        warn_ram_ratio=float(res_raw.get("warn_ram_ratio", ResourcesConfig.warn_ram_ratio)),
        max_upload_mb=int(res_raw.get("max_upload_mb", ResourcesConfig.max_upload_mb)),
        max_parallel_tools=int(res_raw.get("max_parallel_tools", ResourcesConfig.max_parallel_tools)),
        max_parallel_tasks=int(res_raw.get("max_parallel_tasks", ResourcesConfig.max_parallel_tasks)),
    )

    limits_raw = raw.get("limits") or {}
    max_ctx = int(limits_raw.get("max_context_tokens", LimitsConfig.max_context_tokens))
    max_req = int(limits_raw.get("max_request_tokens", LimitsConfig.max_request_tokens))
    # Support compact_threshold_pct alias if user or AI wrote percentage in config.yaml
    if "compact_threshold_ratio" in limits_raw:
        compact_ratio = float(limits_raw["compact_threshold_ratio"])
    elif "compact_threshold_pct" in limits_raw:
        compact_ratio = round(float(limits_raw["compact_threshold_pct"]) / 100.0, 2)
    else:
        compact_ratio = LimitsConfig.compact_threshold_ratio
    if compact_ratio > 1.0:
        compact_ratio = round(compact_ratio / 100.0, 2)

    limits_cfg = LimitsConfig(
        max_context_tokens=max_ctx,
        max_request_tokens=max_req,
        compact_threshold_ratio=max(0.10, min(0.98, compact_ratio)),
        keep_recent_turns=int(limits_raw.get("keep_recent_turns", LimitsConfig.keep_recent_turns)),
        max_tool_output_lines=int(limits_raw.get("max_tool_output_lines", LimitsConfig.max_tool_output_lines)),
        max_agent_turns=int(limits_raw.get("max_agent_turns", LimitsConfig.max_agent_turns)),
        max_verifier_retries=int(limits_raw.get("max_verifier_retries", LimitsConfig.max_verifier_retries)),
        max_delegation_depth=int(limits_raw.get("max_delegation_depth", LimitsConfig.max_delegation_depth)),
        max_concurrent_in_progress_tasks=int(
            limits_raw.get("max_concurrent_in_progress_tasks", LimitsConfig.max_concurrent_in_progress_tasks)
        ),
        auto_self_improve=bool(limits_raw.get("auto_self_improve", LimitsConfig.auto_self_improve)),
        self_evolution_mode=(str(limits_raw.get("self_evolution_mode", LimitsConfig.self_evolution_mode)).strip().lower() if str(limits_raw.get("self_evolution_mode", LimitsConfig.self_evolution_mode)).strip().lower() in ("off", "prompt", "background") else "prompt"),
        self_evolution_interval=max(1, int(limits_raw.get("self_evolution_interval", LimitsConfig.self_evolution_interval) or 3)),
        group_room_evolution=(str(limits_raw.get("group_room_evolution", LimitsConfig.group_room_evolution)).strip().lower() if str(limits_raw.get("group_room_evolution", LimitsConfig.group_room_evolution)).strip().lower() in ("speaker_only", "off") else "speaker_only"),
    )

    indexer_raw = raw.get("indexer") or {}
    default_indexer = IndexerConfig()
    indexer_cfg = IndexerConfig(
        ignore_dirs=list(indexer_raw.get("ignore_dirs", default_indexer.ignore_dirs)),
        supported_extensions=list(indexer_raw.get("supported_extensions", default_indexer.supported_extensions)),
    )

    ws_raw = raw.get("web_search") or {}
    web_search_cfg = WebSearchConfig(
        provider=str(ws_raw.get("provider", "duckduckgo")),
        api_key=str(ws_raw.get("api_key", "")),
        api_key_env=str(ws_raw.get("api_key_env", "WEB_SEARCH_API_KEY")),
        base_url=str(ws_raw.get("base_url", "")),
        timeout_seconds=int(ws_raw.get("timeout_seconds", 20)),
    )

    shell_raw = raw.get("shell") or {}
    default_shell = ShellConfig()
    shell_cfg = ShellConfig(
        read_only_whitelist=list(shell_raw.get("read_only_whitelist", default_shell.read_only_whitelist))
    )

    sec_raw = raw.get("security") or {}
    security_cfg = SecurityConfig(
        allow_external_read=bool(sec_raw.get("allow_external_read", SecurityConfig.allow_external_read)),
        allow_external_write=bool(sec_raw.get("allow_external_write", SecurityConfig.allow_external_write)),
        auto_approve_shell=bool(sec_raw.get("auto_approve_shell", SecurityConfig.auto_approve_shell)),
    )

    flow_raw = raw.get("flow") or {}
    f_mode, f_depth, _ = resolve_flow_profile(flow_raw.get("mode"), flow_raw.get("depth"))
    f_timeout = max(30, min(600, int(flow_raw.get("request_timeout_seconds", FlowConfig.request_timeout_seconds))))
    flow_cfg = FlowConfig(mode=f_mode, depth=f_depth, request_timeout_seconds=f_timeout)

    return AppConfig(
        default_provider=default_provider,
        providers=providers,
        api=api_cfg,
        models=models_cfg,
        mcp_servers=mcp_servers,
        channels=channels,
        resources=resources_cfg,
        limits=limits_cfg,
        indexer=indexer_cfg,
        shell=shell_cfg,
        security=security_cfg,
        flow=flow_cfg,
        web_search=web_search_cfg,
        timezone=set_runtime_timezone(str(raw.get("timezone") or "Asia/Bangkok").strip() or "Asia/Bangkok"),
    )


def encrypt_config_secrets_dict(data: dict[str, Any], force: bool = False) -> dict[str, Any]:
    """Encrypt plaintext provider API keys in a config dict when PRISMA_ENCRYPT_SECRETS=1 or force=True."""
    if not force and os.environ.get("PRISMA_ENCRYPT_SECRETS", "").strip().lower() not in ("1", "true", "yes"):
        return data
    from src.security.secret_vault import SecretVault
    vault = SecretVault()
    providers = data.get("providers")
    if isinstance(providers, dict):
        for pcfg in providers.values():
            if isinstance(pcfg, dict):
                ak = str(pcfg.get("api_key", "") or "").strip()
                if ak and not ak.startswith("enc:v1:") and ak not in ("YOUR_API_KEY", "not-needed", "ollama"):
                    pcfg["api_key"] = vault.encrypt_secret(ak)
    return data
