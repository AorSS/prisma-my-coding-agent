"""Authenticated at-rest secret encryption (PBKDF2-HMAC-SHA256 + SHA256-CTR + HMAC-SHA256).

Zero external dependencies; stores secrets in `enc:v1:<base64(nonce|ciphertext|tag)>` format.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from pathlib import Path

ENC_PREFIX = "enc:v1:"


def mask_secret(value: str, visible: int = 4) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    if raw.startswith(ENC_PREFIX):
        return "enc:v1:••••••••"
    if len(raw) <= visible * 2:
        return "••••"
    return f"{raw[:visible]}••••{raw[-visible:]}"


class SecretVault:
    """Encrypts and decrypts API keys and bot tokens at rest with integrity verification."""

    def __init__(self, key_file: Path | str | None = None, master_secret: str | None = None) -> None:
        self.key_file = Path(key_file) if key_file else None
        self._master = self._load_or_create_master(master_secret)

    def _load_or_create_master(self, explicit: str | None) -> bytes:
        if explicit:
            return explicit.encode("utf-8")
        env_key = os.environ.get("PRISMA_VAULT_KEY", "").strip()
        if env_key:
            return env_key.encode("utf-8")
        if self.key_file is not None:
            self.key_file.parent.mkdir(parents=True, exist_ok=True)
            if self.key_file.exists():
                return self.key_file.read_bytes().strip()
            raw = secrets.token_hex(32).encode("ascii")
            self.key_file.write_bytes(raw)
            try:
                os.chmod(self.key_file, 0o600)
            except OSError:
                pass
            return raw
        return b"prisma-ephemeral-local-vault-key"

    def _derive_keys(self, salt: bytes) -> tuple[bytes, bytes]:
        dk = hashlib.pbkdf2_hmac("sha256", self._master, salt, 60_000, dklen=64)
        return dk[:32], dk[32:]

    @staticmethod
    def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
        out = bytearray()
        counter = 0
        while len(out) < length:
            blk = hashlib.sha256(enc_key + nonce + counter.to_bytes(4, "big")).digest()
            out.extend(blk)
            counter += 1
        return bytes(out[:length])

    @staticmethod
    def is_encrypted(value: str) -> bool:
        return str(value or "").startswith(ENC_PREFIX)

    def encrypt_secret(self, plaintext: str) -> str:
        raw = str(plaintext or "")
        if not raw or self.is_encrypted(raw):
            return raw
        nonce = secrets.token_bytes(16)
        enc_key, mac_key = self._derive_keys(nonce)
        pt = raw.encode("utf-8")
        ks = self._keystream(enc_key, nonce, len(pt))
        ct = bytes(a ^ b for a, b in zip(pt, ks))
        tag = hmac.new(mac_key, nonce + ct, hashlib.sha256).digest()
        token = base64.urlsafe_b64encode(nonce + ct + tag).decode("ascii")
        return ENC_PREFIX + token

    def decrypt_secret(self, value: str) -> str:
        raw = str(value or "")
        if not self.is_encrypted(raw):
            return raw
        blob = base64.urlsafe_b64decode(raw[len(ENC_PREFIX) :].encode("ascii"))
        if len(blob) < 48:
            raise ValueError("Corrupted encrypted secret payload.")
        nonce, ct, tag = blob[:16], blob[16:-32], blob[-32:]
        enc_key, mac_key = self._derive_keys(nonce)
        expected = hmac.new(mac_key, nonce + ct, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            raise ValueError("Secret integrity verification failed (invalid vault key or tampered ciphertext).")
        ks = self._keystream(enc_key, nonce, len(ct))
        return bytes(a ^ b for a, b in zip(ct, ks)).decode("utf-8")
