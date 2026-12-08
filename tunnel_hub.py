#!/usr/bin/env python3
"""Prisma Standalone Tunnel & Reverse Proxy Hub (v68).

Runs independently on a gateway port (default 8000) so a SINGLE free Tunnel
(e.g., ngrok 1 static domain or 1 Cloudflare Tunnel) can serve:
  - Prisma Web & Multi-Bot Webhooks (default fallback -> http://127.0.0.1:8765)
  - ANY unrelated local apps/webhooks via /proxy/<name> or custom prefixes
    configured in workspace_memory/tunnel_hub.json (hot-reloaded live!).

Even if you restart or update Prisma, unrelated apps/webhooks stay online 24/7!
"""

from __future__ import annotations

import argparse
import json
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.channels.tunnel_manager import TunnelProxyManager  # noqa: E402

HUB_VERSION = "v131"


def make_hub_handler(manager: TunnelProxyManager, listen_port: int):
    class TunnelHubHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def handle(self) -> None:
            try:
                super().handle()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return

        def _dispatch(self) -> None:
            if self.path.split("?", 1)[0] == "/_hub/health":
                manager.load()
                payload = json.dumps(
                    {
                        "ok": True,
                        "service": "prisma-tunnel-hub",
                        "version": HUB_VERSION,
                        "port": getattr(self.server, "server_address", (None, listen_port))[1] or listen_port,
                        "prisma_target": f"http://127.0.0.1:{manager.prisma_port}",
                        "routes_count": len([r for r in manager.routes if r.enabled]),
                        "tunnel_running": manager.is_tunnel_running(),
                        "active_public_url": manager.active_public_url(),
                    },
                    ensure_ascii=False,
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            length = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(length) if length > 0 else b""
            req_headers = {k: v for k, v in self.headers.items()}
            client_ip = self.client_address[0] if self.client_address else "127.0.0.1"
            orig_host = self.headers.get("Host", "")

            matched = manager.match_route(self.path)
            if matched is not None:
                _, target_url = matched
            else:
                manager.load()
                raw_path_only = self.path.split("?", 1)[0]
                if manager.hide_prisma_web_on_hub and not raw_path_only.startswith("/api/webhooks/"):
                    msg_404 = b"404 Not Found"
                    self.send_response(404)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(msg_404)))
                    self.end_headers()
                    self.wfile.write(msg_404)
                    return
                target_url = f"http://127.0.0.1:{manager.prisma_port}{self.path}"

            is_sse = (
                "text/event-stream" in str(self.headers.get("Accept", "")).lower()
                or self.path.split("?", 1)[0].endswith("/api/events")
            )
            if is_sse and self.command == "GET":
                import httpx
                from src.channels.tunnel_manager import HOP_BY_HOP_HEADERS
                fwd_h = {k: v for k, v in req_headers.items() if k.lower() not in HOP_BY_HOP_HEADERS}
                fwd_h["X-Forwarded-For"] = client_ip
                if orig_host:
                    fwd_h.setdefault("X-Forwarded-Host", orig_host)
                try:
                    with httpx.Client(timeout=None, follow_redirects=False) as sclient:
                        with sclient.stream("GET", target_url, headers=fwd_h) as sresp:
                            self.send_response(sresp.status_code)
                            for k, v in sresp.headers.items():
                                if k.lower() in HOP_BY_HOP_HEADERS:
                                    continue
                                self.send_header(k, v)
                            self.send_header("Cache-Control", "no-cache")
                            self.end_headers()
                            for chunk in sresp.iter_bytes():
                                if chunk:
                                    self.wfile.write(chunk)
                                    self.wfile.flush()
                except Exception:
                    pass
                return

            status, resp_headers, resp_body = manager.forward_http(
                method=self.command,
                target_url=target_url,
                headers=req_headers,
                body=body,
                client_ip=client_ip,
                orig_host=orig_host,
            )
            self.send_response(status)
            for k, v in resp_headers:
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(resp_body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(resp_body)

        def do_GET(self) -> None:
            self._dispatch()

        def do_POST(self) -> None:
            self._dispatch()

        def do_PUT(self) -> None:
            self._dispatch()

        def do_PATCH(self) -> None:
            self._dispatch()

        def do_DELETE(self) -> None:
            self._dispatch()

        def do_OPTIONS(self) -> None:
            self._dispatch()

        def do_HEAD(self) -> None:
            self._dispatch()

    return TunnelHubHandler


class ReusableTunnelHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def main(argv: list[str] | None = None) -> int:
    from src.port_manager import bind_http_server_with_fallback, get_preferred_port, save_runtime_ports

    parser = argparse.ArgumentParser(description=f"Prisma Standalone Tunnel & Reverse Proxy Hub ({HUB_VERSION})")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=None, help="Gateway port (default: remembered hub port or 8000; auto-switches on conflict)")
    parser.add_argument("--prisma-port", type=int, default=None, help="Prisma Web port (default: remembered web port or 8765)")
    parser.add_argument(
        "--state",
        default=str(PROJECT_ROOT / "workspace_memory" / "tunnel_hub.json"),
        help="Shared tunnel_hub.json state file path",
    )
    parser.add_argument("--tunnel", action="store_true", help="Also auto-start configured cloudflared/ngrok tunnel")
    args = parser.parse_args(argv)

    state_dir = Path(args.state).resolve().parent
    runtime_ports_path = state_dir / "runtime_ports.json"
    preferred_hub_port = get_preferred_port(
        "hub",
        explicit_port=args.port,
        project_root=PROJECT_ROOT,
        env_var="PRISMA_HUB_PORT",
        state_path=runtime_ports_path,
    )
    prisma_port = get_preferred_port(
        "web",
        explicit_port=args.prisma_port,
        project_root=PROJECT_ROOT,
        env_var="PRISMA_PORT",
        state_path=runtime_ports_path,
    )

    mgr = TunnelProxyManager(state_path=args.state, prisma_port=prisma_port)
    exclude_set = {prisma_port} if prisma_port > 0 else set()
    server, actual_port = bind_http_server_with_fallback(
        ReusableTunnelHTTPServer,
        args.host,
        preferred_hub_port,
        make_hub_handler(mgr, preferred_hub_port),
        exclude_ports=exclude_set,
    )
    mgr.standalone_port = actual_port
    mgr.prisma_port = prisma_port
    mgr.save()
    save_runtime_ports(PROJECT_ROOT, hub_port=actual_port, web_port=prisma_port, state_path=runtime_ports_path)

    if preferred_hub_port > 0 and actual_port != preferred_hub_port:
        print(f"[TunnelHub] Port {preferred_hub_port} is busy -> switched to {actual_port} (remembered for next launch)")

    if args.tunnel:
        ok, msg, _ = mgr.start_tunnel(target_port=actual_port)
        print(f"[TunnelHub] {msg}")

    print(f"=== Prisma Standalone Tunnel & Reverse Proxy Hub ({HUB_VERSION}) ===")
    print(f"Gateway listening on : http://{args.host}:{actual_port}")
    print(f"Default Prisma target: http://127.0.0.1:{mgr.prisma_port}")
    print(f"Shared routes config : {mgr.state_path}")
    print("Tip: ชี้ 1 Tunnel ฟรี (ngrok / cloudflared) มาที่พอร์ตนี้ เพื่อแชร์ให้ Prisma และแอปอื่นทั้งเครื่องพร้อมกัน!")

    def _shutdown(*_a: Any) -> None:
        mgr.stop_tunnel()
        server.shutdown()

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)
    try:
        server.serve_forever()
    finally:
        mgr.stop_tunnel()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
