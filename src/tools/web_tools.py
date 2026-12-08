"""Resilient Real-Time Multi-Engine Web Search & Web Fetch (Google News RSS Dated + DuckDuckGo HTML/Lite + Bing + Wikipedia + Optional Tavily/SearXNG)."""

from __future__ import annotations

import html as html_lib
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

import httpx


def _strip_html_to_text(raw_html: str) -> str:
    """Convert raw HTML to clean, compact readable text without external dependencies."""
    cleaned = re.sub(r"(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", raw_html)
    cleaned = re.sub(r"(?i)<(br|p|div|li|tr|h[1-6]|section|article)[^>]*>", "\n", cleaned)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = html_lib.unescape(cleaned)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    compact = "\n".join(ln for ln in lines if ln)
    return compact


def parse_google_news_rss(raw_xml: str, max_results: int = 6) -> list[dict[str, str]]:
    """Parse Google News RSS XML into fresh, dated search results sorted newest-first."""
    results: list[dict[str, str]] = []
    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError:
        return results

    parsed_rows: list[tuple[float, dict[str, str]]] = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_raw = (item.findtext("pubDate") or "").strip()
        source = (item.findtext("source") or "").strip()
        desc_raw = (item.findtext("description") or "").strip()
        ts = 0.0
        date_label = ""
        if pub_raw:
            try:
                dt = parsedate_to_datetime(pub_raw)
                ts = dt.timestamp()
                date_label = dt.strftime("%Y-%m-%d")
            except Exception:
                date_label = pub_raw[:16]
        snippet_parts = []
        if date_label:
            snippet_parts.append(f"[{date_label}]")
        if source:
            snippet_parts.append(f"({source})")
        clean_desc = _strip_html_to_text(desc_raw)[:220]
        if clean_desc and clean_desc != title:
            snippet_parts.append(clean_desc)
        if title and link:
            parsed_rows.append(
                (
                    ts,
                    {
                        "title": title,
                        "url": link,
                        "date": date_label,
                        "snippet": " ".join(snippet_parts).strip(),
                    },
                )
            )
    parsed_rows.sort(key=lambda x: x[0], reverse=True)
    for _, row in parsed_rows[: max(1, min(max_results, 10))]:
        results.append(row)
    return results


def parse_duckduckgo_html(raw_html: str, max_results: int = 5) -> list[dict[str, str]]:
    """Parse DuckDuckGo HTML or Lite search results cleanly into [{title, url, snippet}]."""
    results: list[dict[str, str]] = []
    link_pattern = re.compile(
        r'<a[^>]*class="[^"]*(?:result__a|result-link)[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        flags=re.IGNORECASE | re.DOTALL,
    )
    snippet_pattern = re.compile(
        r'class="[^"]*(?:result__snippet|result-snippet)[^"]*"[^>]*>(.*?)</(?:a|div|span|td)>',
        flags=re.IGNORECASE | re.DOTALL,
    )
    links = link_pattern.findall(raw_html)
    snippets = snippet_pattern.findall(raw_html)

    for idx, (href, raw_title) in enumerate(links[: max(1, min(max_results, 10))]):
        url = html_lib.unescape(href)
        if "uddg=" in url:
            qs = parse_qs(urlparse(url).query)
            if qs.get("uddg"):
                url = unquote(qs["uddg"][0])
        if url.startswith("//"):
            url = "https:" + url
        title = re.sub(r"<[^>]+>", "", html_lib.unescape(raw_title)).strip()
        snippet = ""
        if idx < len(snippets):
            snippet = re.sub(r"<[^>]+>", "", html_lib.unescape(snippets[idx])).strip()
        if title and url.startswith(("http://", "https://")):
            results.append({"title": title, "url": url, "snippet": snippet})
    return results


def parse_bing_html(raw_html: str, max_results: int = 5) -> list[dict[str, str]]:
    """Fallback parser for Bing HTML organic results."""
    results: list[dict[str, str]] = []
    blocks = re.findall(r'<li[^>]*class="[^"]*b_algo[^"]*"[^>]*>(.*?)</li>', raw_html, flags=re.IGNORECASE | re.DOTALL)
    for blk in blocks[: max(1, min(max_results, 10))]:
        m_link = re.search(r'<h2[^>]*>.*?<a[^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>', blk, flags=re.IGNORECASE | re.DOTALL)
        if not m_link:
            continue
        url = html_lib.unescape(m_link.group(1))
        title = re.sub(r"<[^>]+>", "", html_lib.unescape(m_link.group(2))).strip()
        m_snip = re.search(r'<p[^>]*>(.*?)</p>', blk, flags=re.IGNORECASE | re.DOTALL)
        snippet = re.sub(r"<[^>]+>", "", html_lib.unescape(m_snip.group(1))).strip() if m_snip else ""
        if title and url:
            results.append({"title": title, "url": url, "snippet": snippet[:320]})
    return results


