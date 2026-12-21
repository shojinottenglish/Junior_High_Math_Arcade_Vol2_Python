#!/usr/bin/env python3
"""
中学数学ゲームアーケード Vol.2.5 (Junior High Math Arcade Vol.2.5)
Zero-Dependency Python Local Server & REST API (default port 8795)
==================================================================
・Python標準ライブラリのみで完全動作（pip install 不要、Python 3.10+）
・厳選10大ゲーム × Lv.0〜Lv.3 問題自動生成・全22章カリキュラムマップ・ガチャ図鑑24体・リベンジ道場・ローカルランキング
・進捗は ./user_data/progress.json へスレッドセーフ＆アトミック保存
・--protected モード＆ assets.jma2 オンメモリ復号＆ JMA2. ライセンス認証対応

起動方法:
  python3 app.py
  python3 app.py --port 8795 --no-browser
  python3 app.py --protected
"""
from __future__ import annotations

import argparse
import copy
import datetime
import io
import json
import mimetypes
import os
import socket
import sys
import threading
import time
import urllib.parse
import uuid
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

# Prevent Windows cp932 UnicodeEncodeError when printing Japanese/emoji logs
for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

APP_VERSION = "2.5.0"
DEFAULT_PORT = 8795
IS_FROZEN = bool(getattr(sys, "frozen", False))

if IS_FROZEN:
    BUNDLE_DIR = Path(sys._MEIPASS).resolve()
    RUNTIME_DIR = Path(sys.executable).resolve().parent
else:
    BUNDLE_DIR = Path(__file__).resolve().parent
    RUNTIME_DIR = BUNDLE_DIR

APP_DIR = RUNTIME_DIR
WEB_DIR = BUNDLE_DIR / "web"
USER_DATA_DIR = RUNTIME_DIR / "user_data"
PROGRESS_FILE = USER_DATA_DIR / "progress.json"

if str(BUNDLE_DIR) not in sys.path:
    sys.path.insert(0, str(BUNDLE_DIR))

from arcade_engine import (  # noqa: E402
    DUPLICATE_REFUND,
    GACHA_COST,
    GAME_IDS,
    generate_game_pack,
    get_catalog,
    get_character_by_id,
    get_games_catalog,
    get_mini_lesson,
    pull_gacha,
)
from arcade_engine.game_problems import get_curriculum_game_map  # noqa: E402
from security import build_config  # noqa: E402
from security.asset_vault import VAULT_FILENAME, AssetVault  # noqa: E402
from security.license_guard import LicenseGuard, create_license_key  # noqa: E402

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("application/json", ".json")

ASSET_VAULT: AssetVault | None = None
LICENSE_GUARD: LicenseGuard | None = None
PROTECTED_MODE: bool = bool(build_config.PROTECTED_RELEASE)
PROGRESS_LOCK = threading.RLock()

GAME_META: dict[str, dict[str, Any]] = {g["id"]: g for g in get_games_catalog()}

# ---------------------------------------------------------------------------
# Player Progression, Rank & Atomic Storage
# ---------------------------------------------------------------------------

LEVEL_TITLES = [
    (1, "アーケード見習い"),
    (3, "エレベーター操縦士"),
    (5, "天秤バランサー"),
    (8, "レーザーシューター"),
    (11, "同類項クラフター"),
    (14, "ダブル天秤マスター"),
    (17, "トレジャー確率博士"),
    (20, "データ探偵エース"),
    (24, "立体＆相似ファクトリー長"),
    (28, "ダンジョン勇者"),
    (35, "中学数学アーケード皇帝"),
]

RANK_ORDER = {"C": 1, "B": 2, "A": 3, "S": 4}
RANK_COIN_BONUS = {"S": 50, "A": 30, "B": 15, "C": 5}
RANK_XP_BONUS = {"S": 60, "A": 40, "B": 20, "C": 10}


def ensure_dirs() -> None:
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)


def init_runtime(protected_override: bool | None = None) -> None:
    """Initialize encrypted AssetVault (if assets.jma2 exists) and LicenseGuard."""
    global ASSET_VAULT, LICENSE_GUARD, PROTECTED_MODE
    ensure_dirs()
    PROTECTED_MODE = bool(build_config.PROTECTED_RELEASE) if protected_override is None else bool(protected_override)
    vault_file = BUNDLE_DIR / VAULT_FILENAME
    if vault_file.exists():
        ASSET_VAULT = AssetVault(vault_file)
    else:
        ASSET_VAULT = None
    LICENSE_GUARD = LicenseGuard(USER_DATA_DIR, protected_mode=PROTECTED_MODE)


