"""
中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2) — ライセンス保護・期限管理・コピー防止エンジン
==============================================================================================================
対応機能:
  1. HMAC-SHA256 署名付きオフライン・ライセンスキー (JMA2.<payload>.<sig>)
  2. PC固有ハードウェアIDロック（指定PC専用キー / 初回起動自動ロック）
  3. 有効期限チェック（固定日 YYYY-MM-DD ＆ 初回起動から N 日間体験）
  4. PC時計巻き戻し検知（アプリフォルダ＋OSユーザー領域の二重暗号アンカー）
  5. 最大起動回数制限（体験版での回数制限）
  6. 機能モジュール制御（all / elevator / balance / graph_shooter / algebra_drop / geometry_bridge / boss_rpg / gacha / revenge / leaderboard）
  7. 失効リスト（ローカル内蔵＋任意のオンライン失効URL）
  8. 画面透かし（登録者名・ライセンスID・端末ID）＆ 再配布封印
"""
from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.request
from pathlib import Path

from . import build_config
from .crypto_box import get_machine_fingerprint, open_json, seal_json

KEY_PREFIX = 'JMA2'
LICENSE_FILENAME = '.jma2_license.dat'
LICENSE_CONTEXT = b'jma2-license-vault-v1'
ANCHOR_CONTEXT = b'jma2-clock-anchor-v1'
CLOCK_SKEW_TOLERANCE_SEC = 600  # 10分以内の軽微な時計補正は許容

VALID_MODULES = (
    'all',
    'elevator',
    'balance',
    'graph_shooter',
    'algebra_drop',
    'geometry_bridge',
    'boss_rpg',
    'gacha',
    'revenge',
    'leaderboard',
)


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode('ascii').rstrip('=')


def _b64u_decode(s: str) -> bytes:
    pad = '=' * (-len(s) % 4)
    return base64.urlsafe_b64decode((s + pad).encode('ascii'))


def _normalize_modules(modules: list[str] | tuple[str, ...] | str | None) -> list[str]:
    if not modules:
        return ['all']
    if isinstance(modules, str):
        raw = [m.strip().lower() for m in modules.split(',') if m.strip()]
    else:
        raw = [str(m).strip().lower() for m in modules if str(m).strip()]
    cleaned = [m for m in raw if m in VALID_MODULES]
    if not cleaned or 'all' in cleaned:
        return ['all']
    seen: set[str] = set()
    out: list[str] = []
    for m in cleaned:
        if m not in seen:
            seen.add(m)
            out.append(m)
    return out


