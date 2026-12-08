"""Smart Port Auto-Resolution & Persistence Manager (Stdlib-only).

Ensures Prisma Web UI, Standalone Tunnel Hub, and Auto-Start services:
1. Never crash when their preferred port is already occupied — automatically
   scanning for any available port (sequential scan + OS ephemeral fallback).
2. Remember the exact ports bound on each service in
   `workspace_memory/runtime_ports.json` so subsequent launches, Tunnel Hub,
   and self-restarts automatically reuse the remembered ports.
"""

from __future__ import annotations

import json
import os
import re
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_HOST = "127.0.0.1"
DEFAULT_WEB_PORT = 8765
DEFAULT_HUB_PORT = 8000
RUNTIME_PORTS_FILENAME = "runtime_ports.json"
DEFAULT_SCAN_SPAN = 200


def _valid_port(val: Any) -> int | None:
    try:
        p = int(val)
    except (TypeError, ValueError):
        return None
    return p if 1 <= p <= 65535 else None


def _default_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def resolve_state_path(project_root: Path | str | None = None, state_path: Path | str | None = None) -> Path:
    if state_path is not None:
        return Path(state_path)
    root = Path(project_root) if project_root is not None else _default_project_root()
    return root / "workspace_memory" / RUNTIME_PORTS_FILENAME


def _read_config_yaml_web_port(project_root: Path) -> int | None:
    """Read `web.port` from config.yaml using stdlib only (works before .venv install)."""
    cfg_path = project_root / "config.yaml"
    if not cfg_path.is_file():
        return None
    try:
        lines = cfg_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return None
    in_web = False
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line.startswith((" ", "\t")):
            in_web = stripped.startswith("web:")
            continue
        if in_web:
            m = re.match(r"^port\s*:\s*(\d+)", stripped)
            if m:
                return _valid_port(m.group(1))
    return None


def _read_tunnel_hub_ports(project_root: Path) -> dict[str, int]:
    hub_path = project_root / "workspace_memory" / "tunnel_hub.json"
    if not hub_path.is_file():
        return {}
    try:
        data = json.loads(hub_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, int] = {}
    wp = _valid_port(data.get("prisma_port"))
    hp = _valid_port(data.get("standalone_port"))
    if wp is not None:
        out["web_port"] = wp
    if hp is not None:
        out["hub_port"] = hp
    return out


def load_saved_ports(
    project_root: Path | str | None = None,
    state_path: Path | str | None = None,
) -> dict[str, Any]:
    """Load remembered runtime ports with graceful fallback to config.yaml and tunnel_hub.json."""
    root = Path(project_root) if project_root is not None else _default_project_root()
    sp = resolve_state_path(root, state_path)
    result: dict[str, Any] = {}

    if sp.is_file():
        try:
            raw = json.loads(sp.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                wp = _valid_port(raw.get("web_port"))
                hp = _valid_port(raw.get("hub_port"))
                if wp is not None:
                    result["web_port"] = wp
                if hp is not None:
                    result["hub_port"] = hp
                if isinstance(raw.get("host"), str) and raw["host"].strip():
                    result["host"] = raw["host"].strip()
                if isinstance(raw.get("updated_at"), (int, float)):
                    result["updated_at"] = int(raw["updated_at"])
        except (OSError, ValueError):
            result = {}

    # Fallbacks if runtime_ports.json doesn't yet have a service port
    if state_path is None:
        if "web_port" not in result:
            cfg_port = _read_config_yaml_web_port(root)
            if cfg_port is not None:
                result["web_port"] = cfg_port
        hub_fallback = _read_tunnel_hub_ports(root)
        if "web_port" not in result and "web_port" in hub_fallback:
            result["web_port"] = hub_fallback["web_port"]
        if "hub_port" not in result and "hub_port" in hub_fallback:
            result["hub_port"] = hub_fallback["hub_port"]

    return result


def save_runtime_ports(
    project_root: Path | str | None = None,
    *,
    web_port: int | None = None,
    hub_port: int | None = None,
    host: str | None = None,
    state_path: Path | str | None = None,
) -> dict[str, Any]:
    """Persist remembered service ports atomically to workspace_memory/runtime_ports.json."""
    root = Path(project_root) if project_root is not None else _default_project_root()
    sp = resolve_state_path(root, state_path)
    current = load_saved_ports(root, state_path=sp)

    wp = _valid_port(web_port)
    hp = _valid_port(hub_port)
    if wp is not None:
        current["web_port"] = wp
    if hp is not None:
        current["hub_port"] = hp
    if isinstance(host, str) and host.strip():
        current["host"] = host.strip()
    current["updated_at"] = int(time.time())

    try:
        sp.parent.mkdir(parents=True, exist_ok=True)
        tmp = sp.with_suffix(sp.suffix + ".tmp")
        tmp.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, sp)
    except OSError:
        return current
    return current


