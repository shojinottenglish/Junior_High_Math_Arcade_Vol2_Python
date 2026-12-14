#!/usr/bin/env python3
"""
Junior High Math Arcade Vol.2 — End-to-End Integration & Verification Suite
Tests:
  1. All 6 games × Lv.0–Lv.3 mathematical problem integrity (240+ generated problems)
  2. Gacha catalog (24 characters) & pull mechanics
  3. Full REST API & static file serving (all 10 JS files, lobby, result, revenge, gacha, leaderboard, ZIP)
  4. Protected mode (--protected / JMA2. license gate) & encrypted assets.jma2 RAM vault
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

ALL_GAME_IDS = [
    "elevator",
    "balance",
    "graph_shooter",
    "algebra_drop",
    "geometry_bridge",
    "boss_rpg",
]


class TestGameProblemsAndGacha(unittest.TestCase):
    def test_games_catalog_and_mini_lessons(self):
        from arcade_engine.game_problems import get_games_catalog

        catalog = get_games_catalog()
        ids = [g["id"] for g in catalog]
        self.assertEqual(ids, ALL_GAME_IDS)
        for g in catalog:
            self.assertTrue(g.get("title"), g["id"])
            self.assertIn("mini_lessons", g)
            for lv in (0, 1, 2, 3):
                ml = g["mini_lessons"].get(str(lv)) or g["mini_lessons"].get(lv)
                self.assertIsNotNone(ml, f"{g['id']} missing mini_lesson for Lv.{lv}")

    def test_all_6_games_all_levels_math_integrity(self):
        from arcade_engine.game_problems import generate_game_pack

        for gid in ALL_GAME_IDS:
            for lv in (0, 1, 2, 3):
                pack = generate_game_pack(gid, level=lv, count=10)
                probs = pack if isinstance(pack, list) else pack["problems"]
                self.assertEqual(len(probs), 10, f"{gid} lv={lv}")
                for p in probs:
                    self.assertTrue(p.get("prompt"), f"{gid} missing prompt")
                    self.assertTrue(p.get("hint"), f"{gid} missing hint")
                    self.assertTrue(p.get("explanation"), f"{gid} missing explanation")
                    self.assertIsNotNone(p.get("expected"), f"{gid} missing expected")

                    if gid == "elevator":
                        tf = p["target_floor"]
                        self.assertGreaterEqual(tf, -12)
                        self.assertLessEqual(tf, 12)
                        self.assertEqual(len(set(p["choices"])), 4)
                        self.assertIn(tf, p["choices"])

                    elif gid == "balance":
                        sol = p["solution"]
                        lhs = p["left_x"] * sol + p["left_c"]
                        rhs = p["right_x"] * sol + p["right_c"]
                        self.assertEqual(lhs, rhs, f"Balance equation mismatch: {p}")
                        self.assertEqual(len(set(p["choices"])), 4)
                        self.assertIn(sol, p["choices"])

                    elif gid == "graph_shooter":
                        a = p["target_a"]
                        b = p["target_b"]
                        ftype = p["func_type"]
                        self.assertIn(a, p["a_options"])
                        if ftype == "linear":
                            self.assertIn(b, p["b_options"])
                        self.assertGreaterEqual(len(p["targets"]), 2)
                        for tx, ty in p["targets"]:
                            self.assertGreaterEqual(tx, -6)
                            self.assertLessEqual(tx, 6)
                            self.assertGreaterEqual(ty, -6)
                            self.assertLessEqual(ty, 6)
                            if ftype == "quadratic":
                                self.assertAlmostEqual(ty, a * tx * tx, places=6)
                            else:
                                self.assertAlmostEqual(ty, a * tx + b, places=6)

                    elif gid == "algebra_drop":
                        if p["submode"] == "combine":
                            sx = sum(t["coef"] for t in p["terms"] if t["group"] == "x")
                            sy = sum(t["coef"] for t in p["terms"] if t["group"] == "y")
                            sc = sum(t["coef"] for t in p["terms"] if t["group"] == "const")
                            self.assertEqual(sx, p["result_x"])
                            self.assertEqual(sy, p["result_y"])
                            self.assertEqual(sc, p["result_const"])
                            self.assertEqual(len(set(p["choices"])), 4)
                            self.assertIn(p["expected"], p["choices"])
                        else:
                            self.assertEqual(p["root_p"] + p["root_q"], p["sum_b"])
                            self.assertEqual(p["root_p"] * p["root_q"], p["prod_c"])
                            self.assertIn(p["root_p"], p["number_pool"])
                            self.assertIn(p["root_q"], p["number_pool"])

                    elif gid == "geometry_bridge":
                        self.assertEqual(len(set(p["choices"])), 4)
                        idx = p["answer_index"]
                        self.assertIn(idx, (0, 1, 2, 3))
                        self.assertEqual(p["choices"][idx], p["expected"])

                    elif gid == "boss_rpg":
                        self.assertEqual(len(set(p["choices"])), 4)
                        idx = p["answer_index"]
                        self.assertIn(idx, (0, 1, 2, 3))
                        self.assertEqual(p["choices"][idx], p["expected"])

    def test_gacha_catalog_24_characters(self):
        from arcade_engine.gacha_catalog import GACHA_CHARACTERS

        self.assertEqual(len(GACHA_CHARACTERS), 24)
        ids = {c["id"] for c in GACHA_CHARACTERS}
        self.assertEqual(len(ids), 24)
        rarities = {c["rarity"] for c in GACHA_CHARACTERS}
        self.assertEqual(rarities, {"N", "R", "SR", "SSR"})


class TestLiveArcadeAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import app as arcade_app

        cls.tmp_dir = tempfile.TemporaryDirectory()
        cls.orig_user_data = arcade_app.USER_DATA_DIR
        cls.orig_progress_file = arcade_app.PROGRESS_FILE
        arcade_app.USER_DATA_DIR = Path(cls.tmp_dir.name)
        arcade_app.PROGRESS_FILE = Path(cls.tmp_dir.name) / "progress.json"
        arcade_app.init_runtime(protected_override=False)

        cls.server = arcade_app.ThreadingHTTPServer(("127.0.0.1", 0), arcade_app.MathArcadeHandler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        import app as arcade_app

        cls.server.shutdown()
        cls.server.server_close()
        arcade_app.USER_DATA_DIR = cls.orig_user_data
        arcade_app.PROGRESS_FILE = cls.orig_progress_file
        cls.tmp_dir.cleanup()

    def _get(self, path: str):
        with urllib.request.urlopen(self.base_url + path, timeout=5) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read()

    def _post(self, path: str, payload: dict):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_static_files_all_present(self):
        assets = [
            "/",
            "/styles/arcade.css",
            "/js/math_render.js",
            "/js/sound_fx.js",
            "/js/license_ui.js",
            "/js/game_elevator.js",
            "/js/game_balance.js",
            "/js/game_graph_shooter.js",
            "/js/game_algebra_drop.js",
            "/js/game_geometry_bridge.js",
            "/js/game_boss_rpg.js",
            "/js/app.js",
        ]
        for a in assets:
            status, _, body = self._get(a)
            self.assertEqual(status, 200, a)
            self.assertGreater(len(body), 100, a)

    def test_health_games_and_packs(self):
        status, _, body = self._get("/api/health")
        self.assertEqual(status, 200)
        h = json.loads(body)
        self.assertTrue(h["ok"])
        self.assertEqual(h["edition"], "arcade_vol2")
        self.assertEqual(h["games_count"], 6)
        self.assertEqual(h["gacha_count"], 24)

        status, _, body = self._get("/api/games")
        self.assertEqual(status, 200)
        gdata = json.loads(body)
        self.assertEqual(len(gdata["games"]), 6)

        for gid in ALL_GAME_IDS:
            status, _, body = self._get(f"/api/game/pack?game_id={gid}&level=1&count=5")
            self.assertEqual(status, 200, gid)
            pk = json.loads(body)
            self.assertTrue(pk["ok"])
            self.assertEqual(len(pk["problems"]), 5)

    def test_result_revenge_gacha_and_leaderboard_flow(self):
        # Record a strong result -> earns coins, XP, S/A rank, leaderboard entry, and 1 mistake
        status, res = self._post("/api/progress/result", {
            "game_id": "elevator",
            "level": 1,
            "mode": "challenge",
            "score": 1450,
            "max_combo": 7,
            "correct_count": 9,
            "total_count": 10,
            "mistakes": [
                {
                    "id": "m_test_1",
                    "prompt": "$-3 - (-5)$",
                    "expected": "2",
                    "user_answer": "-8",
                    "hint": "マイナスをひくとプラスになるよ！",
                    "explanation": "$-3 - (-5) = -3 + 5 = 2$",
                    "topic": "正負のひき算",
                }
            ],
        })
        self.assertEqual(status, 200)
        self.assertTrue(res["ok"])
        self.assertEqual(res["rank"], "S")
        self.assertGreaterEqual(res["coins_earned"], 100)

        # Pull gacha (100 coins!)
        status, gacha = self._post("/api/gacha/pull", {})
        self.assertEqual(status, 200)
        self.assertTrue(gacha["ok"])
        self.assertIn("character", gacha)

        # Resolve mistake in revenge bank
        status, _, body = self._get("/api/progress")
        prog = json.loads(body)
        revenge = prog["revenge_bank"]
        self.assertGreaterEqual(len(revenge), 1)
        status, rres = self._post("/api/progress/revenge/resolve", {"id": revenge[0]["id"]})
        self.assertEqual(status, 200)
        self.assertTrue(rres["ok"])

        # Leaderboard check
        status, _, body = self._get("/api/leaderboard")
        self.assertEqual(status, 200)
        lb = json.loads(body)
        self.assertTrue(lb["ok"])

    def test_security_jma2_and_zip(self):
        import app as arcade_app
        from security.asset_vault import pack_assets_to_vault, AssetVault

        # ZIP download works in dev mode
        status, ctype, zbytes = self._get("/api/download-zip")
        self.assertEqual(status, 200)
        self.assertIn("zip", ctype)
        with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
            names = zf.namelist()
            self.assertTrue(any(n.endswith("/app.py") for n in names))
            self.assertTrue(any(n.endswith("/web/js/game_elevator.js") for n in names))

        # Issue JMA2 key
        status, issued = self._post("/api/license/issue", {
            "licensee": "1年B組テスト",
            "plan": "school",
            "bind_first_pc": True,
            "modules": ["all"],
        })
        self.assertEqual(status, 200)
        self.assertTrue(issued["key"].startswith("JMA2."))

        # Protected mode locks game packs & ZIP until activated
        orig_prot = arcade_app.PROTECTED_MODE
        orig_guard = arcade_app.LICENSE_GUARD
        try:
            arcade_app.init_runtime(protected_override=True)
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self._get("/api/games")
            self.assertEqual(ctx.exception.code, 403)

            status, act = self._post("/api/license/activate", {"key": issued["key"]})
            self.assertEqual(status, 200)
            self.assertTrue(act["authorized"])

            status, _, _ = self._get("/api/games")
            self.assertEqual(status, 200)

            with self.assertRaises(urllib.error.HTTPError) as ctx2:
                self._get("/api/download-zip")
            self.assertEqual(ctx2.exception.code, 403)
        finally:
            arcade_app.PROTECTED_MODE = orig_prot
            arcade_app.LICENSE_GUARD = orig_guard

        # Encrypted assets.jma2 round-trip
        with tempfile.TemporaryDirectory() as vtmp:
            vpath = Path(vtmp) / "assets.jma2"
            fc, vs, _ = pack_assets_to_vault(ROOT_DIR, vpath)
            self.assertGreaterEqual(fc, 10)
            self.assertGreater(vs, 10000)
            vault = AssetVault(vpath)
            self.assertTrue(vault.loaded)
            self.assertIsNotNone(vault.get("web/index.html"))
            self.assertIsNotNone(vault.get("web/js/game_boss_rpg.js"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
