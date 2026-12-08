"""Static assets, PWA Service Worker, icons, bundled CSS/JS, Gzip/ETag caching, and HTML composer routes."""

from __future__ import annotations

import gzip
import hashlib
import mimetypes
import re
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from src.web.template_engine import render_html_template

_BUNDLE_CACHE: dict[str, tuple[float, bytes, bytes, str]] = {}
_CSS_IMPORT_RE = re.compile(r"""@import\s+(?:url\(\s*)?['"]([^'"]+)['"]\s*\)?\s*;""")
_SCRIPT_SRC_RE = re.compile(r"""<script\s+src="(/static/js/[^"]+)"\s*></script>""")

_LAZY_RICH_LIBS_SNIPPET = """<script>
(function(){
  if (window.ensurePrismaRichLibs) return;
  let _hljsP = null, _mmdP = null;
  function loadScript(src){
    return new Promise((res, rej) => {
      const s = document.createElement('script'); s.src = src; s.async = true;
      s.onload = res; s.onerror = rej; document.head.appendChild(s);
    });
  }
  window.ensurePrismaRichLibs = function(needMermaid, needHljs){
    const tasks = [];
    if (needHljs && !window.hljs) {
      _hljsP = _hljsP || loadScript('https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.10.0/build/highlight.min.js').catch(()=>{});
      tasks.push(_hljsP);
    }
    if (needMermaid && !window.mermaid) {
      _mmdP = _mmdP || loadScript('https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js').catch(()=>{});
      tasks.push(_mmdP);
    }
    return Promise.all(tasks);
  };
  const _obs = new MutationObserver(() => {
    const needM = !window.mermaid && !!document.querySelector('.mermaid-block[data-mermaid-pending="1"]');
    const needH = !window.hljs && !!document.querySelector('.msg-body pre code');
    if (needM || needH) {
      window.ensurePrismaRichLibs(needM, needH).then(() => {
        if (needM && typeof window.renderPendingMermaidBlocks === 'function') window.renderPendingMermaidBlocks();
        if (needH && window.hljs) document.querySelectorAll('.msg-body pre code:not(.hljs)').forEach(el => { try { window.hljs.highlightElement(el); } catch(_){} });
      });
    }
  });
  document.addEventListener('DOMContentLoaded', () => {
    const m = document.getElementById('messages');
    if (m) _obs.observe(m, { childList: true, subtree: true });
  });
})();
</script>"""


def _flatten_css_file(path: Path, seen: set[Path]) -> str:
    resolved = path.resolve()
    if resolved in seen or not resolved.exists():
        return ""
    seen.add(resolved)
    raw = resolved.read_text(encoding="utf-8")

    def _repl(match: re.Match[str]) -> str:
        rel = match.group(1).strip()
        if rel.startswith(("http://", "https://", "//")):
            return match.group(0)
        child = (resolved.parent / rel).resolve()
        return _flatten_css_file(child, seen)

    return _CSS_IMPORT_RE.sub(_repl, raw)


def _latest_mtime(files: list[Path]) -> float:
    mt = 0.0
    for f in files:
        try:
            m = f.stat().st_mtime
            if m > mt:
                mt = m
        except OSError:
            pass
    return mt


def get_css_bundle(static_dir: Path) -> tuple[bytes, bytes, str]:
    css_dir = static_dir / "css"
    all_css = list(css_dir.rglob("*.css")) if css_dir.exists() else []
    mt = _latest_mtime(all_css)
    cached = _BUNDLE_CACHE.get("css")
    if cached and cached[0] == mt:
        return cached[1], cached[2], cached[3]
    seen: set[Path] = set()
    parts = [
        _flatten_css_file(css_dir / "prisma-base.css", seen),
        _flatten_css_file(css_dir / "prisma-theme.css", seen),
    ]
    raw = "\n".join(parts).encode("utf-8")
    gz = gzip.compress(raw, compresslevel=6)
    etag = '"' + hashlib.sha1(raw).hexdigest()[:16] + '"'
    _BUNDLE_CACHE["css"] = (mt, raw, gz, etag)
    return raw, gz, etag