def _today_str() -> str:
    return datetime.date.today().isoformat()


def _now_iso() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def _level_info(xp: int) -> tuple[int, str, int, int]:
    xp_val = max(0, int(xp))
    level = 1 + xp_val // 120
    xp_in_level = xp_val % 120
    xp_for_next = 120
    title = LEVEL_TITLES[0][1]
    for min_lv, label in LEVEL_TITLES:
        if level >= min_lv:
            title = label
    return level, title, xp_in_level, xp_for_next


def _overall_rank(prog: dict[str, Any]) -> str:
    bests = prog.get("game_best_scores") or {}
    s_count = sum(1 for v in bests.values() if isinstance(v, dict) and v.get("best_rank") == "S")
    a_plus = sum(1 for v in bests.values() if isinstance(v, dict) and v.get("best_rank") in ("S", "A"))
    plays = int((prog.get("totals") or {}).get("games_played", 0))
    if s_count >= 4:
        return "S"
    if a_plus >= 3 or s_count >= 2:
        return "A"
    if plays >= 2:
        return "B"
    return "C"


def _default_progress() -> dict[str, Any]:
    return {
        "version": 2,
        "coins": 0,
        "xp": 0,
        "level": 1,
        "streak": {
            "current": 0,
            "best": 0,
            "last_date": "",
        },
        "game_best_scores": {},
        "unlocked_chars": [],
        "active_avatar": "",
        "revenge_bank": [],
        "leaderboard": [],
        "totals": {
            "games_played": 0,
            "total_correct": 0,
            "total_answered": 0,
            "best_combo": 0,
            "revenge_conquered": 0,
        },
        "settings": {
            "player_name": "チャレンジャー",
            "theme": "light",
            "mute": False,
        },
        "updated_at": _now_iso(),
    }


def _merge_defaults(raw: Any) -> dict[str, Any]:
    base = _default_progress()
    if not isinstance(raw, dict):
        return base
    for k in ("coins", "xp", "level", "active_avatar", "updated_at"):
        if k in raw:
            base[k] = raw[k]
    if isinstance(raw.get("streak"), dict):
        base["streak"].update(raw["streak"])
    if isinstance(raw.get("game_best_scores"), dict):
        base["game_best_scores"] = raw["game_best_scores"]
    if isinstance(raw.get("unlocked_chars"), list):
        seen: set[str] = set()
        cleaned: list[str] = []
        for cid in raw["unlocked_chars"]:
            s = str(cid)
            if s not in seen and get_character_by_id(s):
                seen.add(s)
                cleaned.append(s)
        base["unlocked_chars"] = cleaned
    if isinstance(raw.get("revenge_bank"), list):
        base["revenge_bank"] = raw["revenge_bank"][:200]
    if isinstance(raw.get("leaderboard"), list):
        base["leaderboard"] = raw["leaderboard"][:300]
    if isinstance(raw.get("totals"), dict):
        base["totals"].update(raw["totals"])
    if isinstance(raw.get("settings"), dict):
        base["settings"].update(raw["settings"])
    return base


def load_progress() -> dict[str, Any]:
    ensure_dirs()
    if not PROGRESS_FILE.exists():
        return _default_progress()
    try:
        data = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
        return _merge_defaults(data)
    except Exception:
        return _default_progress()


def save_progress(prog: dict[str, Any]) -> None:
    """Thread-safe atomic write to user_data/progress.json."""
    ensure_dirs()
    prog["updated_at"] = _now_iso()
    lv, _, _, _ = _level_info(int(prog.get("xp", 0)))
    prog["level"] = lv
    payload = json.dumps(prog, ensure_ascii=False, indent=2)
    tmp_path = PROGRESS_FILE.with_suffix(".json.tmp")
    tmp_path.write_text(payload, encoding="utf-8")
    os.replace(tmp_path, PROGRESS_FILE)


def _touch_streak(prog: dict[str, Any]) -> None:
    today = _today_str()
    streak = prog.setdefault("streak", {"current": 0, "best": 0, "last_date": ""})
    last = str(streak.get("last_date") or "")
    if last == today:
        if int(streak.get("current", 0)) < 1:
            streak["current"] = 1
    else:
        yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        if last == yesterday:
            streak["current"] = int(streak.get("current", 0)) + 1
        else:
            streak["current"] = 1
        streak["last_date"] = today
    streak["best"] = max(int(streak.get("best", 0)), int(streak.get("current", 0)))