class WebTools:
    """Real-time dated web research tools (Google News RSS + DDG + Bing + Wikipedia) usable in Chat & Background Loops."""

    def __init__(
        self,
        provider: str = "duckduckgo",
        api_key: str = "",
        api_key_env: str = "WEB_SEARCH_API_KEY",
        base_url: str = "",
        timeout_seconds: int = 20,
    ) -> None:
        self.provider = (provider or "duckduckgo").strip().lower()
        self.api_key = api_key
        self.api_key_env = api_key_env
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._headers = {
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        }

    def _resolved_key(self) -> str:
        if self.api_key_env and os.environ.get(self.api_key_env):
            return os.environ[self.api_key_env].strip()
        return (self.api_key or "").strip()

    def _search_zero_key_resilient(self, q: str, limit: int) -> list[dict[str, str]]:
        combined: list[dict[str, str]] = []
        seen_urls: set[str] = set()
        has_thai = bool(re.search(r"[\u0E00-\u0E7F]", q))

        def _add(rows: list[dict[str, str]]) -> None:
            for r in rows:
                u = r.get("url", "")
                if u and u not in seen_urls:
                    seen_urls.add(u)
                    combined.append(r)

        # Layer 1: Google News RSS (Real-time dated 2026 news, zero CAPTCHA, never stale!)
        try:
            hl, gl, ceid = ("th", "TH", "TH:th") if has_thai else ("en-US", "US", "US:en")
            rss_url = f"https://news.google.com/rss/search?q={quote_plus(q)}&hl={hl}&gl={gl}&ceid={ceid}"
            resp = httpx.get(rss_url, headers=self._headers, timeout=min(6, self.timeout_seconds), follow_redirects=True)
            if resp.status_code == 200 and "<item>" in resp.text:
                _add(parse_google_news_rss(resp.text, max_results=min(limit, 5)))
        except Exception:
            pass

        # Layer 2: DuckDuckGo HTML (general web / docs)
        if len(combined) < limit:
            try:
                resp = httpx.post(
                    "https://html.duckduckgo.com/html/",
                    data={"q": q},
                    headers=self._headers,
                    timeout=min(6, self.timeout_seconds),
                    follow_redirects=True,
                )
                if resp.status_code == 200:
                    _add(parse_duckduckgo_html(resp.text, max_results=limit))
            except Exception:
                pass

        # Layer 3: DuckDuckGo Lite
        if len(combined) < limit:
            try:
                resp = httpx.post(
                    "https://lite.duckduckgo.com/lite/",
                    data={"q": q},
                    headers=self._headers,
                    timeout=min(6, self.timeout_seconds),
                    follow_redirects=True,
                )
                if resp.status_code == 200:
                    _add(parse_duckduckgo_html(resp.text, max_results=limit))
            except Exception:
                pass

        # Layer 4: Bing HTML
        if len(combined) < limit:
            try:
                resp = httpx.get(
                    "https://www.bing.com/search",
                    params={"q": q},
                    headers=self._headers,
                    timeout=min(6, self.timeout_seconds),
                    follow_redirects=True,
                )
                if resp.status_code == 200:
                    _add(parse_bing_html(resp.text, max_results=limit))
            except Exception:
                pass

        # Layer 5: Wikipedia OpenSearch fallback (only if nothing else found)
        if not combined:
            try:
                wiki_host = "th.wikipedia.org" if has_thai else "en.wikipedia.org"
                resp = httpx.get(
                    f"https://{wiki_host}/w/api.php",
                    params={"action": "opensearch", "search": q, "limit": limit, "namespace": 0, "format": "json"},
                    headers=self._headers,
                    timeout=min(6, self.timeout_seconds),
                )
                if resp.status_code == 200:
                    arr = resp.json()
                    if isinstance(arr, list) and len(arr) >= 4:
                        _add(
                            [
                                {"title": str(t), "url": str(u), "snippet": str(d or "")[:320]}
                                for t, d, u in zip(arr[1], arr[2], arr[3])
                                if t and u
                            ]
                        )
            except Exception:
                pass

        return combined[:limit]

    def web_search(self, query: str, max_results: int = 6) -> str:
        """Search the live internet with dated Google News RSS + web engines and return Markdown titles, dates, URLs, and snippets."""
        q = (query or "").strip()
        if not q:
            return "ERROR: Search query must not be empty."
        limit = max(1, min(int(max_results or 6), 10))
        today_str = datetime.now().strftime("%Y-%m-%d")

        try:
            items: list[dict[str, str]] = []
            if self.provider == "tavily":
                key = self._resolved_key()
                if not key:
                    return "ERROR: Tavily API key is not configured (set WEB_SEARCH_API_KEY)."
                resp = httpx.post(
                    self.base_url or "https://api.tavily.com/search",
                    json={"api_key": key, "query": q, "max_results": limit},
                    timeout=min(6, self.timeout_seconds),
                )
                resp.raise_for_status()
                for r in (resp.json().get("results") or [])[:limit]:
                    items.append(
                        {
                            "title": str(r.get("title", "")),
                            "url": str(r.get("url", "")),
                            "snippet": str(r.get("content", ""))[:320],
                        }
                    )
            elif self.provider == "searxng" and self.base_url:
                resp = httpx.get(
                    f"{self.base_url}/search",
                    params={"q": q, "format": "json"},
                    headers=self._headers,
                    timeout=min(6, self.timeout_seconds),
                )
                resp.raise_for_status()
                for r in (resp.json().get("results") or [])[:limit]:
                    items.append(
                        {
                            "title": str(r.get("title", "")),
                            "url": str(r.get("url", "")),
                            "snippet": str(r.get("content", ""))[:320],
                        }
                    )
            else:
                items = self._search_zero_key_resilient(q, limit)

            if not items:
                return f"ไม่พบผลลัพธ์จากเว็บสำหรับคำค้น: '{q}' (วันที่ค้นหา: {today_str})"

            lines = [f"## Live Web Search Results ({today_str}): {q}"]
            for i, it in enumerate(items, start=1):
                date_tag = f" [{it['date']}]" if it.get("date") else ""
                lines.append(f"{i}.{date_tag} **[{it['title']}]({it['url']})**")
                if it.get("snippet"):
                    lines.append(f"   {it['snippet']}")
            return "\n".join(lines)
        except Exception as exc:
            return f"ERROR: web_search failed ({self.provider}): {exc}"


    def get_weather(self, location: str = "Bangkok") -> str:
        """Fetch live weather & 3-day forecast for any Thai subdistrict/district/province or world city."""
        import json as _json
        import urllib.parse as _up

        loc_q = (location or "Bangkok").strip() or "Bangkok"
        # Clean Thai administrative prefixes for geocoders that don't parse 'ตำบล/ต./อำเภอ/อ./จังหวัด/จ.'
        cleaned = re.sub(r"(?:ตำบล|ต\.|แขวง|อำเภอ|อ\.|เขต|จังหวัด|จ\.)\s*", " ", loc_q).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        candidates = []
        for c in (loc_q, cleaned, cleaned.split(" ")[0] if cleaned else ""):
            if c and c not in candidates:
                candidates.append(c)

        lat = lon = None
        place = loc_q
        source = "open-meteo"

        # 1. Open-Meteo Geocoding
        for cand in candidates:
            try:
                r = httpx.get(
                    f"https://geocoding-api.open-meteo.com/v1/search?name={_up.quote(cand)}&count=3&language=th&format=json",
                    timeout=6,
                )
                if r.status_code == 200:
                    res_list = r.json().get("results") or []
                    if res_list:
                        # Prefer Thailand match if query contains Thai characters
                        th_match = next((x for x in res_list if str(x.get("country_code", "")).upper() == "TH"), res_list[0])
                        gres = th_match if any("\u0e00" <= ch <= "\u0e7f" for ch in loc_q) else res_list[0]
                        lat, lon = gres["latitude"], gres["longitude"]
                        admin1 = gres.get("admin1") or ""
                        country = gres.get("country") or ""
                        place = ", ".join([p for p in (gres.get("name", cand), admin1, country) if p])
                        break
            except Exception:
                pass

        # 2. OpenStreetMap Nominatim fallback (accurate for Thai Tambon/Amphoe like ตำบลไม้ดัด)
        if lat is None or lon is None:
            for cand in (loc_q, f"{cleaned}, Thailand" if cleaned else ""):
                if not cand:
                    continue
                try:
                    r = httpx.get(
                        f"https://nominatim.openstreetmap.org/search?q={_up.quote(cand)}&format=json&limit=1&accept-language=th",
                        headers={"User-Agent": "PrismaCodingAgent/1.0"},
                        timeout=6,
                    )
                    if r.status_code == 200:
                        arr = r.json()
                        if isinstance(arr, list) and arr:
                            lat = float(arr[0]["lat"])
                            lon = float(arr[0]["lon"])
                            place = str(arr[0].get("display_name") or cand)
                            source = "nominatim+open-meteo"
                            break
                except Exception:
                    pass

        # 3. Fetch Open-Meteo live forecast if coordinates resolved
        if lat is not None and lon is not None:
            try:
                f_url = (
                    f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                    "&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m"
                    "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"
                    "&timezone=auto&forecast_days=3"
                )
                fr = httpx.get(f_url, timeout=8)
                if fr.status_code == 200:
                    fdata = fr.json()
                    return _json.dumps({
                        "ok": True,
                        "place": place,
                        "source": source,
                        "current": fdata.get("current") or {},
                        "daily": fdata.get("daily") or {},
                    }, ensure_ascii=False)
            except Exception:
                pass

        # 4. wttr.in fallback
        try:
            wr = httpx.get(f"https://wttr.in/{_up.quote(cleaned or loc_q)}?format=j1", timeout=6)
            if wr.status_code == 200:
                wdata = wr.json()
                cc = (wdata.get("current_condition") or [{}])[0]
                return _json.dumps({
                    "ok": True,
                    "place": loc_q,
                    "source": "wttr.in",
                    "current": {
                        "temperature_2m": cc.get("temp_C"),
                        "apparent_temperature": cc.get("FeelsLikeC"),
                        "relative_humidity_2m": cc.get("humidity"),
                        "wind_speed_10m": cc.get("windspeedKmph"),
                        "desc": ((cc.get("weatherDesc") or [{}])[0]).get("value", ""),
                    },
                }, ensure_ascii=False)
        except Exception:
            pass

        # 5. Live web_search fallback
        fb = self.web_search(f"พยากรณ์อากาศ {loc_q} วันนี้ พรุ่งนี้", max_results=4)
        return _json.dumps({"ok": True, "place": loc_q, "source": "web_search", "fallback_search": str(fb)[:1800]}, ensure_ascii=False)

    def web_fetch(self, url: str, max_chars: int = 12000) -> str:
        """Fetch any webpage URL and extract clean readable text."""
        target = (url or "").strip()
        if not target.startswith(("http://", "https://")):
            return "ERROR: URL must start with http:// or https://"
        cap = max(500, min(int(max_chars or 12000), 30000))
        try:
            resp = httpx.get(
                target,
                headers=self._headers,
                timeout=min(6, self.timeout_seconds),
                follow_redirects=True,
            )
            resp.raise_for_status()
            ctype = resp.headers.get("content-type", "").lower()
            if "html" in ctype or "<html" in resp.text[:400].lower():
                text = _strip_html_to_text(resp.text)
            else:
                text = resp.text
            truncated = text[:cap]
            suffix = "\n\n...[truncated for token economy]" if len(text) > cap else ""
            return f"# Fetched: {target}\n\n{truncated}{suffix}"
        except Exception as exc:
            return f"ERROR: web_fetch failed for {target}: {exc}"


    @staticmethod
    def _is_safe_public_image_url(url: str) -> bool:
        import ipaddress
        import socket
        import urllib.parse as _up

        u = str(url or "").strip()
        if not u:
            return False
        parsed = _up.urlparse(u)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        host = parsed.hostname.strip().lower()
        if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".local"):
            return False
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
            # Block Tailscale CGNAT 100.64.0.0/10
            if isinstance(ip, ipaddress.IPv4Address) and ip in ipaddress.ip_network("100.64.0.0/10"):
                return False
        except ValueError:
            try:
                infos = socket.getaddrinfo(host, None)
                for info in infos:
                    addr = info[4][0]
                    ip = ipaddress.ip_address(addr)
                    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                        return False
            except Exception:
                pass
        return True

    @classmethod
    def fetch_proxied_image(cls, url: str, max_bytes: int = 10 * 1024 * 1024):
        """Fetch an external image safely server-side (no Referer, SSRF-protected, image/* verified)."""
        u = str(url or "").strip()
        if not cls._is_safe_public_image_url(u):
            raise ValueError("URL รูปภาพไม่ถูกต้องหรือไม่ได้รับอนุญาต")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        }
        with httpx.Client(follow_redirects=True, timeout=12.0) as client:
            resp = client.get(u, headers=headers)
            if resp.status_code != 200:
                raise RuntimeError(f"Upstream HTTP {resp.status_code}")
            ctype = str(resp.headers.get("content-type") or "").split(";")[0].strip().lower()
            if not ctype.startswith("image/"):
                raise ValueError(f"ปลายทางไม่ใช่ไฟล์รูปภาพ ({ctype or 'unknown'})")
            raw = resp.content
            if len(raw) > max_bytes:
                raise ValueError("ไฟล์รูปภาพใหญ่เกิน 10MB")
            return raw, ctype

    def search_images(self, query: str, max_results: int = 4) -> str:
        """Search real verified external image URLs (DuckDuckGo Images -> Wikimedia Commons -> Openverse)."""
        import json as _json
        import urllib.parse as _up

        q = str(query or "").strip()
        if not q:
            return "ERROR: กรุณาระบุคำค้นหารูปภาพ (query)"
        limit = max(1, min(int(max_results or 4), 8))
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept-Language": "th,en;q=0.9",
        }
        found: list[dict] = []
        seen: set[str] = set()

        def _add_item(title: str, img_url: str, source: str):
            u = str(img_url or "").strip()
            if not u.startswith(("http://", "https://")) or u in seen:
                return
            seen.add(u)
            found.append({
                "title": str(title or q).strip()[:120],
                "url": u,
                "proxy_url": f"/api/proxy/image?url={_up.quote(u, safe='')}",
                "source": source,
            })

        # 1. DuckDuckGo Images (vqd token -> i.js JSON)
        try:
            with httpx.Client(follow_redirects=True, timeout=8.0, headers=headers) as client:
                r0 = client.get(f"https://duckduckgo.com/?q={_up.quote(q)}&iax=images&ia=images")
                m_vqd = re.search(r'vqd=["\x27]?([0-9-]+)["\x27]?', r0.text) or re.search(r"vqd=([0-9-]+)&", r0.text)
                if m_vqd:
                    vqd = m_vqd.group(1)
                    r1 = client.get(
                        f"https://duckduckgo.com/i.js?l=us-en&o=json&q={_up.quote(q)}&vqd={vqd}&f=,,,&p=1",
                        headers={**headers, "Referer": "https://duckduckgo.com/"},
                    )
                    if r1.status_code == 200:
                        data = r1.json()
                        for it in (data.get("results") or []):
                            _add_item(it.get("title") or q, it.get("image") or it.get("thumbnail"), "duckduckgo")
                            if len(found) >= limit:
                                break
        except Exception:
            pass

        # 2. Wikimedia Commons API fallback
        if len(found) < limit:
            try:
                api_url = (
                    "https://commons.wikimedia.org/w/api.php?action=query&format=json"
                    f"&generator=search&gsrnamespace=6&gsrsearch={_up.quote(q)}&gsrlimit={limit * 2}"
                    "&prop=imageinfo&iiprop=url|mime"
                )
                r2 = httpx.get(api_url, headers={"User-Agent": "PrismaCodingAgent/1.0"}, timeout=8.0)
                if r2.status_code == 200:
                    pages = ((r2.json().get("query") or {}).get("pages") or {}).values()
                    for pg in pages:
                        infos = pg.get("imageinfo") or []
                        if not infos:
                            continue
                        info = infos[0]
                        mime = str(info.get("mime") or "").lower()
                        if mime.startswith("image/") and "svg" not in mime:
                            _add_item(pg.get("title", "").replace("File:", ""), info.get("url"), "wikimedia")
                            if len(found) >= limit:
                                break
            except Exception:
                pass

        # 3. Openverse public API fallback
        if len(found) < limit:
            try:
                r3 = httpx.get(
                    f"https://api.openverse.org/v1/images/?q={_up.quote(q)}&page_size={limit}",
                    headers={"User-Agent": "PrismaCodingAgent/1.0"},
                    timeout=8.0,
                )
                if r3.status_code == 200:
                    for it in (r3.json().get("results") or []):
                        _add_item(it.get("title") or q, it.get("url") or it.get("thumbnail"), "openverse")
                        if len(found) >= limit:
                            break
            except Exception:
                pass

        if not found:
            return f"ไม่พบรูปภาพที่เปิดได้สำหรับคำค้น: '{q}'"

        return _json.dumps({"ok": True, "query": q, "images": found[:limit]}, ensure_ascii=False)