def get_js_bundle(static_dir: Path) -> tuple[bytes, bytes, str]:
    scripts_html = static_dir / "partials" / "scripts.html"
    js_dir = static_dir / "js"
    all_js = ([scripts_html] if scripts_html.exists() else []) + (list(js_dir.rglob("*.js")) if js_dir.exists() else [])
    mt = _latest_mtime(all_js)
    cached = _BUNDLE_CACHE.get("js")
    if cached and cached[0] == mt:
        return cached[1], cached[2], cached[3]
    srcs = _SCRIPT_SRC_RE.findall(scripts_html.read_text(encoding="utf-8")) if scripts_html.exists() else []
    chunks: list[str] = []
    for src in srcs:
        rel = src.replace("/static/", "", 1).lstrip("/")
        fp = (static_dir / rel).resolve()
        if fp.exists() and fp.is_file():
            chunks.append(f"/* === {rel} === */\n" + fp.read_text(encoding="utf-8") + ";\n")
    raw = "\n".join(chunks).encode("utf-8")
    gz = gzip.compress(raw, compresslevel=6)
    etag = '"' + hashlib.sha1(raw).hexdigest()[:16] + '"'
    _BUNDLE_CACHE["js"] = (mt, raw, gz, etag)
    return raw, gz, etag


def optimize_live_html(
    html: str,
    server_version: str,
    *,
    css_hash: str = "",
    js_hash: str = "",
) -> str:
    ver = re.sub(r"[^a-zA-Z0-9._-]+", "", str(server_version or "v1.0.0-alpha"))
    c_hash = re.sub(r"[^a-zA-Z0-9_-]+", "", str(css_hash or ""))[:12]
    j_hash = re.sub(r"[^a-zA-Z0-9_-]+", "", str(js_hash or ""))[:12]
    css_ver = f"{ver}-{c_hash}" if c_hash else ver
    js_ver = f"{ver}-{j_hash}" if j_hash else ver
    # 1. Replace 34-file 3-level CSS @import waterfall with 1 pre-flattened CSS bundle
    html = re.sub(
        r"""<link\s+rel="stylesheet"\s+href="/static/css/prisma-base\.css"\s*/>\s*<link\s+rel="stylesheet"\s+href="/static/css/prisma-theme\.css"\s*/>""",
        f'<link rel="stylesheet" href="/static/bundle/prisma-app.css?v={css_ver}" />',
        html,
        count=1,
    )
    # 2. Remove heavy runtime Tailwind Play CDN compiler + eager 2MB Mermaid/Highlight.js (replace with lazy loader)
    html = re.sub(r"""<script>window\.tailwind\s*=[^<]*</script>\s*""", "", html)
    html = re.sub(r"""<script\s+src="https://cdn\.tailwindcss\.com"[^>]*></script>\s*""", "", html)
    html = re.sub(r"""<script\s+src="https://cdn\.jsdelivr\.net/gh/highlightjs/cdn-release@[^"]+"[^>]*></script>\s*""", "", html)
    html = re.sub(r"""<script\s+src="https://cdn\.jsdelivr\.net/npm/mermaid@[^"]+"[^>]*></script>\s*""", _LAZY_RICH_LIBS_SNIPPET + "\n", html)
    # 3. Replace 55 separate /static/js/*.js tags with 1 concatenated JS bundle
    matches = list(_SCRIPT_SRC_RE.finditer(html))
    if len(matches) >= 5:
        first_start = matches[0].start()
        last_end = matches[-1].end()
        html = html[:first_start] + f'<script src="/static/bundle/prisma-app.js?v={js_ver}"></script>' + html[last_end:]
    return html


def _accepts_gzip(handler: Any) -> bool:
    hdrs = getattr(handler, "headers", None)
    ae = str(hdrs.get("Accept-Encoding") or "") if hdrs else ""
    return "gzip" in ae.lower()


def _send_bytes(
    handler: Any,
    raw: bytes,
    content_type: str,
    *,
    cache_control: str = "no-cache",
    etag: str | None = None,
    precompressed_gz: bytes | None = None,
    extra_headers: list[tuple[str, str]] | None = None,
) -> None:
    try:
        hdrs = getattr(handler, "headers", None)
        if etag and hdrs and str(hdrs.get("If-None-Match") or "").strip() == etag:
            handler.send_response(HTTPStatus.NOT_MODIFIED)
            handler.send_header("ETag", etag)
            handler.send_header("Cache-Control", cache_control)
            handler.end_headers()
            return
        use_gz = _accepts_gzip(handler) and len(raw) >= 1024
        payload = (precompressed_gz if precompressed_gz is not None else gzip.compress(raw, compresslevel=6)) if use_gz else raw
        handler.send_response(HTTPStatus.OK)
        handler.send_header("Content-Type", content_type)
        handler.send_header("Cache-Control", cache_control)
        if etag:
            handler.send_header("ETag", etag)
        if use_gz:
            handler.send_header("Content-Encoding", "gzip")
            handler.send_header("Vary", "Accept-Encoding")
        for hk, hv in (extra_headers or []):
            handler.send_header(hk, hv)
        handler.send_header("Content-Length", str(len(payload)))
        handler.end_headers()
        handler.wfile.write(payload)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        pass


