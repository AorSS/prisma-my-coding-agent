"""Multi-Device JWT (HS256) Authentication, Refresh Token Rotation & Device Registry."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Any


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    pad = "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode((segment + pad).encode("ascii"))


@dataclass
class DeviceRecord:
    device_id: str
    device_name: str
    platform: str  # web | ios | android | desktop | cli
    user: str = "admin"
    push_token: str = ""
    client_version: str = ""
    created_at: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    revoked: bool = False


class DeviceAuthManager:
    """Issues short-lived HS256 JWT access tokens with rotating refresh tokens per device."""

    def __init__(
        self,
        secret_key: str | None = None,
        access_ttl_seconds: int = 900,
        refresh_ttl_seconds: int = 86400 * 30,
    ) -> None:
        self._secret = (secret_key or os.environ.get("PRISMA_JWT_SECRET") or secrets.token_hex(32)).encode("utf-8")
        self.access_ttl_seconds = max(60, int(access_ttl_seconds))
        self.refresh_ttl_seconds = max(300, int(refresh_ttl_seconds))
        self._lock = threading.RLock()
        self._devices: dict[str, DeviceRecord] = {}
        self._refresh_hashes: dict[str, tuple[str, float]] = {}  # sha256(refresh) -> (device_id, exp)

    def encode_jwt(self, payload: dict[str, Any]) -> str:
        header = {"alg": "HS256", "typ": "JWT"}
        h_seg = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
        p_seg = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        signing_input = f"{h_seg}.{p_seg}".encode("ascii")
        sig = hmac.new(self._secret, signing_input, hashlib.sha256).digest()
        return f"{h_seg}.{p_seg}.{_b64url_encode(sig)}"

    def decode_jwt(self, token: str) -> dict[str, Any] | None:
        parts = (token or "").split(".")
        if len(parts) != 3:
            return None
        h_seg, p_seg, s_seg = parts
        signing_input = f"{h_seg}.{p_seg}".encode("ascii")
        expected_sig = _b64url_encode(hmac.new(self._secret, signing_input, hashlib.sha256).digest())
        if not hmac.compare_digest(s_seg, expected_sig):
            return None
        try:
            payload = json.loads(_b64url_decode(p_seg).decode("utf-8"))
        except Exception:
            return None
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        dev_id = str(payload.get("dev", ""))
        with self._lock:
            dev = self._devices.get(dev_id)
            if dev is not None and dev.revoked:
                return None
            if dev is not None:
                dev.last_seen = time.time()
        return payload

    def issue_device_tokens(
        self,
        *,
        device_name: str = "Unknown Device",
        platform: str = "web",
        user: str = "admin",
        push_token: str = "",
        client_version: str = "",
        device_id: str | None = None,
    ) -> dict[str, Any]:
        now = time.time()
        dev_id = device_id or f"dev_{secrets.token_hex(8)}"
        with self._lock:
            rec = self._devices.get(dev_id)
            if rec is None:
                rec = DeviceRecord(
                    device_id=dev_id,
                    device_name=device_name,
                    platform=platform,
                    user=user,
                    push_token=push_token,
                    client_version=client_version,
                )
                self._devices[dev_id] = rec
            else:
                rec.revoked = False
                rec.last_seen = now
                if push_token:
                    rec.push_token = push_token
                if client_version:
                    rec.client_version = client_version

            access_token = self.encode_jwt({
                "sub": user,
                "dev": dev_id,
                "plat": rec.platform,
                "iat": int(now),
                "exp": int(now) + self.access_ttl_seconds,
            })
            refresh_token = f"rt_{secrets.token_urlsafe(32)}"
            r_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
            self._refresh_hashes[r_hash] = (dev_id, now + self.refresh_ttl_seconds)

        return {
            "ok": True,
            "device_id": dev_id,
            "token_type": "Bearer",
            "access_token": access_token,
            "expires_in": self.access_ttl_seconds,
            "refresh_token": refresh_token,
        }

    def rotate_refresh_token(self, refresh_token: str) -> dict[str, Any] | None:
        """Consume old refresh token and issue a fresh JWT + new refresh token."""
        r_hash = hashlib.sha256((refresh_token or "").encode("utf-8")).hexdigest()
        with self._lock:
            entry = self._refresh_hashes.pop(r_hash, None)
            if entry is None:
                return None
            dev_id, exp = entry
            if exp < time.time():
                return None
            rec = self._devices.get(dev_id)
            if rec is None or rec.revoked:
                return None
        return self.issue_device_tokens(
            device_id=rec.device_id,
            device_name=rec.device_name,
            platform=rec.platform,
            user=rec.user,
            push_token=rec.push_token,
            client_version=rec.client_version,
        )

    def list_devices(self) -> list[dict[str, Any]]:
        with self._lock:
            return [asdict(d) for d in self._devices.values()]

    def revoke_device(self, device_id: str) -> bool:
        with self._lock:
            rec = self._devices.get(device_id)
            if rec is None:
                return False
            rec.revoked = True
            self._refresh_hashes = {
                h: v for h, v in self._refresh_hashes.items() if v[0] != device_id
            }
            return True
