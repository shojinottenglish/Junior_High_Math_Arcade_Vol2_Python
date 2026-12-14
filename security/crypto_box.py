"""
中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2)
標準ライブラリのみで動作する認証付き暗号ボックス (Encrypt-then-MAC) ＆
クロスプラットフォーム端末フィンガープリント生成モジュール。
- 暗号化: SHA-256 CTR ストリーム暗号 (ランダム 16-byte nonce)
- 改ざん検知: HMAC-SHA256 (定数時間比較)
- 外部 pip パッケージ不要（Windows / Mac / Linux 標準 Python 3 で動作）
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import platform
import secrets
import struct
import subprocess
import uuid
import zlib
from pathlib import Path

MAGIC = b'JMA201'  # 6 bytes magic header


def _derive_keys(secret_bytes: bytes, salt: bytes) -> tuple[bytes, bytes]:
    """PBKDF2-HMAC-SHA256 で暗号化鍵(32B)とMAC鍵(32B)を分離導出"""
    dk = hashlib.pbkdf2_hmac('sha256', secret_bytes, salt, 12000, dklen=64)
    return dk[:32], dk[32:]


def _keystream_xor(data: bytes, enc_key: bytes, nonce: bytes) -> bytes:
    """SHA-256 CTR モードで高速 XOR 暗号化/復号"""
    out = bytearray(len(data))
    mv = memoryview(data)
    block_count = (len(data) + 31) // 32
    pos = 0
    for counter in range(block_count):
        ks = hashlib.sha256(enc_key + nonce + struct.pack('>Q', counter)).digest()
        chunk = mv[pos:pos + 32]
        clen = len(chunk)
        for i in range(clen):
            out[pos + i] = chunk[i] ^ ks[i]
        pos += clen
    return bytes(out)


def seal_bytes(plaintext: bytes, secret: str | bytes, context: bytes = b'') -> bytes:
    """圧縮 → 暗号化 → HMAC-SHA256 署名して改ざん不可バイナリを生成"""
    sec = secret.encode('utf-8') if isinstance(secret, str) else secret
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(16)
    enc_key, mac_key = _derive_keys(sec + context, salt)
    compressed = zlib.compress(plaintext, level=6)
    ct = _keystream_xor(compressed, enc_key, nonce)
    header = MAGIC + salt + nonce
    tag = hmac.new(mac_key, header + context + ct, hashlib.sha256).digest()
    return header + tag + ct


def open_bytes(blob: bytes, secret: str | bytes, context: bytes = b'') -> bytes:
    """HMAC-SHA256 を検証してから復号・展開（改ざんや鍵不一致は ValueError）"""
    min_len = len(MAGIC) + 16 + 16 + 32
    if not isinstance(blob, (bytes, bytearray)) or len(blob) < min_len:
        raise ValueError('暗号データが破損しているか不正な形式です。')
    if blob[:len(MAGIC)] != MAGIC:
        raise ValueError('暗号ヘッダが一致しません。')

    sec = secret.encode('utf-8') if isinstance(secret, str) else secret
    offset = len(MAGIC)
    salt = blob[offset:offset + 16]
    nonce = blob[offset + 16:offset + 32]
    tag = blob[offset + 32:offset + 64]
    ct = blob[offset + 64:]

    enc_key, mac_key = _derive_keys(sec + context, salt)
    header = blob[:offset + 32]
    expected_tag = hmac.new(mac_key, header + context + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError('認証タグ不一致（別PCへのコピーまたはデータ改ざんを検知しました）。')

    compressed = _keystream_xor(ct, enc_key, nonce)
    return zlib.decompress(compressed)


def seal_json(obj, secret: str | bytes, context: bytes = b'') -> bytes:
    raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return seal_bytes(raw, secret, context=context)


def open_json(blob: bytes, secret: str | bytes, context: bytes = b''):
    raw = open_bytes(blob, secret, context=context)
    return json.loads(raw.decode('utf-8'))


def _safe_cmd(cmd: list[str], timeout: float = 2.0) -> str:
    try:
        kwargs: dict = {
            'stdout': subprocess.PIPE,
            'stderr': subprocess.DEVNULL,
            'timeout': timeout,
            'text': True,
        }
        if os.name == 'nt':
            kwargs['creationflags'] = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        res = subprocess.run(cmd, **kwargs)
        return (res.stdout or '').strip()
    except Exception:
        return ''


def get_machine_fingerprint() -> str:
    """
    PC固有のハードウェア識別子を生成する（例: PC-4F8A-9C12-B7E3）。
    他人のPCへフォルダや .exe をコピーした場合、この値が変化するため自動ロックが発動する。
    """
    parts = [platform.system(), platform.machine()]
    sys_name = platform.system().lower()

    if sys_name == 'windows':
        reg_guid = _safe_cmd([
            'reg', 'query', r'HKLM\SOFTWARE\Microsoft\Cryptography', '/v', 'MachineGuid'
        ])
        if reg_guid:
            parts.append(reg_guid.splitlines()[-1].strip())
        ps_uuid = _safe_cmd([
            'powershell', '-NoProfile', '-Command',
            '(Get-CimInstance Win32_ComputerSystemProduct).UUID'
        ])
        if ps_uuid:
            parts.append(ps_uuid)
        else:
            wmic_uuid = _safe_cmd(['wmic', 'csproduct', 'get', 'uuid'])
            if wmic_uuid:
                parts.append(wmic_uuid)
    elif sys_name == 'darwin':
        ioreg = _safe_cmd(['ioreg', '-rd1', '-c', 'IOPlatformExpertDevice'])
        for line in ioreg.splitlines():
            if 'IOPlatformUUID' in line:
                parts.append(line.strip())
                break
    else:
        for p in ('/etc/machine-id', '/var/lib/dbus/machine-id', '/sys/class/dmi/id/product_uuid'):
            fp = Path(p)
            if fp.exists():
                try:
                    txt = fp.read_text(encoding='utf-8', errors='ignore').strip()
                    if txt:
                        parts.append(txt)
                        break
                except Exception:
                    pass

    parts.append(str(uuid.getnode()))
    parts.append(platform.node())

    digest = hashlib.sha256('|'.join(parts).encode('utf-8')).hexdigest().upper()
    return f'PC-{digest[0:4]}-{digest[4:8]}-{digest[8:12]}'
