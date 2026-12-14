"""
中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2) — Security & Licensing Package
"""
from . import build_config
from .asset_vault import VAULT_FILENAME, AssetVault, pack_assets_to_vault
from .crypto_box import (
    MAGIC,
    get_machine_fingerprint,
    open_bytes,
    open_json,
    seal_bytes,
    seal_json,
)
from .license_guard import (
    KEY_PREFIX,
    VALID_MODULES,
    LicenseGuard,
    create_license_key,
    sign_license_payload,
    verify_license_key_signature,
)

__all__ = [
    'build_config',
    'MAGIC',
    'seal_bytes',
    'open_bytes',
    'seal_json',
    'open_json',
    'get_machine_fingerprint',
    'VAULT_FILENAME',
    'AssetVault',
    'pack_assets_to_vault',
    'KEY_PREFIX',
    'VALID_MODULES',
    'sign_license_payload',
    'verify_license_key_signature',
    'create_license_key',
    'LicenseGuard',
]