def _enrich_progress(prog: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(prog)
    lv, title, xp_in, xp_next = _level_info(int(out.get("xp", 0)))
    out["level"] = lv
    out["level_title"] = title
    out["xp_in_level"] = xp_in
    out["xp_for_next"] = xp_next
    out["rank"] = _overall_rank(out)
    active_id = str(out.get("active_avatar") or "")
    out["active_avatar_info"] = get_character_by_id(active_id)
    unresolved = [m for m in out.get("revenge_bank", []) if not m.get("resolved")]
    out["revenge_unresolved_count"] = len(unresolved)
    out["ok"] = True
    return out


def _compute_run_rank(correct_count: int, total_count: int) -> tuple[str, float]:
    if total_count <= 0:
        return "C", 0.0
    acc = max(0.0, min(1.0, correct_count / total_count))
    if acc >= 0.90:
        return "S", acc
    if acc >= 0.75:
        return "A", acc
    if acc >= 0.55:
        return "B", acc
    return "C", acc


def _build_leaderboard_payload(prog: dict[str, Any], game_filter: str | None = None) -> dict[str, Any]:
    board = list(prog.get("leaderboard") or [])
    board.sort(key=lambda e: (-int(e.get("score", 0)), -float(e.get("accuracy", 0.0)), str(e.get("date", ""))), reverse=False)
    # Sort descending by score, then accuracy, then most recent date
    board.sort(key=lambda e: (int(e.get("score", 0)), float(e.get("accuracy", 0.0)), str(e.get("date", ""))), reverse=True)

    by_game: dict[str, list[dict[str, Any]]] = {gid: [] for gid in GAME_IDS}
    for entry in board:
        gid = str(entry.get("game_id") or "")
        if gid in by_game and len(by_game[gid]) < 20:
            by_game[gid].append(entry)

    overall = board[:25]
    entries = by_game.get(game_filter, []) if game_filter else overall
    return {
        "ok": True,
        "overall": overall,
        "by_game": by_game,
        "entries": entries,
        "game_id": game_filter or "all",
    }


# ---------------------------------------------------------------------------
# Portable ZIP Builder (Blocked in Protected Mode)
# ---------------------------------------------------------------------------


def build_app_zip_bytes() -> bytes:
    """Create a clean portable ZIP archive excluding user_data, admin_tools, and build caches."""
    exclude_dirs = {"user_data", "admin_tools", "__pycache__", ".git", "dist_release", "build", "dist", "python_runtime", ".venv", "venv"}
    exclude_exts = {".pyc", ".pyo", ".jma2", ".jmx", ".tmp", ".spec"}
    buf = io.BytesIO()
    root_name = "Junior_High_Math_Arcade_Vol2_Python"
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(BUNDLE_DIR.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(BUNDLE_DIR)
            if any(part in exclude_dirs for part in rel.parts):
                continue
            if p.suffix.lower() in exclude_exts or p.name.startswith("."):
                continue
            if p.name in ("3_license_manager.bat", "4_build_exe_windows.bat"):
                continue
            zf.writestr(f"{root_name}/{rel.as_posix()}", p.read_bytes())
    return buf.getvalue()


# ---------------------------------------------------------------------------
# HTTP Request Handler
# ---------------------------------------------------------------------------


class MathArcadeHandler(BaseHTTPRequestHandler):
    server_version = f"MathArcadeVol2/{APP_VERSION}"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Quiet clean server logging (suppress verbose per-asset spam unless error)
        if args and len(args) >= 2 and str(args[1]).startswith(("4", "5")):
            sys.stderr.write(f"[HTTP] {self.address_string()} - {format % args}\n")

    def _send_bytes(
        self,
        status: int,
        data: bytes,
        content_type: str,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: int, obj: Any) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, raw, "application/json; charset=utf-8", {"Cache-Control": "no-store"})

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        if length > 2 * 1024 * 1024:
            raise ValueError("Request body too large")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def _ensure_license_authorized(self) -> bool:
        if LICENSE_GUARD is None:
            init_runtime()
        assert LICENSE_GUARD is not None
        if not PROTECTED_MODE:
            return True
        st = LICENSE_GUARD.get_status(refresh=True)
        if st.get("authorized"):
            return True
        self._send_json(403, {
            "ok": False,
            "code": "LICENSE_REQUIRED",
            "error": st.get("message") or "ライセンス認証が必要です。",
            "licenseStatus": st,
        })
        return False

    # -------------------- GET --------------------

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if LICENSE_GUARD is None:
            init_runtime()

        try:
            if path == "/api/health":
                self._send_json(200, {
                    "ok": True,
                    "version": APP_VERSION,
                    "edition": "arcade_vol2",
                    "games_count": len(GAME_IDS),
                    "gacha_count": len(get_catalog()),
                    "protected_mode": PROTECTED_MODE,
                    "vault_loaded": bool(ASSET_VAULT and ASSET_VAULT.loaded),
                })
                return

            if path == "/api/license/status":
                st = LICENSE_GUARD.get_status()
                self._send_json(200, {"ok": True, "licenseStatus": st, **st})
                return

            if path.startswith("/api/"):
                if not self._ensure_license_authorized():
                    return

            if path == "/api/games":
                games = get_games_catalog()
                self._send_json(200, {
                    "ok": True,
                    "games": games,
                    "count": len(games),
                    "curriculum_map": get_curriculum_game_map(),
                })
                return

            if path == "/api/game/pack":
                game_id = (qs.get("game_id") or [""])[0].strip()
                lv_raw = (qs.get("level") or ["1"])[0]
                cnt_raw = (qs.get("count") or ["10"])[0]
                try:
                    lv = max(0, min(3, int(lv_raw)))
                except ValueError:
                    lv = 1
                try:
                    cnt = max(1, min(50, int(cnt_raw)))
                except ValueError:
                    cnt = 10
                if game_id not in GAME_IDS:
                    self._send_json(404, {"ok": False, "error": f"Unknown game_id: {game_id}"})
                    return
                if PROTECTED_MODE and LICENSE_GUARD and not LICENSE_GUARD.is_module_allowed(game_id):
                    self._send_json(403, {"ok": False, "error": f"現在のライセンスでは {game_id} は許可されていません。"})
                    return
                problems = generate_game_pack(game_id, level=lv, count=cnt)
                mini_lesson = get_mini_lesson(game_id, lv)
                self._send_json(200, {
                    "ok": True,
                    "game_id": game_id,
                    "level": lv,
                    "mini_lesson": mini_lesson,
                    "problems": problems,
                    "count": len(problems),
                })
                return

            if path == "/api/progress":
                with PROGRESS_LOCK:
                    prog = load_progress()
                self._send_json(200, _enrich_progress(prog))
                return

            if path == "/api/gacha/catalog":
                with PROGRESS_LOCK:
                    prog = load_progress()
                catalog = get_catalog()
                owned = list(prog.get("unlocked_chars") or [])
                self._send_json(200, {
                    "ok": True,
                    "characters": catalog,
                    "total": len(catalog),
                    "owned_ids": owned,
                    "owned_count": len(owned),
                    "coins": int(prog.get("coins", 0)),
                    "cost": GACHA_COST,
                    "refund": DUPLICATE_REFUND,
                    "active_avatar": str(prog.get("active_avatar") or ""),
                })
                return

            if path == "/api/leaderboard":
                game_filter = (qs.get("game_id") or [""])[0].strip() or None
                if game_filter and game_filter not in GAME_IDS and game_filter != "all":
                    game_filter = None
                if game_filter == "all":
                    game_filter = None
                with PROGRESS_LOCK:
                    prog = load_progress()
                self._send_json(200, _build_leaderboard_payload(prog, game_filter=game_filter))
                return

            if path == "/api/download-zip":
                if PROTECTED_MODE:
                    self._send_json(403, {"ok": False, "error": "配布保護モードではZIP出力は封印されています。"})
                    return
                zip_bytes = build_app_zip_bytes()
                self._send_bytes(
                    200,
                    zip_bytes,
                    "application/zip",
                    {
                        "Content-Disposition": 'attachment; filename="Junior_High_Math_Arcade_Vol2_Python.zip"',
                        "Cache-Control": "no-store",
                    },
                )
                return

            if path.startswith("/api/"):
                self._send_json(404, {"ok": False, "error": f"Unknown API endpoint: {path}"})
                return

            self._serve_static(path)
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    # -------------------- POST --------------------

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        if LICENSE_GUARD is None:
            init_runtime()

        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_json(400, {"ok": False, "error": f"Invalid JSON body: {exc}"})
            return

        try:
            # License endpoints must remain reachable even when locked
            if path == "/api/license/activate":
                key_str = str(body.get("key") or "").strip()
                try:
                    st = LICENSE_GUARD.activate(key_str)
                    self._send_json(200, {"ok": True, "licenseStatus": st, **st})
                except ValueError as exc:
                    st = LICENSE_GUARD.get_status()
                    self._send_json(400, {"ok": False, "error": str(exc), "licenseStatus": st})
                return

            if path == "/api/license/deactivate":
                st = LICENSE_GUARD.deactivate()
                self._send_json(200, {"ok": True, "licenseStatus": st, **st})
                return

            if path == "/api/license/issue":
                if PROTECTED_MODE:
                    self._send_json(403, {"ok": False, "error": "配布保護モードではライセンス発行機能は無効です。"})
                    return
                key_str, payload = create_license_key(
                    licensee=str(body.get("licensee") or "Licensed User"),
                    plan=str(body.get("plan") or "school"),
                    expires_at=body.get("expires_at") or None,
                    trial_days=body.get("trial_days") or None,
                    machine_id=body.get("machine_id") or None,
                    bind_first_pc=bool(body.get("bind_first_pc", True)),
                    max_launches=body.get("max_launches") or None,
                    modules=body.get("modules") if isinstance(body.get("modules"), list) else None,
                    watermark=bool(body.get("watermark", True)),
                    note=str(body.get("note") or ""),
                )
                self._send_json(200, {"ok": True, "key": key_str, "payload": payload})
                return

            if not self._ensure_license_authorized():
                return

            if path == "/api/progress/result":
                self._handle_progress_result(body)
                return

            if path == "/api/progress/revenge/resolve":
                self._handle_revenge_resolve(body)
                return

            if path == "/api/progress/settings":
                self._handle_settings(body)
                return

            if path == "/api/progress/reset":
                with PROGRESS_LOCK:
                    prog = _default_progress()
                    save_progress(prog)
                    enriched = _enrich_progress(prog)
                self._send_json(200, {"ok": True, "progress": enriched})
                return

            if path == "/api/gacha/pull":
                self._handle_gacha_pull()
                return

            self._send_json(404, {"ok": False, "error": f"Unknown API endpoint: {path}"})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    # -------------------- Endpoint Implementations --------------------

    def _handle_progress_result(self, body: dict[str, Any]) -> None:
        game_id = str(body.get("game_id") or "").strip()
        if game_id not in GAME_IDS:
            self._send_json(400, {"ok": False, "error": f"Invalid game_id: {game_id}"})
            return

        level = max(0, min(3, int(body.get("level", 1))))
        mode = str(body.get("mode") or "challenge").strip()
        if mode not in ("challenge", "endless", "revenge"):
            mode = "challenge"
        score = max(0, int(body.get("score", 0)))
        max_combo = max(0, int(body.get("max_combo", 0)))
        correct_count = max(0, int(body.get("correct_count", 0)))
        total_count = max(correct_count, int(body.get("total_count", 0)))
        mistakes_in = body.get("mistakes") if isinstance(body.get("mistakes"), list) else []

        rank, accuracy = _compute_run_rank(correct_count, total_count)

        with PROGRESS_LOCK:
            prog = load_progress()
            prev_level_num, _, _, _ = _level_info(int(prog.get("xp", 0)))

            # Check first-clear bonus for (game_id, level)
            bests = prog.setdefault("game_best_scores", {})
            g_rec = bests.setdefault(game_id, {
                "best_score": 0,
                "best_rank": "C",
                "best_combo": 0,
                "plays": 0,
                "by_level": {},
            })
            by_lv = g_rec.setdefault("by_level", {})
            lv_key = str(level)
            first_clear_bonus = lv_key not in by_lv and correct_count > 0

            combo_coins = min(50, max_combo * 5)
            combo_xp = min(40, max_combo * 4)
            coins_earned = (
                correct_count * 10
                + RANK_COIN_BONUS[rank]
                + combo_coins
                + (30 if first_clear_bonus else 0)
            )
            xp_earned = (
                correct_count * 15
                + RANK_XP_BONUS[rank]
                + combo_xp
                + (25 if first_clear_bonus else 0)
            )

            prog["coins"] = int(prog.get("coins", 0)) + coins_earned
            prog["xp"] = int(prog.get("xp", 0)) + xp_earned
            _touch_streak(prog)

            # Update totals
            totals = prog.setdefault("totals", {})
            totals["games_played"] = int(totals.get("games_played", 0)) + 1
            totals["total_correct"] = int(totals.get("total_correct", 0)) + correct_count
            totals["total_answered"] = int(totals.get("total_answered", 0)) + total_count
            totals["best_combo"] = max(int(totals.get("best_combo", 0)), max_combo)

            # Update best scores
            is_new_best = score > int(g_rec.get("best_score", 0))
            if is_new_best:
                g_rec["best_score"] = score
            if RANK_ORDER.get(rank, 0) > RANK_ORDER.get(str(g_rec.get("best_rank") or "C"), 0):
                g_rec["best_rank"] = rank
            g_rec["best_combo"] = max(int(g_rec.get("best_combo", 0)), max_combo)
            g_rec["plays"] = int(g_rec.get("plays", 0)) + 1
            g_rec["last_played"] = _now_iso()

            lv_rec = by_lv.setdefault(lv_key, {"best_score": 0, "best_rank": "C", "plays": 0})
            if score > int(lv_rec.get("best_score", 0)):
                lv_rec["best_score"] = score
            if RANK_ORDER.get(rank, 0) > RANK_ORDER.get(str(lv_rec.get("best_rank") or "C"), 0):
                lv_rec["best_rank"] = rank
            lv_rec["plays"] = int(lv_rec.get("plays", 0)) + 1

            # Register mistakes into revenge_bank (deduplicate unresolved by prompt+expected)
            revenge = prog.setdefault("revenge_bank", [])
            added_mistakes = 0
            for m in mistakes_in:
                if not isinstance(m, dict):
                    continue
                m_prompt = str(m.get("prompt") or "").strip()
                m_expected = str(m.get("expected") or "").strip()
                if not m_prompt:
                    continue
                dup = any(
                    (not existing.get("resolved"))
                    and existing.get("prompt") == m_prompt
                    and existing.get("expected") == m_expected
                    for existing in revenge
                )
                if not dup:
                    revenge.insert(0, {
                        "id": f"rev_{uuid.uuid4().hex[:10]}",
                        "game_id": game_id,
                        "level": level,
                        "topic": str(m.get("topic") or ""),
                        "prompt": m_prompt,
                        "expected": m_expected,
                        "user_answer": str(m.get("user_answer") or ""),
                        "hint": str(m.get("hint") or ""),
                        "explanation": str(m.get("explanation") or ""),
                        "created_at": _now_iso(),
                        "resolved": False,
                    })
                    added_mistakes += 1
            prog["revenge_bank"] = revenge[:200]

            # Record on local classroom leaderboard
            player_name = str(body.get("player_name") or prog.get("settings", {}).get("player_name") or "チャレンジャー").strip()[:24]
            if not player_name:
                player_name = "チャレンジャー"
            lb = prog.setdefault("leaderboard", [])
            lb.append({
                "id": f"lb_{uuid.uuid4().hex[:8]}",
                "player_name": player_name,
                "avatar": str(prog.get("active_avatar") or ""),
                "game_id": game_id,
                "level": level,
                "mode": mode,
                "score": score,
                "rank": rank,
                "accuracy": round(accuracy * 100, 1),
                "max_combo": max_combo,
                "correct_count": correct_count,
                "total_count": total_count,
                "date": _now_iso(),
            })
            # Keep top 200 overall sorted by score desc
            lb.sort(key=lambda e: (int(e.get("score", 0)), float(e.get("accuracy", 0.0)), str(e.get("date", ""))), reverse=True)
            prog["leaderboard"] = lb[:200]

            new_level_num, _, _, _ = _level_info(int(prog.get("xp", 0)))
            leveled_up = new_level_num > prev_level_num
            save_progress(prog)
            enriched = _enrich_progress(prog)

        self._send_json(200, {
            "ok": True,
            "game_id": game_id,
            "level": level,
            "mode": mode,
            "score": score,
            "rank": rank,
            "accuracy": round(accuracy * 100, 1),
            "coins_earned": coins_earned,
            "xp_earned": xp_earned,
            "first_clear_bonus": first_clear_bonus,
            "is_new_best": is_new_best,
            "added_mistakes": added_mistakes,
            "leveled_up": leveled_up,
            "coins": enriched["coins"],
            "xp": enriched["xp"],
            "player_level": enriched["level"],
            "progress": enriched,
        })

    def _handle_revenge_resolve(self, body: dict[str, Any]) -> None:
        mid = str(body.get("id") or body.get("mistake_id") or "").strip()
        if not mid:
            self._send_json(400, {"ok": False, "error": "id is required"})
            return

        with PROGRESS_LOCK:
            prog = load_progress()
            revenge = prog.setdefault("revenge_bank", [])
            target = None
            for item in revenge:
                if item.get("id") == mid:
                    target = item
                    break
            if target is None:
                self._send_json(404, {"ok": False, "error": f"Revenge entry not found: {mid}"})
                return

            already_resolved = bool(target.get("resolved"))
            coins_earned = 0
            xp_earned = 0
            if not already_resolved:
                target["resolved"] = True
                target["resolved_at"] = _now_iso()
                coins_earned = 20
                xp_earned = 25
                prog["coins"] = int(prog.get("coins", 0)) + coins_earned
                prog["xp"] = int(prog.get("xp", 0)) + xp_earned
                totals = prog.setdefault("totals", {})
                totals["revenge_conquered"] = int(totals.get("revenge_conquered", 0)) + 1
                _touch_streak(prog)
                save_progress(prog)

            enriched = _enrich_progress(prog)

        self._send_json(200, {
            "ok": True,
            "id": mid,
            "already_resolved": already_resolved,
            "coins_earned": coins_earned,
            "xp_earned": xp_earned,
            "coins": enriched["coins"],
            "revenge_bank": enriched["revenge_bank"],
            "progress": enriched,
        })

    def _handle_settings(self, body: dict[str, Any]) -> None:
        with PROGRESS_LOCK:
            prog = load_progress()
            settings = prog.setdefault("settings", {})

            if "player_name" in body and isinstance(body["player_name"], str):
                name = body["player_name"].strip()[:24]
                settings["player_name"] = name or "チャレンジャー"
            elif "student_name" in body and isinstance(body["student_name"], str):
                name = body["student_name"].strip()[:24]
                settings["player_name"] = name or "チャレンジャー"

            if "theme" in body and body["theme"] in ("light", "dark"):
                settings["theme"] = body["theme"]

            if "mute" in body:
                settings["mute"] = bool(body["mute"])

            if "active_avatar" in body:
                av = str(body.get("active_avatar") or "").strip()
                if av == "":
                    prog["active_avatar"] = ""
                elif av in (prog.get("unlocked_chars") or []):
                    prog["active_avatar"] = av
                else:
                    self._send_json(400, {"ok": False, "error": "未所持のキャラクターは装備できません。"})
                    return

            save_progress(prog)
            enriched = _enrich_progress(prog)

        self._send_json(200, {
            "ok": True,
            "settings": enriched["settings"],
            "active_avatar": enriched["active_avatar"],
            "active_avatar_info": enriched["active_avatar_info"],
            "progress": enriched,
        })

    def _handle_gacha_pull(self) -> None:
        with PROGRESS_LOCK:
            prog = load_progress()
            coins = int(prog.get("coins", 0))
            if coins < GACHA_COST:
                self._send_json(400, {
                    "ok": False,
                    "error": f"コインが足りません（{GACHA_COST}コイン必要、現在 {coins} コイン）",
                    "coins": coins,
                    "cost": GACHA_COST,
                })
                return

            owned = list(prog.get("unlocked_chars") or [])
            char, is_new, refund = pull_gacha(owned)
            coins = coins - GACHA_COST + refund
            prog["coins"] = coins
            if is_new:
                owned.append(char["id"])
                prog["unlocked_chars"] = owned
                if not prog.get("active_avatar"):
                    prog["active_avatar"] = char["id"]
            save_progress(prog)
            enriched = _enrich_progress(prog)

        self._send_json(200, {
            "ok": True,
            "character": char,
            "is_new": is_new,
            "refund_coins": refund,
            "coins": enriched["coins"],
            "owned_ids": enriched["unlocked_chars"],
            "owned_count": len(enriched["unlocked_chars"]),
            "active_avatar": enriched["active_avatar"],
            "progress": enriched,
        })

    # -------------------- Static File Serving --------------------

    def _serve_static(self, req_path: str) -> None:
        rel_path = urllib.parse.unquote(req_path).lstrip("/")
        if not rel_path:
            rel_path = "index.html"
        if ".." in Path(rel_path).parts:
            self._send_json(403, {"ok": False, "error": "Forbidden"})
            return

        # Serve from encrypted RAM AssetVault if running in protected .exe build
        if ASSET_VAULT and ASSET_VAULT.loaded:
            vault_key = f"web/{rel_path}"
            data = ASSET_VAULT.get(vault_key)
            if data is None and "." not in Path(rel_path).name:
                vault_key = "web/index.html"
                data = ASSET_VAULT.get(vault_key)
            if data is None:
                self._send_json(404, {"ok": False, "error": f"File not found: {req_path}"})
                return
            ctype, _ = mimetypes.guess_type(vault_key)
            ctype = ctype or "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/javascript", "application/json", "image/svg+xml"):
                ctype = f"{ctype}; charset=utf-8"
            self._send_bytes(200, data, ctype, {"Cache-Control": "no-cache"})
            return

        target = (WEB_DIR / rel_path).resolve()
        try:
            web_root = WEB_DIR.resolve()
            if not target.is_relative_to(web_root):
                self._send_json(403, {"ok": False, "error": "Forbidden"})
                return
        except Exception:
            self._send_json(403, {"ok": False, "error": "Forbidden"})
            return

        if target.is_dir():
            target = target / "index.html"

        if not target.exists() or not target.is_file():
            if "." not in Path(rel_path).name and (WEB_DIR / "index.html").exists():
                target = (WEB_DIR / "index.html").resolve()
            else:
                self._send_json(404, {"ok": False, "error": f"File not found: {req_path}"})
                return

        ctype, _ = mimetypes.guess_type(str(target))
        ctype = ctype or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json", "image/svg+xml"):
            ctype = f"{ctype}; charset=utf-8"

        data = target.read_bytes()
        self._send_bytes(200, data, ctype, {"Cache-Control": "no-cache"})


