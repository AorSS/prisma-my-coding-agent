"""Prisma v305 — Named API Key Vault, Multi-Key Rotation, Per-Key Cooldown & Model Fallback Router.

Beginner-friendly by default (zero-config pass-through when unused), full power-user
key rotation (priority / round_robin / random), per-key cooldowns, separate Fallback
Model Chain per profile or Global Core, Voice Mode key routing, and live usage stats.
"""
from __future__ import annotations

import json
import logging
import os
import random
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from src.security.secret_vault import SecretVault

_logger = logging.getLogger("prisma.key_router")
VALID_ROTATION_MODES = ("priority", "round_robin", "random", "least_used")
VALID_CAPABILITIES = ("chat", "voice_live", "asr", "summary", "image", "video")


def _mask_key(secret: str) -> str:
    s = str(secret or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "****"
    return f"{s[:4]}...{s[-4:]}"


def _extract_retry_after_seconds(err_text: str) -> int | None:
    m = re.search(r"retry[-_\s]*after[:=\s]+(\d+(?:\.\d+)?)", err_text, re.I)
    if m:
        try:
            val = int(float(m.group(1)))
            if 1 <= val <= 3600:
                return val
        except ValueError:
            pass
    return None


class KeyRotationManager:
    """Thread-safe Named Key Vault + Rotation + Per-Key Cooldown + Fallback Router."""

    def __init__(self, store_path: str | Path | None = None) -> None:
        self._lock = threading.RLock()
        self._store_path = Path(store_path) if store_path else Path("workspace_memory") / "key_routing.json"
        self._vault = SecretVault(Path("workspace_memory") / ".vault_key")
        self._keys: dict[str, dict[str, Any]] = {}
        self._routing: dict[str, dict[str, Any]] = {}
        self._rr_cursors: dict[str, int] = {}
        self._key_stats: dict[str, dict[str, Any]] = {}
        self._model_stats: dict[str, dict[str, Any]] = {}
        self._daily_date: str = ""
        self._daily_counts: dict[str, int] = {}
        self._loaded = False

    def configure_workspace(self, workspace_root: str | Path) -> None:
        with self._lock:
            ws = Path(workspace_root)
            self._store_path = ws / "workspace_memory" / "key_routing.json"
            self._vault = SecretVault(ws / "workspace_memory" / ".vault_key")
            self._loaded = False
            self._ensure_loaded()

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        if not self._store_path.exists():
            return
        try:
            raw = json.loads(self._store_path.read_text(encoding="utf-8"))
        except Exception as exc:
            _logger.debug('key_router load skipped: %s', exc)
            return
        keys_raw = raw.get("keys") or {}
        if isinstance(keys_raw, dict):
            for kid, entry in keys_raw.items():
                if not isinstance(entry, dict):
                    continue
                item = dict(entry)
                item["id"] = str(item.get("id") or kid)
                enc = str(item.get("api_key", "") or "")
                if enc and self._vault.is_encrypted(enc):
                    try:
                        item["api_key"] = self._vault.decrypt_secret(enc)
                    except Exception as exc:
                        _logger.debug('key_router decrypt failed: %s', exc)
                        item["api_key"] = ""
                self._keys[item["id"]] = item
        routing_raw = raw.get("routing") or {}
        if isinstance(routing_raw, dict):
            for scope, rcfg in routing_raw.items():
                if isinstance(rcfg, dict):
                    self._routing[str(scope)] = self._normalize_routing(rcfg)
        from src.config_loader import get_tz_now
        today_s = get_tz_now().strftime("%Y-%m-%d")
        if str(raw.get("daily_date") or "") == today_s and isinstance(raw.get("daily_counts"), dict):
            self._daily_date = today_s
            self._daily_counts = {str(k): int(v or 0) for k, v in raw["daily_counts"].items()}
        else:
            self._daily_date = today_s
            self._daily_counts = {}

    def _persist(self) -> None:
        try:
            self._store_path.parent.mkdir(parents=True, exist_ok=True)
            serialized_keys: dict[str, dict[str, Any]] = {}
            for kid, entry in self._keys.items():
                out = dict(entry)
                plain = str(out.get("api_key", "") or "").strip()
                if plain and not self._vault.is_encrypted(plain):
                    try:
                        out["api_key"] = self._vault.encrypt_secret(plain)
                    except Exception as exc:
                        _logger.debug('key_router encrypt skipped: %s', exc)
                serialized_keys[kid] = out
            payload = {
                "version": 1,
                "keys": serialized_keys,
                "routing": self._routing,
                "daily_date": self._daily_date,
                "daily_counts": self._daily_counts,
            }
            tmp = self._store_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self._store_path)
        except Exception as exc:
            _logger.debug('key_router persist skipped: %s', exc)

    @staticmethod
    def _normalize_routing(data: dict[str, Any] | None) -> dict[str, Any]:
        d = data if isinstance(data, dict) else {}
        mode = str(d.get("rotation_mode") or "priority").strip().lower()
        if mode not in VALID_ROTATION_MODES:
            mode = "priority"
        def _clamp_int(val: Any, default: int, lo: int, hi: int) -> int:
            try:
                return max(lo, min(hi, int(val)))
            except Exception:
                return default
        fallbacks: list[dict[str, Any]] = []
        for fb in (d.get("fallbacks") or []):
            if not isinstance(fb, dict):
                continue
            model = str(fb.get("model") or "").strip()
            provider = str(fb.get("provider") or "gemini_native").strip()
            if not model:
                continue
            fallbacks.append({
                "provider": provider,
                "protocol_type": str(fb.get("protocol_type") or "").strip(),
                "model": model,
                "key_id": str(fb.get("key_id") or "").strip(),
                "base_url": str(fb.get("base_url") or "").strip(),
                "label": str(fb.get("label") or "").strip(),
            })
        voice_fallbacks: list[dict[str, Any]] = []
        for vfb in (d.get("voice_fallbacks") or []):
            if not isinstance(vfb, dict):
                continue
            vmod = str(vfb.get("model") or "").strip()
            if not vmod:
                continue
            voice_fallbacks.append({
                "provider": str(vfb.get("provider") or "gemini_live").strip(),
                "model": vmod,
                "key_id": str(vfb.get("key_id") or "").strip(),
            })
        base_429 = _clamp_int(d.get("cooldown_429_s"), 60, 0, 3600)
        base_5xx = _clamp_int(d.get("cooldown_5xx_s"), 20, 0, 600)
        base_auth = _clamp_int(d.get("cooldown_auth_s"), 900, 30, 86400)
        raw_loops = d.get("capability_loops") if isinstance(d.get("capability_loops"), dict) else {}
        cap_loops: dict[str, dict[str, Any]] = {}
        for cap in VALID_CAPABILITIES:
            cd = raw_loops.get(cap) if isinstance(raw_loops.get(cap), dict) else {}
            cmode = str(cd.get("rotation_mode") or mode).strip().lower()
            if cmode not in VALID_ROTATION_MODES:
                cmode = mode
            raw_ord = cd.get("model_order") if isinstance(cd.get("model_order"), list) else []
            m_order = list(dict.fromkeys(str(x).strip() for x in raw_ord if str(x).strip()))
            cap_loops[cap] = {
                "rotation_mode": cmode,
                "cooldown_429_s": _clamp_int(cd.get("cooldown_429_s"), base_429, 0, 3600),
                "cooldown_5xx_s": _clamp_int(cd.get("cooldown_5xx_s"), base_5xx, 0, 600),
                "success_cooldown_enabled": bool(cd.get("success_cooldown_enabled", False)),
                "success_cooldown_s": _clamp_int(cd.get("success_cooldown_s"), 61, 0, 3600),
                "model_order": m_order,
            }
        return {
            "rotation_mode": mode,
            "cooldown_429_s": base_429,
            "cooldown_5xx_s": base_5xx,
            "cooldown_auth_s": base_auth,
            "primary_key_ids": [str(x).strip() for x in (d.get("primary_key_ids") or []) if str(x).strip()],
            "fallbacks": fallbacks,
            "voice_key_ids": [str(x).strip() for x in (d.get("voice_key_ids") or []) if str(x).strip()],
            "voice_fallbacks": voice_fallbacks,
            "capability_loops": cap_loops,
        }

    # --- Named Key Vault CRUD ---
    def list_keys(self, masked: bool = True) -> list[dict[str, Any]]:
        with self._lock:
            self._ensure_loaded()
            now = time.time()
            out: list[dict[str, Any]] = []
            for kid, entry in self._keys.items():
                st = self._key_stats.get(kid) or {}
                cd_until = float(st.get("cooldown_until") or 0.0)
                rem = max(0, int(round(cd_until - now)))
                row = {
                    "id": kid,
                    "name": entry.get("name") or kid,
                    "provider": entry.get("provider") or "gemini_native",
                    "protocol_type": entry.get("protocol_type") or "",
                    "base_url": entry.get("base_url") or "",
                    "enabled": bool(entry.get("enabled", True)),
                    "key_preview": _mask_key(entry.get("api_key", "")),
                    "has_key": bool(str(entry.get("api_key", "")).strip()),
                    "cooldown_remaining_s": rem,
                    "status": "cooldown" if rem > 0 else ("ready" if entry.get("enabled", True) else "disabled"),
                    "ok_count": int(st.get("ok_count") or 0),
                    "daily_requests": int(self._daily_counts.get(kid, 0)),
                    "error_count": int(st.get("error_count") or 0),
                    "rate_limit_count": int(st.get("rate_limit_count") or 0),
                    "last_error": str(st.get("last_error") or ""),
                }
                if not masked:
                    row["api_key"] = entry.get("api_key", "")
                out.append(row)
            return out

    def upsert_key(self, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._ensure_loaded()
            kid = str(data.get("id") or "").strip() or f"key_{uuid.uuid4().hex[:8]}"
            existing = self._keys.get(kid) or {}
            name = str(data.get("name") or existing.get("name") or "").strip()
            if not name:
                raise ValueError("Please enter a key name before saving")
            api_key = str(data.get("api_key") or "").strip()
            if not api_key:
                api_key = str(existing.get("api_key") or "").strip()
            if not api_key:
                raise ValueError("Please enter an API Key")
            entry = {
                "id": kid,
                "name": name,
                "provider": str(data.get("provider") or existing.get("provider") or "gemini_native").strip(),
                "protocol_type": str(data.get("protocol_type") or existing.get("protocol_type") or "").strip(),
                "base_url": str(data.get("base_url") if data.get("base_url") is not None else existing.get("base_url", "")).strip(),
                "api_key": api_key,
                "enabled": bool(data.get("enabled", existing.get("enabled", True))),
                "created_at": existing.get("created_at") or time.time(),
            }
            self._keys[kid] = entry
            self._persist()
            return next(k for k in self.list_keys(masked=True) if k["id"] == kid)

    def delete_key(self, key_id: str) -> bool:
        with self._lock:
            self._ensure_loaded()
            kid = str(key_id or "").strip()
            if kid not in self._keys:
                return False
            del self._keys[kid]
            self._key_stats.pop(kid, None)
            # Clean references in routing
            for rcfg in self._routing.values():
                rcfg["primary_key_ids"] = [k for k in rcfg.get("primary_key_ids", []) if k != kid]
                rcfg["voice_key_ids"] = [k for k in rcfg.get("voice_key_ids", []) if k != kid]
                for fb in rcfg.get("fallbacks", []):
                    if fb.get("key_id") == kid:
                        fb["key_id"] = ""
                for vfb in rcfg.get("voice_fallbacks", []):
                    if vfb.get("key_id") == kid:
                        vfb["key_id"] = ""
            self._persist()
            return True

    def get_key_entry(self, key_id: str) -> dict[str, Any] | None:
        with self._lock:
            self._ensure_loaded()
            entry = self._keys.get(str(key_id or "").strip())
            return dict(entry) if entry else None

    # --- Routing Config (Global __core__ or Per-Profile) ---
    def get_routing(self, profile_id: str | None = None) -> dict[str, Any]:
        with self._lock:
            self._ensure_loaded()
            scope = str(profile_id or "__core__").strip() or "__core__"
            if scope in self._routing:
                return dict(self._routing[scope])
            if scope != "__core__" and "__core__" in self._routing:
                inherited = dict(self._routing["__core__"])
                inherited["inherited_from_core"] = True
                return inherited
            return self._normalize_routing({})

    def save_routing(self, profile_id: str | None, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._ensure_loaded()
            scope = str(profile_id or "__core__").strip() or "__core__"
            norm = self._normalize_routing(data)
            self._routing[scope] = norm
            self._persist()
            return dict(norm)

    def get_capability_routing(self, profile_id: str | None, capability: str = "chat") -> dict[str, Any]:
        """Return effective rotation_mode, cooldown_429_s, cooldown_5xx_s, cooldown_auth_s, and model_order for a capability."""
        cap = str(capability or "chat").strip().lower() or "chat"
        rt = self.get_routing(profile_id)
        loops = rt.get("capability_loops") if isinstance(rt.get("capability_loops"), dict) else {}
        cd = loops.get(cap) if isinstance(loops.get(cap), dict) else {}
        return {
            "rotation_mode": str(cd.get("rotation_mode") or rt.get("rotation_mode") or "priority"),
            "cooldown_429_s": int(cd["cooldown_429_s"]) if cd.get("cooldown_429_s") is not None else (int(rt["cooldown_429_s"]) if rt.get("cooldown_429_s") is not None else 60),
            "cooldown_5xx_s": int(cd["cooldown_5xx_s"]) if cd.get("cooldown_5xx_s") is not None else (int(rt["cooldown_5xx_s"]) if rt.get("cooldown_5xx_s") is not None else 20),
            "cooldown_auth_s": int(rt.get("cooldown_auth_s") or 900),
            "success_cooldown_enabled": bool(cd.get("success_cooldown_enabled", False)),
            "success_cooldown_s": int(cd["success_cooldown_s"]) if cd.get("success_cooldown_s") is not None else 61,
            "model_order": list(cd.get("model_order") or []),
        }

    # --- Rotation & Cooldown Selection ---
    @staticmethod
    def _stat_bucket_id(key_id: str, capability: str = "chat") -> str:
        cap = str(capability or "chat").strip().lower() or "chat"
        return key_id if cap == "chat" else f"{cap}:{key_id}"

    def _ensure_today_locked(self) -> None:
        from src.config_loader import get_tz_now
        today_s = get_tz_now().strftime("%Y-%m-%d")
        if self._daily_date != today_s:
            self._daily_date = today_s
            self._daily_counts = {}

    def get_daily_requests(self, key_id: str, capability: str = "chat") -> int:
        with self._lock:
            self._ensure_loaded()
            self._ensure_today_locked()
            return int(self._daily_counts.get(self._stat_bucket_id(key_id, capability), 0))

    def is_on_cooldown(self, key_id: str, capability: str = "chat") -> bool:
        with self._lock:
            st = self._key_stats.get(self._stat_bucket_id(key_id, capability))
            if not st:
                return False
            return float(st.get("cooldown_until") or 0.0) > time.time()

    def select_ordered_keys(self, key_ids: list[str], mode: str = "priority", cursor_scope: str = "default", capability: str = "chat") -> list[dict[str, Any]]:
        """Return enabled vault key entries ordered by rotation mode, skipping active cooldown keys first (isolated per capability)."""
        with self._lock:
            self._ensure_loaded()
            now = time.time()
            valid: list[dict[str, Any]] = []
            for kid in key_ids:
                entry = self._keys.get(kid)
                if entry and entry.get("enabled", True) and str(entry.get("api_key", "")).strip():
                    valid.append(dict(entry))
            if not valid:
                return []

            self._ensure_today_locked()
            ready = [e for e in valid if float((self._key_stats.get(self._stat_bucket_id(e["id"], capability)) or {}).get("cooldown_until") or 0.0) <= now]
            cooling = [e for e in valid if e not in ready]
            cooling.sort(key=lambda e: (
                float((self._key_stats.get(self._stat_bucket_id(e["id"], capability)) or {}).get("cooldown_until") or 0.0),
                int(self._daily_counts.get(self._stat_bucket_id(e["id"], capability), 0)),
            ))

            m = mode if mode in VALID_ROTATION_MODES else "priority"
            if m == "round_robin" and ready:
                idx = self._rr_cursors.get(cursor_scope, 0) % len(ready)
                self._rr_cursors[cursor_scope] = (idx + 1) % max(1, len(ready))
                ready = ready[idx:] + ready[:idx]
            elif m == "random" and len(ready) > 1:
                random.shuffle(ready)
            elif m == "least_used" and len(ready) > 1:
                ready.sort(key=lambda e: int(self._daily_counts.get(self._stat_bucket_id(e["id"], capability), 0)))
            # priority keeps exact order [0, 1, 2, ...]

            # Try ready keys first; if ALL are cooling, allow soonest-expiring key as last resort
            return ready if ready else cooling

    def select_capability_candidates(
        self,
        profile_id: str | None,
        capability: str,
        saved_models: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Expand saved_models for `capability` into ordered (model, key_entry, tracker_id) candidates.

        Applies per-capability rotation_mode (priority, round_robin, random, least_used),
        per-capability cooldowns (429/5xx/success_cooldown), and daily request counts across
        BOTH models and vault keys.
        """
        cap = str(capability or "chat").strip().lower() or "chat"
        rt = self.get_capability_routing(profile_id, cap)
        mode = rt.get("rotation_mode") or "priority"
        cursor_scope = f"{cap}:{profile_id or '__core__'}"
        with self._lock:
            self._ensure_loaded()
            self._ensure_today_locked()
            now = time.time()
            candidates: list[dict[str, Any]] = []
            for sm in (saved_models or []):
                if not isinstance(sm, dict):
                    continue
                m_name = str(sm.get("model") or "").strip()
                m_prov = str(sm.get("provider") or "").strip()
                if not m_name or not m_prov:
                    continue
                kids = [str(k).strip() for k in (sm.get("key_ids") or []) if str(k).strip()]
                if not kids and sm.get("key_id"):
                    kids = [str(sm.get("key_id")).strip()]
                added_for_model = False
                for kid in kids:
                    ke = self._keys.get(kid)
                    if ke and ke.get("enabled", True) and str(ke.get("api_key", "")).strip():
                        candidates.append({
                            "model_entry": sm,
                            "key_entry": dict(ke),
                            "tracker_id": kid,
                            "api_key": str(ke["api_key"]).strip(),
                            "key_name": str(ke.get("name") or kid),
                        })
                        added_for_model = True
                if not added_for_model:
                    mid = str(sm.get("id") or f"{m_prov}:{m_name}")
                    candidates.append({
                        "model_entry": sm,
                        "key_entry": None,
                        "tracker_id": f"model:{mid}",
                        "api_key": str(sm.get("api_key") or "").strip(),
                        "key_name": str(sm.get("label") or m_name),
                    })
            if not candidates:
                return []

            ready: list[dict[str, Any]] = []
            cooling: list[dict[str, Any]] = []
            for c in candidates:
                bid = self._stat_bucket_id(c["tracker_id"], cap)
                cd_until = float((self._key_stats.get(bid) or {}).get("cooldown_until") or 0.0)
                if cd_until <= now:
                    ready.append(c)
                else:
                    cooling.append(c)

            cooling.sort(key=lambda c: (
                float((self._key_stats.get(self._stat_bucket_id(c["tracker_id"], cap)) or {}).get("cooldown_until") or 0.0),
                int(self._daily_counts.get(self._stat_bucket_id(c["tracker_id"], cap), 0)),
            ))

            m = mode if mode in VALID_ROTATION_MODES else "priority"
            if m == "round_robin" and ready:
                idx = self._rr_cursors.get(cursor_scope, 0) % len(ready)
                self._rr_cursors[cursor_scope] = (idx + 1) % max(1, len(ready))
                ready = ready[idx:] + ready[:idx]
            elif m == "random" and len(ready) > 1:
                random.shuffle(ready)
            elif m == "least_used" and len(ready) > 1:
                ready.sort(key=lambda c: int(self._daily_counts.get(self._stat_bucket_id(c["tracker_id"], cap), 0)))

            return ready if ready else cooling[:1]

    def classify_error_cooldown(self, exc: Exception, routing: dict[str, Any]) -> tuple[int, bool]:
        """Return (cooldown_seconds, is_rate_limit) for an exception."""
        txt = str(exc or "").lower()
        retry_after = _extract_retry_after_seconds(txt)
        is_429 = any(tok in txt for tok in ("429", "rate limit", "rate_limit", "quota", "resource_exhausted", "too many requests"))
        if is_429:
            return (retry_after if retry_after is not None else int(routing["cooldown_429_s"] if routing.get("cooldown_429_s") is not None else 60), True)
        is_auth = any(tok in txt for tok in ("401", "403", "invalid api key", "api_key_invalid", "unauthorized", "permission_denied"))
        if is_auth:
            return (int(routing.get("cooldown_auth_s") or 900), False)
        return (int(routing["cooldown_5xx_s"] if routing.get("cooldown_5xx_s") is not None else 20), False)

    def record_success(self, key_id: str | None, model_label: str, is_fallback: bool = False, capability: str = "chat", routing: dict[str, Any] | None = None) -> None:
        with self._lock:
            self._ensure_loaded()
            self._ensure_today_locked()
            now = time.time()
            if key_id:
                bid = self._stat_bucket_id(key_id, capability)
                st = self._key_stats.setdefault(bid, {})
                st["ok_count"] = int(st.get("ok_count") or 0) + 1
                st["last_used_at"] = now
                if routing and bool(routing.get("success_cooldown_enabled", False)):
                    cd_s = max(0, int(routing["success_cooldown_s"] if routing.get("success_cooldown_s") is not None else 61))
                    st["cooldown_until"] = (now + cd_s) if cd_s > 0 else 0.0
                else:
                    st["cooldown_until"] = 0.0
                self._daily_counts[bid] = int(self._daily_counts.get(bid, 0)) + 1
            ml = str(model_label or "unknown")
            mst = self._model_stats.setdefault(ml, {"ok_count": 0, "error_count": 0, "fallback_count": 0})
            mst["ok_count"] = int(mst.get("ok_count") or 0) + 1
            if is_fallback:
                mst["fallback_count"] = int(mst.get("fallback_count") or 0) + 1
            mst["last_used_at"] = now
            self._persist()

    def record_error(self, key_id: str | None, model_label: str, exc: Exception, routing: dict[str, Any], capability: str = "chat") -> int:
        cd_s, is_429 = self.classify_error_cooldown(exc, routing)
        with self._lock:
            now = time.time()
            self._ensure_today_locked()
            if key_id:
                bid = self._stat_bucket_id(key_id, capability)
                st = self._key_stats.setdefault(bid, {})
                self._daily_counts[bid] = int(self._daily_counts.get(bid, 0)) + 1
                st["error_count"] = int(st.get("error_count") or 0) + 1
                if is_429:
                    st["rate_limit_count"] = int(st.get("rate_limit_count") or 0) + 1
                st["cooldown_until"] = now + cd_s
                st["last_error"] = str(exc or "")[:180]
                st["last_error_at"] = now
            ml = str(model_label or "unknown")
            mst = self._model_stats.setdefault(ml, {"ok_count": 0, "error_count": 0, "fallback_count": 0})
            mst["error_count"] = int(mst.get("error_count") or 0) + 1
            mst["last_error"] = str(exc or "")[:180]
        return cd_s

    def reset_cooldown(self, key_id: str | None = None) -> int:
        with self._lock:
            count = 0
            if key_id:
                st = self._key_stats.get(key_id)
                if st and float(st.get("cooldown_until") or 0.0) > 0:
                    st["cooldown_until"] = 0.0
                    count = 1
            else:
                for st in self._key_stats.values():
                    if float(st.get("cooldown_until") or 0.0) > 0:
                        st["cooldown_until"] = 0.0
                        count += 1
            return count

    def reset_stats(self) -> None:
        with self._lock:
            self._key_stats.clear()
            self._model_stats.clear()

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            self._ensure_loaded()
            keys = self.list_keys(masked=True)
            models = [
                {
                    "model": m,
                    "ok_count": int(v.get("ok_count") or 0),
                    "error_count": int(v.get("error_count") or 0),
                    "fallback_count": int(v.get("fallback_count") or 0),
                    "last_error": str(v.get("last_error") or ""),
                }
                for m, v in sorted(self._model_stats.items())
            ]
            total_fallbacks = sum(m["fallback_count"] for m in models)
            total_ok = sum(m["ok_count"] for m in models)
            total_err = sum(m["error_count"] for m in models)
            cooling_keys = sum(1 for k in keys if k["cooldown_remaining_s"] > 0)
            return {
                "summary": {
                    "total_keys": len(keys),
                    "cooling_keys": cooling_keys,
                    "total_ok": total_ok,
                    "total_errors": total_err,
                    "total_fallbacks": total_fallbacks,
                },
                "keys": keys,
                "models": models,
            }

    def resolve_voice_credentials(
        self,
        profile_id: str | None,
        default_provider: str,
        default_model: str,
        default_api_key: str,
    ) -> dict[str, Any]:
        """Resolve active voice key & model using voice_key_ids rotation + voice_fallbacks."""
        routing = self.get_routing(profile_id)
        v_keys = routing.get("voice_key_ids") or []
        mode = routing.get("rotation_mode") or "priority"
        if v_keys:
            ordered = self.select_ordered_keys(v_keys, mode=mode, cursor_scope=f"voice:{profile_id or '__core__'}")
            if ordered:
                top = ordered[0]
                if not self.is_on_cooldown(top["id"]):
                    return {
                        "provider": default_provider,
                        "model": default_model,
                        "api_key": top["api_key"],
                        "key_id": top["id"],
                        "key_name": top["name"],
                        "is_fallback": False,
                    }
        # If all primary voice keys are cooling, check voice_fallbacks
        for vfb in (routing.get("voice_fallbacks") or []):
            kid = vfb.get("key_id") or ""
            kentry = self.get_key_entry(kid) if kid else None
            if kentry and not self.is_on_cooldown(kentry["id"]):
                return {
                    "provider": vfb.get("provider") or default_provider,
                    "model": vfb.get("model") or default_model,
                    "api_key": kentry["api_key"],
                    "key_id": kentry["id"],
                    "key_name": kentry["name"],
                    "is_fallback": True,
                }
        return {
            "provider": default_provider,
            "model": default_model,
            "api_key": default_api_key,
            "key_id": "",
            "key_name": "",
            "is_fallback": False,
        }


GLOBAL_KEY_ROUTER = KeyRotationManager()
