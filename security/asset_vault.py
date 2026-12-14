"""
中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2) — 暗号化アセット保管庫 (assets.jma2)
====================================================================================================
配布用 .exe ビルド時に以下を 1 つの暗号化バイナリ (assets.jma2) に封入し、
実行時はディスクへ一切展開せずメモリ (RAM) 上だけで復号・配信します。
  - web/ (HTML / CSS / JS 等すべてのフロントエンド資産)

※ user_data/（セーブデータ progress.json・ライセンスファイル .jma2_license.dat 等）や
  admin_tools/（ライセンス発行ツール・発行台帳）は絶対に封入しません！
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from . import build_config
from .crypto_box import open_bytes, seal_bytes

VAULT_FILENAME = 'assets.jma2'
VAULT_CONTEXT = b'jma2-protected-asset-vault-v1'
ALLOWED_ROOTS = ('web',)
FORBIDDEN_PARTS = frozenset({'user_data', 'admin_tools', '__pycache__', '.git', 'dist_release', 'tests'})


def pack_assets_to_vault(
    app_dir: Path,
    output_path: Path,
    secret: str | None = None,
) -> tuple[int, int, list[str]]:
    """
    web/ 配下の全ファイルを暗号化バイナリ assets.jma2 に変換する。
    戻り値: (封入ファイル数, 暗号化後バイト数, 封入ファイル相対パス一覧)
    """
    app_dir = Path(app_dir).resolve()
    output_path = Path(output_path)
    sec = secret or build_config.MASTER_SECRET

    buf = io.BytesIO()
    packed_files: list[str] = []

    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel_root in ALLOWED_ROOTS:
            base = app_dir / rel_root
            if not base.exists() or not base.is_dir():
                continue
            for p in sorted(base.rglob('*')):
                if not p.is_file():
                    continue
                rel = p.relative_to(app_dir)
                if any(part in FORBIDDEN_PARTS for part in rel.parts):
                    continue
                if p.name.startswith('.') or p.suffix in ('.pyc', '.pyo', '.tmp'):
                    continue
                arc = rel.as_posix()
                zf.writestr(arc, p.read_bytes())
                packed_files.append(arc)

    encrypted = seal_bytes(
        buf.getvalue(),
        sec + '|' + build_config.APP_BUILD_ID,
        context=VAULT_CONTEXT,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(encrypted)
    return len(packed_files), len(encrypted), packed_files


class AssetVault:
    """暗号化 assets.jma2 をオンメモリ復号して提供する読み取り専用ストア"""

    def __init__(self, vault_path: Path, secret: str | None = None):
        self.vault_path = Path(vault_path)
        self._files: dict[str, bytes] = {}
        self.loaded = False
        if self.vault_path.exists():
            sec = secret or build_config.MASTER_SECRET
            raw_zip = open_bytes(
                self.vault_path.read_bytes(),
                sec + '|' + build_config.APP_BUILD_ID,
                context=VAULT_CONTEXT,
            )
            with zipfile.ZipFile(io.BytesIO(raw_zip), 'r') as zf:
                for name in zf.namelist():
                    if not name.endswith('/'):
                        self._files[name] = zf.read(name)
            self.loaded = True

    def get(self, rel_path: str) -> bytes | None:
        key = rel_path.lstrip('/').replace('\\', '/')
        return self._files.get(key)

    def get_text(self, rel_path: str, encoding: str = 'utf-8') -> str | None:
        raw = self.get(rel_path)
        if raw is None:
            return None
        return raw.decode(encoding)

    def get_json(self, rel_path: str):
        txt = self.get_text(rel_path)
        if txt is None:
            return None
        return json.loads(txt)

    def has(self, rel_path: str) -> bool:
        return self.get(rel_path) is not None

    def list_prefix(self, prefix: str) -> list[str]:
        p = prefix.lstrip('/').replace('\\', '/')
        return sorted(k for k in self._files.keys() if k.startswith(p))

    def list_files(self) -> list[str]:
        return sorted(self._files.keys())