def get_preferred_port(
    service: str,
    explicit_port: int | None = None,
    *,
    project_root: Path | str | None = None,
    env_var: str | None = None,
    state_path: Path | str | None = None,
) -> int:
    """Resolve preferred port by priority: explicit CLI > env var > saved runtime port > default."""
    if explicit_port is not None:
        if explicit_port == 0:
            return 0
        vp = _valid_port(explicit_port)
        if vp is not None:
            return vp

    if env_var:
        env_p = _valid_port(os.environ.get(env_var, "").strip())
        if env_p is not None:
            return env_p

    saved = load_saved_ports(project_root=project_root, state_path=state_path)
    key = "web_port" if service == "web" else "hub_port"
    if key in saved:
        return int(saved[key])

    return DEFAULT_WEB_PORT if service == "web" else DEFAULT_HUB_PORT


def _probe_host(host: str) -> str:
    h = (host or DEFAULT_HOST).strip()
    if h in ("0.0.0.0", "::", ""):
        return "127.0.0.1"
    return h


def is_port_in_use(host: str, port: int, timeout: float = 0.25) -> bool:
    """Check if a TCP listener is actively accepting connections on (host, port)."""
    target = _probe_host(host)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((target, port)) == 0


def is_port_available(host: str, port: int) -> bool:
    """Verify (host, port) is both not actively listening and bindable on this host."""
    if _valid_port(port) is None:
        return False
    if is_port_in_use(host, port):
        return False
    bind_host = (host or DEFAULT_HOST).strip() or DEFAULT_HOST
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((bind_host, port))
            return True
        except OSError:
            return False


def is_service_healthy(
    host: str,
    port: int,
    path: str = "/api/health",
    timeout: float = 0.8,
) -> bool:
    """Return True if an existing Prisma or Tunnel Hub service responds 200 OK on health path."""
    target = _probe_host(host)
    url = f"http://{target}:{port}{path}"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                body = resp.read().decode("utf-8", errors="ignore").lower()
                return any(tok in body for tok in ("ok", "prisma", "status"))
    except (urllib.error.URLError, OSError, ValueError):
        return False
    return False


def _pick_os_ephemeral_port(host: str, exclude_ports: set[int]) -> int:
    bind_host = (host or DEFAULT_HOST).strip() or DEFAULT_HOST
    for _ in range(16):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind((bind_host, 0))
            port = int(sock.getsockname()[1])
            if port not in exclude_ports:
                return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((bind_host, 0))
        return int(sock.getsockname()[1])


def find_available_port(
    host: str,
    preferred_port: int,
    *,
    exclude_ports: set[int] | None = None,
    scan_span: int = DEFAULT_SCAN_SPAN,
) -> int:
    """Find an available port starting from preferred_port, scanning sequentially then falling back to any OS free port."""
    excluded = set(exclude_ports or ())
    pref = _valid_port(preferred_port) or DEFAULT_WEB_PORT

    if pref not in excluded and is_port_available(host, pref):
        return pref

    upper = min(65535, pref + max(1, int(scan_span)))
    for candidate in range(pref + 1, upper + 1):
        if candidate in excluded:
            continue
        if is_port_available(host, candidate):
            return candidate

    return _pick_os_ephemeral_port(host, excluded)