def sign_license_payload(payload: dict, secret: str | None = None) -> str:
    """管理者ツール用: ペイロード辞書から改ざん不可なライセンスキー文字列を発行"""
    sec = (secret or build_config.MASTER_SECRET).encode('utf-8')
    raw = json.dumps(payload, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8')
    p_b64 = _b64u_encode(raw)
    sig = hmac.new(sec, f'{KEY_PREFIX}.{p_b64}'.encode('ascii'), hashlib.sha256).digest()[:24]
    return f'{KEY_PREFIX}.{p_b64}.{_b64u_encode(sig)}'


def verify_license_key_signature(key_str: str, secret: str | None = None) -> dict:
    """ライセンスキーのフォーマットと HMAC-SHA256 署名を検証してペイロードを返す"""
    cleaned = ''.join(str(key_str or '').split())
    parts = cleaned.split('.')
    if len(parts) != 3 or parts[0] != KEY_PREFIX:
        raise ValueError(f'ライセンスキーの形式が正しくありません（{KEY_PREFIX}.〜 で始まるキーを入力してください）。')
    _, p_b64, s_b64 = parts
    sec = (secret or build_config.MASTER_SECRET).encode('utf-8')
    expected = hmac.new(sec, f'{KEY_PREFIX}.{p_b64}'.encode('ascii'), hashlib.sha256).digest()[:24]
    try:
        given = _b64u_decode(s_b64)
        payload = json.loads(_b64u_decode(p_b64).decode('utf-8'))
    except Exception as exc:
        raise ValueError('ライセンスキーのデコードに失敗しました。') from exc

    if not hmac.compare_digest(expected, given):
        raise ValueError('ライセンスキーの署名が無効です（キーの誤入力または改ざん）。')
    if not isinstance(payload, dict) or not payload.get('license_id'):
        raise ValueError('ライセンスデータに必須項目が不足しています。')
    return payload


def create_license_key(
    licensee: str,
    plan: str = 'school',
    expires_at: str | None = None,
    trial_days: int | None = None,
    machine_id: str | None = None,
    bind_first_pc: bool = True,
    max_launches: int | None = None,
    modules: list[str] | str | None = None,
    watermark: bool = True,
    note: str = '',
    license_id: str | None = None,
    secret: str | None = None,
) -> tuple[str, dict]:
    """各種制限オプションを組み合わせたライセンスキーを生成"""
    lid = license_id or f'JMA2-{time.strftime("%Y%m")}-{secrets.token_hex(3).upper()}'
    td = int(trial_days) if trial_days not in (None, '', 0, '0') else None
    ml = int(max_launches) if max_launches not in (None, '', 0, '0') else None
    exp = str(expires_at).strip() if expires_at else None
    if exp == '':
        exp = None
    mid = str(machine_id).strip().upper() if machine_id else None
    if mid == '':
        mid = None

    payload = {
        'license_id': lid,
        'licensee': (licensee or '').strip() or 'Licensed User',
        'plan': (plan or 'school').strip(),
        'issued_at': int(time.time()),
        'expires_at': exp,
        'trial_days': td,
        'machine_id': mid,
        'bind_first_pc': bool(bind_first_pc),
        'max_launches': ml,
        'modules': _normalize_modules(modules),
        'watermark': bool(watermark),
        'note': (note or '').strip(),
    }
    return sign_license_payload(payload, secret=secret), payload


def _parse_expiry_epoch(date_str: str) -> int:
    """YYYY-MM-DD をその日の 23:59:59 (UTC) タイムスタンプに変換"""
    dt = datetime.datetime.strptime(date_str.strip(), '%Y-%m-%d')
    dt_end = dt.replace(hour=23, minute=59, second=59, tzinfo=datetime.timezone.utc)
    return int(dt_end.timestamp())


def _get_os_anchor_path(build_id: str) -> Path:
    """ユーザーホーム / LocalAppData 側の隠し副次アンカーファイルパス"""
    h = hashlib.sha256(f'jma2-anchor:{build_id}'.encode('utf-8')).hexdigest()[:16]
    if os.name == 'nt':
        base = Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'JMA2_Arcade_Guard'
    else:
        base = Path.home() / '.config' / 'jma2_arcade_guard'
    return base / f'.anchor_{h}.dat'


class LicenseGuard:
    """起動時・APIアクセス時のライセンス検証・コピー防止・時計巻き戻し検知を一括管理"""

    def __init__(
        self,
        user_data_dir: Path,
        protected_mode: bool | None = None,
        secret: str | None = None,
        anchor_path: Path | None = None,
    ):
        self.user_data_dir = Path(user_data_dir)
        self.protected_mode = build_config.PROTECTED_RELEASE if protected_mode is None else bool(protected_mode)
        self.secret = secret or build_config.MASTER_SECRET
        self.build_id = build_config.APP_BUILD_ID
        self.machine_id = get_machine_fingerprint()
        self.vault_path = self.user_data_dir / LICENSE_FILENAME
        self.anchor_path = Path(anchor_path) if anchor_path is not None else _get_os_anchor_path(self.build_id)
        self._machine_secret = f'{self.secret}|MACHINE|{self.machine_id}|{self.build_id}'
        self._online_revoked_cache: set[str] | None = None
        self._status = self._evaluate(count_launch=True)

    def _read_encrypted(self, path: Path, context: bytes):
        if not path.exists():
            return None, None
        try:
            return open_json(path.read_bytes(), self._machine_secret, context=context), None
        except Exception as exc:
            return None, str(exc)

    def _write_encrypted(self, path: Path, data: dict, context: bytes):
        path.parent.mkdir(parents=True, exist_ok=True)
        blob = seal_json(data, self._machine_secret, context=context)
        tmp = path.with_suffix(path.suffix + '.tmp')
        tmp.write_bytes(blob)
        os.replace(tmp, path)

    def _fetch_online_revocations(self, force_refresh: bool = False) -> set[str]:
        if self._online_revoked_cache is not None and not force_refresh:
            return self._online_revoked_cache
        revoked = set(build_config.REVOKED_LICENSE_IDS or [])
        url = (build_config.ONLINE_REVOCATION_URL or '').strip()
        if url:
            try:
                with urllib.request.urlopen(url, timeout=3) as resp:
                    body = json.loads(resp.read().decode('utf-8'))
                    if isinstance(body, list):
                        revoked.update(str(x) for x in body)
                    elif isinstance(body, dict) and isinstance(body.get('revoked'), list):
                        revoked.update(str(x) for x in body['revoked'])
            except Exception:
                pass
        self._online_revoked_cache = revoked
        return revoked

    def _build_locked_status(self, reason_code: str, message: str, payload: dict | None = None) -> dict:
        return {
            'protectedMode': self.protected_mode,
            'authorized': not self.protected_mode,
            'licenseValid': False,
            'reasonCode': reason_code,
            'message': message,
            'machineId': self.machine_id,
            'antiCopyUi': self.protected_mode and build_config.ANTI_COPY_UI,
            'watermark': False,
            'watermarkText': '',
            'allowedModules': ['all'] if not self.protected_mode else [],
            'license': payload,
            'daysRemaining': None,
            'launchesRemaining': None,
            'launchesUsed': 0,
        }

    def _evaluate(self, count_launch: bool = False) -> dict:
        now = int(time.time())
        vault, vault_err = self._read_encrypted(self.vault_path, LICENSE_CONTEXT)
        anchor, _anchor_err = self._read_encrypted(self.anchor_path, ANCHOR_CONTEXT)

        if vault_err:
            return self._build_locked_status(
                'COPIED_OR_TAMPERED',
                '別のPCへコピーされたか、ライセンスファイルが破損しています。このPC専用の正規ライセンスキーを再認証してください。',
            )

        if not vault or not vault.get('key'):
            return self._build_locked_status(
                'NOT_ACTIVATED',
                'ライセンスキーが未登録です。発行されたライセンスキー（JMA2.〜）を入力してアクティベーションしてください。',
            )

        try:
            payload = verify_license_key_signature(vault['key'], secret=self.secret)
        except ValueError as exc:
            return self._build_locked_status('INVALID_SIGNATURE', str(exc))

        lid = payload['license_id']

        if lid in self._fetch_online_revocations(force_refresh=True):
            return self._build_locked_status(
                'REVOKED',
                f'このライセンス（{lid}）は管理者により無効化（失効）されています。',
                payload,
            )

        req_machine = payload.get('machine_id')
        if req_machine and req_machine.upper() != self.machine_id.upper():
            return self._build_locked_status(
                'MACHINE_MISMATCH',
                f'このライセンスは別端末（{req_machine}）専用です。このPC（{self.machine_id}）では利用できません。',
                payload,
            )

        bound_machine = vault.get('bound_machine_id')
        if payload.get('bind_first_pc') and bound_machine and bound_machine.upper() != self.machine_id.upper():
            return self._build_locked_status(
                'MACHINE_MISMATCH',
                'このライセンスは初回登録されたPCにロックされています（コピー不可）。',
                payload,
            )

        anchor_rec = (anchor or {}).get('licenses', {}).get(lid, {}) if isinstance(anchor, dict) else {}
        last_seen = max(
            int(vault.get('last_seen_utc') or 0),
            int(anchor_rec.get('last_seen_utc') or 0),
            int((anchor or {}).get('global_last_seen_utc') or 0),
        )
        if last_seen > 0 and now + CLOCK_SKEW_TOLERANCE_SEC < last_seen:
            return self._build_locked_status(
                'CLOCK_ROLLBACK',
                'PCのシステム時計が過去へ巻き戻されたことを検知しました。正確な日時に戻してから再起動してください。',
                payload,
            )

        first_act_candidates = [
            x for x in (vault.get('first_activated_utc'), anchor_rec.get('first_activated_utc')) if x
        ]
        first_activated = min(first_act_candidates) if first_act_candidates else now

        prev_launches = max(int(vault.get('launch_count') or 0), int(anchor_rec.get('launch_count') or 0))
        launches_used = prev_launches + (1 if count_launch else 0)
        max_launches = payload.get('max_launches')
        if max_launches and launches_used > int(max_launches):
            return self._build_locked_status(
                'LAUNCH_LIMIT_EXCEEDED',
                f'このライセンスの上限起動回数（{max_launches}回）に達しました。正規ライセンスへ更新してください。',
                payload,
            )

        expiry_epochs = []
        if payload.get('expires_at'):
            try:
                expiry_epochs.append(_parse_expiry_epoch(payload['expires_at']))
            except Exception:
                return self._build_locked_status('INVALID_EXPIRY', '有効期限の書式が不正です。', payload)
        if payload.get('trial_days'):
            expiry_epochs.append(first_activated + int(payload['trial_days']) * 86400)

        effective_expiry = min(expiry_epochs) if expiry_epochs else None
        days_remaining = None
        effective_expiry_str = None
        if effective_expiry is not None:
            if now > effective_expiry:
                exp_dt = datetime.datetime.fromtimestamp(effective_expiry, tz=datetime.timezone.utc).strftime('%Y-%m-%d')
                return self._build_locked_status(
                    'EXPIRED',
                    f'利用期限（{exp_dt}）を過ぎています。新しいライセンスキーを入力してください。',
                    payload,
                )
            days_remaining = max(0, int((effective_expiry - now + 86399) // 86400))
            effective_expiry_str = datetime.datetime.fromtimestamp(
                effective_expiry, tz=datetime.timezone.utc
            ).strftime('%Y-%m-%d')

        vault['bound_machine_id'] = self.machine_id
        vault['first_activated_utc'] = first_activated
        vault['last_seen_utc'] = max(now, last_seen)
        vault['launch_count'] = launches_used
        try:
            self._write_encrypted(self.vault_path, vault, LICENSE_CONTEXT)
        except Exception:
            pass

        anchor_data = anchor if isinstance(anchor, dict) else {'licenses': {}}
        anchor_data.setdefault('licenses', {})
        anchor_data['global_last_seen_utc'] = max(now, int(anchor_data.get('global_last_seen_utc') or 0))
        anchor_data['licenses'][lid] = {
            'first_activated_utc': first_activated,
            'last_seen_utc': max(now, last_seen),
            'launch_count': launches_used,
            'machine_id': self.machine_id,
        }
        try:
            self._write_encrypted(self.anchor_path, anchor_data, ANCHOR_CONTEXT)
        except Exception:
            pass

        modules = _normalize_modules(payload.get('modules'))
        show_wm = bool(payload.get('watermark', True)) and build_config.ENABLE_WATERMARK
        wm_text = f"{payload.get('licensee', '')} | {lid} | {self.machine_id}"
        if effective_expiry_str:
            wm_text += f" | 期限:{effective_expiry_str}"

        return {
            'protectedMode': self.protected_mode,
            'authorized': True,
            'licenseValid': True,
            'reasonCode': 'OK',
            'message': '正規ライセンス認証済み',
            'machineId': self.machine_id,
            'antiCopyUi': self.protected_mode and build_config.ANTI_COPY_UI,
            'watermark': show_wm,
            'watermarkText': wm_text,
            'allowedModules': modules,
            'license': {
                'licenseId': lid,
                'licensee': payload.get('licensee'),
                'plan': payload.get('plan'),
                'expiresAt': effective_expiry_str,
                'trialDays': payload.get('trial_days'),
                'machineLocked': bool(payload.get('machine_id') or payload.get('bind_first_pc')),
                'maxLaunches': max_launches,
                'modules': modules,
                'note': payload.get('note', ''),
            },
            'daysRemaining': days_remaining,
            'launchesUsed': launches_used,
            'launchesRemaining': (int(max_launches) - launches_used) if max_launches else None,
        }

    def get_status(self, refresh: bool = False) -> dict:
        if refresh:
            self._status = self._evaluate(count_launch=False)
        return self._status

    def is_authorized(self) -> bool:
        return bool(self._status.get('authorized'))

    def is_module_allowed(self, module_name: str) -> bool:
        if not self.protected_mode:
            return True
        if not self.is_authorized():
            return False
        mods = self._status.get('allowedModules') or []
        return 'all' in mods or module_name in mods

    def activate(self, key_str: str) -> dict:
        """新しいライセンスキーを検証して端末固有暗号Vaultへ登録する"""
        payload = verify_license_key_signature(key_str, secret=self.secret)
        lid = payload['license_id']
        if lid in self._fetch_online_revocations(force_refresh=True):
            raise ValueError(f'このライセンス（{lid}）は失効しています。')
        req_machine = payload.get('machine_id')
        if req_machine and req_machine.upper() != self.machine_id.upper():
            raise ValueError(
                f'端末IDが一致しません。このキーは {req_machine} 専用です（このPCの端末ID: {self.machine_id}）。'
            )

        now = int(time.time())
        anchor, _ = self._read_encrypted(self.anchor_path, ANCHOR_CONTEXT)
        anchor_rec = (anchor or {}).get('licenses', {}).get(lid, {}) if isinstance(anchor, dict) else {}
        first_activated = int(anchor_rec.get('first_activated_utc') or now)
        prev_launches = int(anchor_rec.get('launch_count') or 0)

        vault_data = {
            'key': ''.join(key_str.split()),
            'bound_machine_id': self.machine_id,
            'first_activated_utc': first_activated,
            'last_seen_utc': now,
            'launch_count': prev_launches,
        }
        self._write_encrypted(self.vault_path, vault_data, LICENSE_CONTEXT)
        self._status = self._evaluate(count_launch=True)
        if not self._status['licenseValid']:
            raise ValueError(self._status['message'])
        return self._status

    def deactivate(self) -> dict:
        """ローカルのライセンス登録を解除（アンカーの履歴は不正リセット防止のため残す）"""
        if self.vault_path.exists():
            self.vault_path.unlink()
        self._status = self._evaluate(count_launch=False)
        return self._status