def handle_static_get(
    self: Any,
    ctx: Any,
    path: str,
    qs: dict[str, Any],
    *,
    STATIC_DIR: Path,
    SERVER_VERSION: str,
    PROJECT_ROOT: Path,
) -> bool:
    if getattr(ctx, "api_only", False) and (
        path in ("/sw.js", "/sw-noti.js", "/manifest.json", "/favicon.ico")
        or path.startswith(("/static/", "/assets/"))
    ):
        self._send_json(
            {"ok": False, "code": "api_only_mode", "error": "UI and static assets are disabled in 100% pure API mode."},
            status=404,
        )
        return True

    if path == "/sw.js":
        sw_file = STATIC_DIR / "sw.js"
        if sw_file.exists():
            _send_bytes(
                self,
                sw_file.read_bytes(),
                "application/javascript; charset=utf-8",
                cache_control="no-cache",
                extra_headers=[("Service-Worker-Allowed", "/")],
            )
            return True

    if path in ("/manifest.json", "/favicon.svg", "/favicon.ico", "/icon-192.png", "/icon-512.png"):
        fname = "icon-192.png" if path == "/favicon.ico" else path.lstrip("/")
        target_f = STATIC_DIR / fname
        if target_f.exists():
            ctype = (
                "application/manifest+json; charset=utf-8" if fname.endswith(".json")
                else "image/svg+xml" if fname.endswith(".svg")
                else "image/png"
            )
            raw = target_f.read_bytes()
            etag = '"' + hashlib.sha1(raw).hexdigest()[:14] + '"'
            cc = "public, max-age=31536000, immutable" if qs.get("v") else "public, max-age=3600"
            _send_bytes(self, raw, ctype, cache_control=cc, etag=etag)
            return True

    if path == "/api/proxy/image":
        raw_url = str((qs.get("url") or [""])[0]).strip()
        if not raw_url:
            self._send_json({"ok": False, "error": "Missing url parameter"}, status=400)
            return True
        try:
            from ...tools.web_tools import WebTools
            img_bytes, img_ctype = WebTools.fetch_proxied_image(raw_url)
            _send_bytes(self, img_bytes, img_ctype, cache_control="public, max-age=3600")
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=502)
        return True

    if path == "/sw-noti.js":
        sw_js = (
            "self.addEventListener('install', () => self.skipWaiting());\n"
            "function _clearAll(){try{if(self.navigator&&self.navigator.clearAppBadge)self.navigator.clearAppBadge().catch(()=>{});}catch(_){}try{return self.registration.getNotifications().then(l=>l.forEach(n=>{try{n.close();}catch(_){}})).catch(()=>{});}catch(_){return Promise.resolve();}}\n"
            "self.addEventListener('activate', (e) => e.waitUntil(Promise.all([self.clients.claim(), _clearAll()])));\n"
            "self.addEventListener('message', (e) => { if(e&&e.data&&e.data.type==='PRISMA_CLEAR_BADGE') e.waitUntil(_clearAll()); });\n"
            "self.addEventListener('notificationclick', (event) => {\n"
            "  event.notification.close();\n"
            "  const sid = (event.notification.data && event.notification.data.session_id) || '';\n"
            "  const targetUrl = sid ? ('/#session=' + encodeURIComponent(sid)) : '/';\n"
            "  event.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((list) => {\n"
            "    for (const c of list) {\n"
            "      if (c && 'focus' in c) {\n"
            "        try { c.postMessage({ type: 'PRISMA_JUMP_SESSION', session_id: sid }); } catch (_) {}\n"
            "        return c.focus();\n"
            "      }\n"
            "    }\n"
            "    if (self.clients.openWindow) return self.clients.openWindow(targetUrl);\n"
            "  }));\n"
            "});\n"
        ).encode("utf-8")
        _send_bytes(
            self,
            sw_js,
            "application/javascript; charset=utf-8",
            cache_control="no-store, no-cache, must-revalidate",
            extra_headers=[("Service-Worker-Allowed", "/")],
        )
        return True

    if path == "/static/bundle/prisma-app.css":
        raw, gz, etag = get_css_bundle(STATIC_DIR)
        cc = "public, max-age=31536000, immutable" if qs.get("v") else "public, max-age=300"
        _send_bytes(self, raw, "text/css; charset=utf-8", cache_control=cc, etag=etag, precompressed_gz=gz)
        return True

    if path == "/static/bundle/prisma-app.js":
        raw, gz, etag = get_js_bundle(STATIC_DIR)
        cc = "public, max-age=31536000, immutable" if qs.get("v") else "public, max-age=300"
        _send_bytes(self, raw, "application/javascript; charset=utf-8", cache_control=cc, etag=etag, precompressed_gz=gz)
        return True

    if path == "/" or path == "/index.html":
        if ctx.api_only:
            self._send_json({
                "ok": True,
                "service": "prisma-core-api",
                "version": SERVER_VERSION,
                "api_version": "v1",
                "headless": True,
                "health": "/api/v1/health",
                "openapi": "/api/v1/openapi.json",
                "docs": "/api/v1/docs",
                "endpoints_prefix": "/api/v1",
            })
            return True
        dist_idx = STATIC_DIR / "dist" / "index.html"
        idx_file = dist_idx if dist_idx.exists() and dist_idx.is_file() else (STATIC_DIR / "index.html")
        if idx_file == (STATIC_DIR / "index.html"):
            rendered = render_html_template(idx_file, base_dir=STATIC_DIR)
            if not (qs.get("raw") and qs["raw"][0] == "1"):
                _, _, css_etag = get_css_bundle(STATIC_DIR)
                _, _, js_etag = get_js_bundle(STATIC_DIR)
                rendered = optimize_live_html(
                    rendered,
                    SERVER_VERSION,
                    css_hash=css_etag.strip('"')[:10],
                    js_hash=js_etag.strip('"')[:10],
                )
            html_bytes = rendered.encode("utf-8")
        else:
            html_bytes = idx_file.read_bytes()
        _send_bytes(self, html_bytes, "text/html; charset=utf-8", cache_control="no-store, no-cache, must-revalidate")
        return True

    if path.startswith("/static/") or path.startswith("/assets/"):
        rel_st = unquote(path[len("/static/"):] if path.startswith("/static/") else ("dist/" + path.lstrip("/"))).lstrip("/")
        target_st = (STATIC_DIR / rel_st).resolve()
        try:
            target_st.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self._send_json({"error": "Forbidden"}, status=403)
            return True
        if not target_st.exists() or not target_st.is_file():
            self._send_json({"error": "Not found"}, status=404)
            return True
        mime = mimetypes.guess_type(target_st.name)[0] or "application/octet-stream"
        if target_st.suffix == ".css":
            mime = "text/css; charset=utf-8"
        elif target_st.suffix in (".js", ".mjs"):
            mime = "application/javascript; charset=utf-8"
        data = target_st.read_bytes()
        etag = '"' + hashlib.sha1(data).hexdigest()[:14] + '"'
        cc = "public, max-age=31536000, immutable" if qs.get("v") else "public, max-age=300"
        _send_bytes(self, data, mime, cache_control=cc, etag=etag)
        return True

    m_up = re.match(r"^/api/uploads/(.+)$", path)
    if m_up:
        rel_sub = unquote(m_up.group(1)).lstrip("/")
        target = (ctx.uploads_dir / rel_sub).resolve()
        try:
            target.relative_to(ctx.uploads_dir.resolve())
        except ValueError:
            self._send_json({"error": "Forbidden"}, status=403)
            return True
        if not target.exists() or not target.is_file():
            self._send_json({"error": "File not found"}, status=404)
            return True
        mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        data = target.read_bytes()
        _send_bytes(self, data, mime, cache_control="public, max-age=86400")
        return True

    m_fb_get = re.match(r"^/api/webhooks/facebook(?:/([^/]+))?$", path)
    if m_fb_get:
        bot_name = m_fb_get.group(1) or "facebook"
        ok, text = ctx.bot_bridge.verify_facebook_webhook(
            mode=(qs.get("hub.mode") or [""])[0],
            verify_token=(qs.get("hub.verify_token") or [""])[0],
            challenge=(qs.get("hub.challenge") or [""])[0],
            bot_name=bot_name,
        )
        body = text.encode("utf-8")
        self.send_response(200 if ok else 403)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return True
    return False