def bind_http_server_with_fallback(
    server_cls: type,
    host: str,
    preferred_port: int,
    handler_cls: Any,
    *,
    exclude_ports: set[int] | None = None,
    scan_span: int = DEFAULT_SCAN_SPAN,
) -> tuple[Any, int]:
    """Atomically bind an HTTP server, falling back to any available port on collision."""
    if preferred_port == 0:
        srv = server_cls((host, 0), handler_cls)
        return srv, int(srv.server_address[1])

    excluded = set(exclude_ports or ())
    pref = _valid_port(preferred_port) or DEFAULT_WEB_PORT

    candidates: list[int] = []
    if pref not in excluded:
        candidates.append(pref)
    upper = min(65535, pref + max(1, int(scan_span)))
    for p in range(pref + 1, upper + 1):
        if p not in excluded:
            candidates.append(p)

    for candidate in candidates:
        try:
            srv = server_cls((host, candidate), handler_cls)
            return srv, int(srv.server_address[1])
        except OSError:
            continue

    # Last resort: let OS kernel pick ANY free port on the machine
    for _ in range(16):
        srv = server_cls((host, 0), handler_cls)
        actual = int(srv.server_address[1])
        if actual not in excluded:
            return srv, actual
        srv.server_close()

    srv = server_cls((host, 0), handler_cls)
    return srv, int(srv.server_address[1])

def is_same_prisma_instance(
    host: str,
    port: int,
    expected_root: Path | str,
    timeout: float = 0.8,
) -> bool:
    """Return True only if the Prisma instance listening on (host, port) belongs to expected_root."""
    target = _probe_host(host)
    url = f"http://{target}:{port}/api/health"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return False
            raw = resp.read().decode("utf-8", errors="ignore")
            data = json.loads(raw)
            if not isinstance(data, dict) or not data.get("ok"):
                return False
            running_root = str(data.get("project_root") or "").strip()
            if not running_root:
                # Legacy Prisma instance (< v1.0.0-alpha.1) does not expose project_root:
                # treat as a different installation so a fresh folder always picks its own free port.
                return False
            return Path(running_root).resolve() == Path(expected_root).resolve()
    except (urllib.error.URLError, OSError, ValueError):
        return False


def update_config_yaml_web_port(project_root: Path | str, port: int) -> bool:
    """Persist web.port into config.yaml using stdlib only (safe for multi-install isolation)."""
    vp = _valid_port(port)
    if vp is None:
        return False
    cfg_path = Path(project_root) / "config.yaml"
    if not cfg_path.is_file():
        return False
    try:
        lines = cfg_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return False

    out: list[str] = []
    in_web = False
    replaced = False
    saw_web = False
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and not line.startswith((" ", "	")):
            if in_web and not replaced:
                out.append(f"  port: {vp}")
                replaced = True
            in_web = stripped.startswith("web:")
            if in_web:
                saw_web = True
            out.append(line)
            continue
        if in_web and re.match(r"^\s+port\s*:\s*\d+", line):
            indent = re.match(r"^(\s+)", line).group(1)
            out.append(f"{indent}port: {vp}")
            replaced = True
            continue
        out.append(line)

    if in_web and not replaced:
        out.append(f"  port: {vp}")
        replaced = True
    elif not saw_web:
        if out and out[-1].strip():
            out.append("")
        out.extend(["web:", f'  host: "{DEFAULT_HOST}"', f"  port: {vp}"])
        replaced = True

    if replaced:
        try:
            cfg_path.write_text("\n".join(out) + "\n", encoding="utf-8")
            return True
        except OSError:
            return False
    return False
