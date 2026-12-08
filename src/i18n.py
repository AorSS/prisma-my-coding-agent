"""Internationalization (i18n) Manager for Prisma — supports any locale via drop-in JSON files."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DEFAULT_LOCALE = "th"
FALLBACK_LOCALE = "en"
RTL_LOCALES = {"ar", "he", "fa", "ur"}
_LOCALE_CODE_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,4})?$")


class I18nManager:
    """Loads JSON translation bundles from `i18n_dir` with Accept-Language negotiation and fallback."""

    def __init__(self, i18n_dir: Path | None = None) -> None:
        self.i18n_dir = i18n_dir or (Path(__file__).resolve().parent / "web" / "static" / "i18n")
        self._bundles: dict[str, dict[str, str]] = {}
        self.reload()

    def reload(self) -> None:
        self._bundles.clear()
        if not self.i18n_dir.exists():
            return
        for fp in sorted(self.i18n_dir.glob("*.json")):
            if fp.stem.startswith("phrases-"):
                continue
            code = fp.stem.lower()
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._bundles[code] = {str(k): str(v) for k, v in data.items()}
            except Exception:
                continue

    def list_locales(self) -> list[dict[str, str]]:
        out: list[dict[str, str]] = []
        for code, bundle in sorted(self._bundles.items()):
            out.append({
                "code": code,
                "name": bundle.get("meta.name", code.upper()),
                "dir": bundle.get("meta.dir", "rtl" if code.split("-")[0] in RTL_LOCALES else "ltr"),
            })
        return out

    def normalize_locale(self, raw: str | None) -> str:
        if not raw:
            return DEFAULT_LOCALE
        cleaned = raw.strip().replace("_", "-").lower()
        if cleaned in self._bundles:
            return cleaned
        base = cleaned.split("-")[0]
        if base in self._bundles:
            return base
        return FALLBACK_LOCALE if FALLBACK_LOCALE in self._bundles else DEFAULT_LOCALE

    def negotiate_accept_language(self, header_value: str | None) -> str:
        """Pick the best matching locale from an HTTP `Accept-Language` header."""
        if not header_value:
            return DEFAULT_LOCALE
        candidates: list[tuple[float, str]] = []
        for part in header_value.split(","):
            seg = part.strip()
            if not seg:
                continue
            pieces = seg.split(";")
            lang = pieces[0].strip().lower()
            q = 1.0
            for p in pieces[1:]:
                p = p.strip()
                if p.startswith("q="):
                    try:
                        q = float(p[2:])
                    except ValueError:
                        q = 0.0
            candidates.append((q, lang))
        candidates.sort(key=lambda x: x[0], reverse=True)
        for _, lang in candidates:
            if lang in self._bundles:
                return lang
            base = lang.split("-")[0]
            if base in self._bundles:
                return base
        return FALLBACK_LOCALE if FALLBACK_LOCALE in self._bundles else DEFAULT_LOCALE

    def get_bundle(self, locale: str | None) -> dict[str, str]:
        code = self.normalize_locale(locale)
        merged = dict(self._bundles.get(FALLBACK_LOCALE, {}))
        merged.update(self._bundles.get(code, {}))
        return merged

    def translate(self, key: str, locale: str | None = None, **params: Any) -> str:
        bundle = self.get_bundle(locale)
        text = bundle.get(key, key)
        if params:
            try:
                text = text.format(**params)
            except Exception:
                pass
        return text

    @staticmethod
    def is_valid_locale_code(code: str) -> bool:
        return bool(_LOCALE_CODE_RE.match((code or "").strip()))


_GLOBAL_I18N: I18nManager | None = None


def get_i18n() -> I18nManager:
    global _GLOBAL_I18N
    if _GLOBAL_I18N is None:
        _GLOBAL_I18N = I18nManager()
    return _GLOBAL_I18N
