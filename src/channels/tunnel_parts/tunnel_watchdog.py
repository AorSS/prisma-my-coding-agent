"""Modular mixin part 03 for TunnelProxyManager."""

from __future__ import annotations

"""Universal Tunnel & Reverse Proxy Hub Manager for Prisma (Built-in + Standalone Companion)."""
import json
import os
import re
import shutil
import subprocess
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
import httpx
HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
    "content-encoding",
}
FATAL_TUNNEL_ERROR_PATTERNS = (
    "err_ngrok_334",
    "err_ngrok_108",
    "err_ngrok_4018",
    "already online",
    "invalid authtoken",
    "authentication failed",
    "usage of ngrok requires a verified account",
    "limited to 1 simultaneous ngrok agent",
)
RESERVED_BUILTIN_PREFIXES = ("/api/", "/static/", "/_hub/")

from src.channels.tunnel_parts.models import _is_fatal_tunnel_error, _port_matches_addr, ProxyRoute


class TunnelProxyManagerMixin03:
    def start_tunnel(
        self,
        target_port: int | None = None,
        replace_existing: bool = False,
    ) -> tuple[bool, str, str]:
        """Launch a managed cloudflared or ngrok tunnel pointing at Prisma or Standalone Hub."""
        with self._lock:
            self.load()
            if self.provider == "external":
                if not self.public_base_url.startswith("https://"):
                    return False, "โหมด External/Custom Domain กรุณาระบุ Public Base URL ที่ขึ้นต้นด้วย https:// ก่อนครับ", ""
                return True, f"ใช้ External Tunnel / Domain เดิม: {self.public_base_url}", self.public_base_url

            self.stop_tunnel()
            self._live_url = ""
            self._last_error = ""
            self._fatal_error = False
            self._logs = []

            port = int(target_port or (self.standalone_port if self.mode == "standalone" else self.prisma_port))
            cmd: list[str] = []
            proc_env = os.environ.copy()

            if self.provider == "cloudflared_quick":
                exe = shutil.which("cloudflared")
                if not exe:
                    self._last_error = "ยังไม่ได้ติดตั้ง cloudflared บนเครื่อง (ติดตั้งได้จาก https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/)"
                    return False, self._last_error, ""
                cmd = [exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"]
            elif self.provider in ("cloudflared_token", "cloudflare_named"):
                exe = shutil.which("cloudflared")
                if not exe:
                    self._last_error = "ยังไม่ได้ติดตั้ง cloudflared บนเครื่อง (ติดตั้งได้จาก https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/)"
                    self._logs.append(f"[ERROR] {self._last_error}")
                    return False, self._last_error, ""
                if not self.cloudflared_token:
                    self._last_error = "กรุณาใส่ Cloudflare Tunnel Token (ขึ้นต้นด้วย eyJh...) ก่อนเริ่มใช้งานโหมด Cloudflare Named Tunnel"
                    self._logs.append(f"[ERROR] {self._last_error}")
                    return False, self._last_error, ""
                cmd = [exe, "tunnel", "--no-autoupdate", "run", "--token", self.cloudflared_token]
            elif self.provider == "ngrok":
                exe = shutil.which("ngrok")
                if not exe:
                    self._last_error = "ยังไม่ได้ติดตั้ง ngrok บนเครื่อง (ติดตั้งได้จาก https://ngrok.com/download)"
                    return False, self._last_error, ""

                # Check if another ngrok is already running on :4040 before spawning!
                existing = self.inspect_ngrok_tunnels()
                dom_clean = self.ngrok_domain.replace("https://", "").replace("http://", "").strip("/").lower()
                if existing:
                    matched_same_port = [t for t in existing if _port_matches_addr(t["addr"], port)]
                    if matched_same_port and not replace_existing:
                        pu = matched_same_port[0]["public_url"]
                        self._live_url = pu
                        self.public_base_url = pu
                        self.save()
                        return True, f"ตรวจพบ ngrok กำลังชี้ไปที่พอร์ต {port} อยู่แล้ว: {pu}", pu
                    if replace_existing:
                        self._terminate_existing_ngrok()
                    else:
                        first_t = existing[0]
                        self._fatal_error = True
                        self._last_error = (
                            f"ตรวจพบ ngrok ตัวอื่นกำลังรันอยู่แล้ว ({first_t['public_url']} → {first_t['addr']}) "
                            f"ซึ่งไม่ใช่พอร์ต {port} ทำให้เปิดซ้อนไม่ได้ (ERR_NGROK_334/108) — "
                            f"กดปุ่ม 'ปิด ngrok ตัวเก่าแล้วเปิดใหม่' หรือเปลี่ยนพอร์ต Standalone Hub ให้ตรงกัน"
                        )
                        return False, self._last_error, ""

                cmd = [exe, "http", str(port)]
                if dom_clean:
                    cmd.extend(["--domain", dom_clean])
                if self.ngrok_authtoken:
                    proc_env["NGROK_AUTHTOKEN"] = self.ngrok_authtoken
            else:
                return False, f"ไม่รู้จัก Tunnel provider '{self.provider}'", ""

            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    env=proc_env,
                )
                self._proc = proc
            except Exception as exc:
                self._last_error = f"เปิดคำสั่ง Tunnel ไม่สำเร็จ: {exc}"
                return False, self._last_error, ""

            url_found = threading.Event()
            cf_ready = threading.Event()
            self._cf_connected = False

            def _mask_secrets(s: str) -> str:
                masked = re.sub(r"eyJ[A-Za-z0-9_-]{12,}", "eyJ***MASKED_TOKEN***", s)
                if self.cloudflared_token and self.cloudflared_token in masked:
                    masked = masked.replace(self.cloudflared_token, "***MASKED_TOKEN***")
                return masked

            def _reader() -> None:
                assert proc.stdout is not None
                for raw_line in proc.stdout:
                    line = _mask_secrets(raw_line.strip())
                    if not line:
                        continue
                    self._logs.append(line[:240])
                    if len(self._logs) > 40:
                        self._logs[:] = self._logs[-40:]
                    low_line = line.lower()
                    m_cf = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", line)
                    if m_cf:
                        self._live_url = m_cf.group(0)
                        self._cf_connected = True
                        self.public_base_url = self._live_url
                        self.save()
                        url_found.set()
                    if self.provider in ("cloudflared_token", "cloudflare_named") and any(
                        ok_tok in low_line
                        for ok_tok in ("registered tunnel connection", "connection registered", "serving tunnel")
                    ):
                        self._cf_connected = True
                        if self.public_base_url:
                            self._live_url = self.public_base_url
                        cf_ready.set()
                    if _is_fatal_tunnel_error(line) or "provided tunnel token is not valid" in low_line or "unauthorized" in low_line:
                        self._fatal_error = True
                        self._last_error = line[:220]
                    elif "ERR" in line and "error" in low_line:
                        self._last_error = line[:200]

            threading.Thread(target=_reader, name="Prisma-TunnelReader", daemon=True).start()

            if self.provider == "cloudflared_quick":
                url_found.wait(timeout=8.0)
            elif self.provider in ("cloudflared_token", "cloudflare_named"):
                cf_ready.wait(timeout=5.0)
                if self.public_base_url and proc.poll() is None:
                    self._live_url = self.public_base_url
            elif self.provider == "ngrok":
                deadline = time.time() + 6.0
                time.sleep(0.8)
                while time.time() < deadline and not self._live_url:
                    if proc.poll() is not None:
                        break
                    for t in self.inspect_ngrok_tunnels():
                        pu = t["public_url"]
                        if pu.startswith("https://") and _port_matches_addr(t["addr"], port):
                            self._live_url = pu
                            self.public_base_url = pu
                            self.save()
                            break
                    if not self._live_url:
                        time.sleep(0.45)
                # Confirm child process didn't immediately crash with ERR_NGROK_334/4018
                time.sleep(0.4)
            elif self.provider == "cloudflared_token" and self.public_base_url:
                self._live_url = self.public_base_url

            if proc.poll() is not None:
                err = self._last_error or (self._logs[-1] if self._logs else "Tunnel process exited immediately.")
                self._last_error = err
                if _is_fatal_tunnel_error(err):
                    self._fatal_error = True
                self._proc = None
                return False, f"Tunnel หยุดทำงานทันที: {err}", ""

            self._target_port_active = port
            self._start_watchdog_locked()
            live = self.active_public_url()
            msg = (
                f"เปิด Tunnel ({self.provider}) ชี้ไปที่พอร์ต {port} สำเร็จ (Auto-Reconnect Watchdog เปิดอยู่): {live}"
                if live
                else f"เปิด Tunnel ({self.provider}) ชี้ไปที่พอร์ต {port} แล้ว (Watchdog เปิดอยู่ — กำลังรอรับ Public URL...)"
            )
            return True, msg, live

    def _start_watchdog_locked(self) -> None:
        """Start background Auto-Reconnect Watchdog to revive cloudflared/ngrok if it dies after a network drop."""
        if self._watchdog_thread is not None and self._watchdog_thread.is_alive():
            return
        self._watchdog_stop = threading.Event()
        stop_ev = self._watchdog_stop

        def _watch() -> None:
            backoff = 3.0
            consecutive_failures = 0
            while not stop_ev.is_set():
                if stop_ev.wait(5.0):
                    break
                with self._lock:
                    if stop_ev.is_set() or self.provider == "external" or self._fatal_error:
                        break
                    proc = self._proc
                    if proc is None:
                        break
                    if proc.poll() is None:
                        backoff = 3.0
                        consecutive_failures = 0
                        continue
                    prev_url = self.active_public_url()
                    port = self._target_port_active
                if stop_ev.wait(backoff):
                    break
                backoff = min(30.0, backoff * 1.8)
                ok, err_msg, new_url = self.start_tunnel(target_port=port)
                if ok:
                    consecutive_failures = 0
                    with self._lock:
                        self._restart_count += 1
                        self._last_restart_at = time.strftime("%H:%M:%S")
                    if new_url and new_url != prev_url and callable(self.on_url_change):
                        try:
                            self.on_url_change(new_url)
                        except Exception:
                            pass
                else:
                    consecutive_failures += 1
                    if self._fatal_error or _is_fatal_tunnel_error(err_msg) or consecutive_failures >= 5:
                        with self._lock:
                            self._watchdog_stop.set()
                        break

        th = threading.Thread(target=_watch, name="Prisma-TunnelWatchdog", daemon=True)
        self._watchdog_thread = th
        th.start()

