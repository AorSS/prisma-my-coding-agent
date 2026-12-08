"""Security primitives: authenticated at-rest secret encryption."""

from src.security.secret_vault import SecretVault, mask_secret

__all__ = ["SecretVault", "mask_secret"]