# ---------------------------------------------------------------------------
# Port Selection & CLI Entrypoint
# ---------------------------------------------------------------------------


def pick_port(start_port: int = DEFAULT_PORT, host: str = "127.0.0.1", strict: bool = False) -> int:
    """Find an available TCP port starting from `start_port`."""
    max_tries = 1 if strict else 50
    for offset in range(max_tries):
        port = start_port + offset
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((host, port))
                return port
            except OSError:
                continue
    raise RuntimeError(f"ポート {start_port} 付近に空きが見つかりませんでした。")


def create_server(
    host: str = "127.0.0.1",
    port: int = DEFAULT_PORT,
    strict_port: bool = False,
) -> tuple[ThreadingHTTPServer, int]:
    ensure_dirs()
    chosen_port = pick_port(port, host=host, strict=strict_port)
    server = ThreadingHTTPServer((host, chosen_port), MathArcadeHandler)
    return server, chosen_port


def main() -> None:
    parser = argparse.ArgumentParser(
        description="中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2) ローカルサーバー"
    )
    parser.add_argument("--host", default="127.0.0.1", help="バインドホスト (既定: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"待ち受けポート (既定: {DEFAULT_PORT})")
    parser.add_argument("--strict-port", action="store_true", help="指定ポートが空いていない場合エラー終了")
    parser.add_argument("--no-browser", action="store_true", help="起動時にブラウザを自動で開かない")
    parser.add_argument("--protected", action="store_true", help="配布保護モード（ライセンス必須・ZIP封印）で起動")
    args = parser.parse_args()

    init_runtime(protected_override=True if args.protected else None)
    server, port = create_server(host=args.host, port=args.port, strict_port=args.strict_port)
    url = f"http://{args.host}:{port}"

    print("=" * 66)
    print(f"  🎮 中学数学ゲームアーケード Vol.2.5 (厳選{len(GAME_IDS)}大ゲーム・全22章対応)")
    print("=" * 66)
    print(f"  URL            : {url}")
    print(f"  保護モード     : {'ON (ライセンス認証必須)' if PROTECTED_MODE else 'OFF (通常モード)'}")
    print(f"  暗号アセット   : {'ON (assets.jma2 RAM復号)' if (ASSET_VAULT and ASSET_VAULT.loaded) else 'OFF (web/ 直接配信)'}")
    if LICENSE_GUARD:
        st = LICENSE_GUARD.get_status()
        print(f"  端末ID         : {st.get('machineId')}")
        print(f"  ライセンス状態 : {st.get('reasonCode')} - {st.get('message')}")
    print("  終了するには Ctrl+C を押してください。")
    print("=" * 66)

    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nサーバーを終了しました。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
