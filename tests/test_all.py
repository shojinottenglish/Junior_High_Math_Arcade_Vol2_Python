#!/usr/bin/env python3
"""
Junior High Math Arcade Vol.2.5 — End-to-End Integration & Verification Suite
Tests:
  1. All 10 games × Lv.0–Lv.3 mathematical problem integrity (400 generated problems!)
  2. Specific stage checks: graph_shooter inverse proportion, geometry_bridge construction & congruence/similarity
  3. Independent Japanese New Curriculum quartile verification (odd/even datasets)
  4. Full 22-chapter curriculum_map coverage (Grade 1: 7, Grade 2: 7, Grade 3: 8; all 10 games)
  5. Gacha catalog (24 characters) & pull mechanics
  6. Full REST API & static file serving (health v2.5.0, 10 games, packs, result, revenge, gacha, leaderboard, ZIP)
  7. Protected mode (--protected / JMA2. license gate) & encrypted assets.jma2 RAM vault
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
from collections import Counter
from fractions import Fraction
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
    "double_balance",
    "prob_treasure",
    "data_detective",
    "solid_factory",
]


def _independent_jp_quartiles(values: list[int | float]) -> tuple[Fraction, Fraction, Fraction, Fraction, Fraction]:
    """Independent reference implementation of Japan's New Curriculum quartile rules."""
    xs = sorted(Fraction(str(v)) for v in values)
    n = len(xs)

    def _med(arr: list[Fraction]) -> Fraction:
        m = len(arr)
        return arr[m // 2] if m % 2 == 1 else (arr[m // 2 - 1] + arr[m // 2]) / 2

    q2 = _med(xs)
    half = n // 2
    if n % 2 == 0:
        lower, upper = xs[:half], xs[half:]
    else:
        lower, upper = xs[:half], xs[half + 1:]
    return xs[0], _med(lower), q2, _med(upper), xs[-1]


def _fmt_frac_expected(fr: Fraction) -> str:
    if fr.denominator == 1:
        return f"${fr.numerator}$"
    if fr.numerator < 0:
        return f"$-\\frac{{{abs(fr.numerator)}}}{{{fr.denominator}}}$"
    return f"$\\frac{{{fr.numerator}}}{{{fr.denominator}}}$"


def _fmt_num_expected(fr: Fraction) -> str:
    if fr.denominator == 1:
        return str(fr.numerator)
    if fr.denominator == 2:
        a = abs(fr)
        sign = "-" if fr < 0 else ""
        return f"{sign}{a.numerator // 2}.5"
    return f"{float(fr):.4f}".rstrip("0").rstrip(".")


class TestGameProblemsAndGacha(unittest.TestCase):
    def test_games_catalog_and_mini_lessons(self):
        from arcade_engine.game_problems import get_games_catalog

        catalog = get_games_catalog()
        ids = [g["id"] for g in catalog]
        self.assertEqual(ids, ALL_GAME_IDS)
        self.assertEqual(len(catalog), 10)
        for g in catalog:
            self.assertTrue(g.get("title"), g["id"])
            self.assertTrue(g.get("global_name"), g["id"])
            self.assertIn("mini_lessons", g)
            for lv in (0, 1, 2, 3):
                ml = g["mini_lessons"].get(str(lv)) or g["mini_lessons"].get(lv)
                self.assertIsNotNone(ml, f"{g['id']} missing mini_lesson for Lv.{lv}")
                self.assertTrue(ml.get("title"))
                self.assertGreaterEqual(len(ml.get("rules") or []), 3)

    def test_curriculum_game_map_22_chapters(self):
        from arcade_engine.game_problems import get_curriculum_game_map

        cmap = get_curriculum_game_map()
        self.assertEqual(len(cmap), 3)
        expected_counts = {1: 7, 2: 7, 3: 8}
        total_chapters = 0
        used_games: set[str] = set()
        for block in cmap:
            grade = block["grade"]
            self.assertIn(grade, expected_counts)
            chapters = block["chapters"]
            self.assertEqual(len(chapters), expected_counts[grade], f"Grade {grade} chapter count mismatch")
            total_chapters += len(chapters)
            for idx, ch in enumerate(chapters, start=1):
                self.assertEqual(ch["chapter_num"], idx)
                self.assertTrue(ch.get("title"))
                self.assertIn(ch["game_id"], ALL_GAME_IDS)
                self.assertIn(ch["level"], (0, 1, 2, 3))
                self.assertTrue(ch.get("tag"))
                used_games.add(ch["game_id"])
        self.assertEqual(total_chapters, 22)
        self.assertEqual(used_games, set(ALL_GAME_IDS), "All 10 games must be covered in the 22-chapter map")

    def test_new_stages_inverse_and_geometry_appear(self):
        from arcade_engine.game_problems import generate_game_pack

        # Graph shooter Lv.1 must produce both proportion and inverse problems
        pack_g1 = generate_game_pack("graph_shooter", level=1, count=30, seed=42)
        ftypes = {p["func_type"] for p in pack_g1}
        self.assertIn("inverse", ftypes)
        self.assertIn("proportion", ftypes)
        for p in pack_g1:
            if p["func_type"] == "inverse":
                self.assertIn(p["target_a"], [-6, -4, -3, -2, 2, 3, 4, 6])
                self.assertEqual(p["target_b"], 0)
                self.assertEqual(p["b_options"], [0])
                self.assertIn(p["target_a"], p["a_options"])
                self.assertIn(len(p["targets"]), (2, 3))
                for tx, ty in p["targets"]:
                    self.assertNotEqual(tx, 0)
                    self.assertEqual(tx * ty, p["target_a"])
                    self.assertTrue(-6 <= tx <= 6 and -6 <= ty <= 6)

        # Geometry bridge Lv.1/Lv.2 must include construction; Lv.2/Lv.3 must include congruence_similarity
        pack_geo1 = generate_game_pack("geometry_bridge", level=1, count=30, seed=42)
        pack_geo2 = generate_game_pack("geometry_bridge", level=2, count=30, seed=42)
        pack_geo3 = generate_game_pack("geometry_bridge", level=3, count=30, seed=42)
        self.assertIn("construction", {p["diagram_type"] for p in pack_geo1})
        self.assertIn("construction", {p["diagram_type"] for p in pack_geo2})
        self.assertIn("congruence_similarity", {p["diagram_type"] for p in pack_geo2})
        self.assertIn("congruence_similarity", {p["diagram_type"] for p in pack_geo3})

        for p in pack_geo1 + pack_geo2 + pack_geo3:
            if p["diagram_type"] == "construction":
                self.assertIn(p["diagram_params"]["kind"], ("perp_bisector", "angle_bisector", "perp_from_point"))
                self.assertTrue(p["diagram_params"].get("label"))
            elif p["diagram_type"] == "congruence_similarity":
                self.assertIn(p["diagram_params"]["mode"], ("congruence", "right_congruence", "similarity"))
                self.assertIn(
                    p["diagram_params"]["condition_code"],
                    ("SSS", "SAS", "ASA", "RHS", "RHA", "AA", "SIM_SAS", "SIM_SSS"),
                )
                self.assertIsInstance(p["diagram_params"]["marks"], dict)

    def test_all_10_games_all_levels_400_problems_math_integrity(self):
        from arcade_engine.game_problems import generate_game_pack

        checked = 0
        for gid in ALL_GAME_IDS:
            for lv in (0, 1, 2, 3):
                pack = generate_game_pack(gid, level=lv, count=10, seed=100 + lv)
                probs = pack if isinstance(pack, list) else pack["problems"]
                self.assertEqual(len(probs), 10, f"{gid} lv={lv}")
                for p in probs:
                    checked += 1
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
                        elif ftype == "inverse":
                            self.assertEqual(b, 0)
                            self.assertEqual(p["b_options"], [0])
                        self.assertGreaterEqual(len(p["targets"]), 2)
                        for tx, ty in p["targets"]:
                            self.assertGreaterEqual(tx, -6)
                            self.assertLessEqual(tx, 6)
                            self.assertGreaterEqual(ty, -6)
                            self.assertLessEqual(ty, 6)
                            if ftype == "quadratic":
                                self.assertAlmostEqual(ty, a * tx * tx, places=6)
                            elif ftype == "inverse":
                                self.assertNotEqual(tx, 0)
                                self.assertEqual(tx * ty, a)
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

                    elif gid in ("geometry_bridge", "boss_rpg"):
                        self.assertEqual(len(set(p["choices"])), 4)
                        idx = p["answer_index"]
                        self.assertIn(idx, (0, 1, 2, 3))
                        self.assertEqual(p["choices"][idx], p["expected"])

                    elif gid == "double_balance":
                        eq1 = p["eq1"]
                        eq2 = p["eq2"]
                        sx, sy = p["sol_x"], p["sol_y"]
                        self.assertEqual(eq1["a"] * sx + eq1["b"] * sy, eq1["c"], f"eq1 mismatch: {p}")
                        self.assertEqual(eq2["a"] * sx + eq2["b"] * sy, eq2["c"], f"eq2 mismatch: {p}")
                        det = eq1["a"] * eq2["b"] - eq2["a"] * eq1["b"]
                        self.assertNotEqual(det, 0, f"Singular system: {p}")
                        es = p["elim_step"]
                        self.assertIn(es["result_var"], ("x", "y"))
                        self.assertNotEqual(es["result_coef"], 0)
                        self.assertEqual(es["result_coef"] * es["result_val"], es["result_rhs"])
                        self.assertEqual(es["result_val"], sx if es["result_var"] == "x" else sy)
                        self.assertEqual(len(set(p["choices"])), 4)
                        idx = p["answer_index"]
                        self.assertIn(idx, (0, 1, 2, 3))
                        self.assertEqual(p["choices"][idx], p["expected"])

                    elif gid == "prob_treasure":
                        self.assertEqual(len(set(p["choices"])), 4)
                        idx = p["answer_index"]
                        self.assertIn(idx, (0, 1, 2, 3))
                        self.assertEqual(p["choices"][idx], p["expected"])
                        sub = p["submode"]
                        vp = p["visual_params"]
                        if sub == "dice":
                            self.assertIn(vp["num_dice"], (1, 2))
                            self.assertEqual(vp["total"], 6 if vp["num_dice"] == 1 else 36)
                            self.assertEqual(len(vp["highlight_cells"]), vp["favorable"])
                            fr = Fraction(vp["favorable"], vp["total"])
                            self.assertEqual(p["expected"], _fmt_frac_expected(fr))
                        elif sub == "marble":
                            tot_b = vp["red"] + vp["blue"] + vp["yellow"]
                            c_cnt = vp[vp["target_color"]]
                            if vp["draw_count"] == 1:
                                fr = Fraction(c_cnt, tot_b)
                            else:
                                fr = Fraction(c_cnt * (c_cnt - 1) // 2, tot_b * (tot_b - 1) // 2)
                            self.assertEqual(p["expected"], _fmt_frac_expected(fr))
                        elif sub == "coin":
                            self.assertIn(vp["flips"], (2, 3))
                            self.assertEqual(vp["total"], 2 ** vp["flips"])
                            fr = Fraction(vp["favorable"], vp["total"])
                            self.assertEqual(p["expected"], _fmt_frac_expected(fr))
                        elif sub == "sampling":
                            tt = vp["tagged_total"]
                            cg = vp["caught"]
                            tc = vp["tagged_in_caught"]
                            ep = vp["estimated_pop"]
                            self.assertGreater(tc, 0)
                            self.assertEqual((tt * cg) % tc, 0, f"Non-integer sampling: {p}")
                            self.assertEqual((tt * cg) // tc, ep)
                            self.assertIn(f"${ep}$", p["expected"])
                        else:
                            self.fail(f"Unknown prob_treasure submode: {sub}")

                    elif gid == "data_detective":
                        self.assertEqual(len(set(p["choices"])), 4)
                        idx = p["answer_index"]
                        self.assertIn(idx, (0, 1, 2, 3))
                        self.assertEqual(p["choices"][idx], p["expected"])
                        self.assertTrue(p.get("case_title"))
                        sub = p["submode"]
                        vp = p["visual_params"]
                        if sub == "averages":
                            vals = vp["values"]
                            ask = vp["ask"]
                            unit = vp["unit"]
                            xs = sorted(vals)
                            if ask == "mean":
                                self.assertEqual(sum(xs) % len(xs), 0)
                                ans = sum(xs) // len(xs)
                            elif ask == "median":
                                ans = xs[len(xs) // 2]
                            elif ask == "range":
                                ans = xs[-1] - xs[0]
                            elif ask == "mode":
                                top2 = Counter(xs).most_common(2)
                                self.assertGreater(top2[0][1], top2[1][1])
                                ans = top2[0][0]
                            else:
                                self.fail(f"Unknown averages ask: {ask}")
                            self.assertEqual(p["expected"], f"${ans}${unit}")
                        elif sub == "histogram":
                            bins = vp["bins"]
                            total = vp["total"]
                            self.assertEqual(sum(b["count"] for b in bins), total)
                            tbin = bins[vp["ask_bin_idx"]]
                            if vp["ask"] == "freq":
                                self.assertEqual(p["expected"], f"${tbin['count']}$人")
                            elif vp["ask"] == "rel_freq":
                                rf = Fraction(tbin["count"], total)
                                self.assertEqual(p["expected"], f"${float(rf):.2f}$")
                            elif vp["ask"] == "mode_class":
                                max_c = max(b["count"] for b in bins)
                                self.assertEqual(tbin["count"], max_c)
                                self.assertEqual(p["expected"], tbin["label"])
                            else:
                                self.fail(f"Unknown histogram ask: {vp['ask']}")
                        elif sub == "boxplot":
                            min_f, q1_f, q2_f, q3_f, max_f = _independent_jp_quartiles(vp["values"])
                            self.assertEqual(Fraction(str(vp["min_v"])), min_f)
                            self.assertEqual(Fraction(str(vp["q1"])), q1_f)
                            self.assertEqual(Fraction(str(vp["q2"])), q2_f)
                            self.assertEqual(Fraction(str(vp["q3"])), q3_f)
                            self.assertEqual(Fraction(str(vp["max_v"])), max_f)
                            ask_map = {
                                "q1": q1_f,
                                "q2": q2_f,
                                "q3": q3_f,
                                "iqr": q3_f - q1_f,
                                "range": max_f - min_f,
                                "max": max_f,
                            }
                            ans_f = ask_map[vp["ask"]]
                            self.assertEqual(p["expected"], f"${_fmt_num_expected(ans_f)}${vp['unit']}")
                        else:
                            self.fail(f"Unknown data_detective submode: {sub}")

                    elif gid == "solid_factory":
                        self.assertEqual(len(set(p["choices"])), 4)
                        idx = p["answer_index"]
                        self.assertIn(idx, (0, 1, 2, 3))
                        self.assertEqual(p["choices"][idx], p["expected"])
                        sub = p["submode"]
                        vp = p["visual_params"]
                        if sub == "prism":
                            w, d, h = vp["base_w"], vp["base_d"], vp["height"]
                            if vp["ask"] == "volume":
                                self.assertEqual(p["expected"], f"${w * d * h}\\text{{ cm}}^3$")
                            else:
                                self.assertEqual(p["expected"], f"${2 * (w*d + d*h + h*w)}\\text{{ cm}}^2$")
                        elif sub == "cylinder":
                            r, h = vp["radius"], vp["height"]
                            if vp["ask"] == "volume":
                                self.assertEqual(p["expected"], f"${r * r * h}\\pi\\text{{ cm}}^3$")
                            else:
                                self.assertEqual(p["expected"], f"${2 * r * r + 2 * r * h}\\pi\\text{{ cm}}^2$")
                        elif sub == "pyramid":
                            s, h = vp["base_side"], vp["height"]
                            self.assertEqual((s * s * h) % 3, 0)
                            self.assertEqual(p["expected"], f"${(s * s * h) // 3}\\text{{ cm}}^3$")
                        elif sub == "cone":
                            r, h, sl = vp["radius"], vp["height"], vp["slant"]
                            self.assertEqual(r * r + h * h, sl * sl)
                            self.assertEqual((r * r * h) % 3, 0)
                            if vp["ask"] == "volume":
                                self.assertEqual(p["expected"], f"${(r * r * h) // 3}\\pi\\text{{ cm}}^3$")
                            elif vp["ask"] == "lateral":
                                self.assertEqual(p["expected"], f"${r * sl}\\pi\\text{{ cm}}^2$")
                            else:
                                self.assertEqual(p["expected"], f"${r * r + r * sl}\\pi\\text{{ cm}}^2$")
                        elif sub == "sphere":
                            r = vp["radius"]
                            if vp["ask"] == "surface":
                                self.assertEqual(p["expected"], f"${4 * r * r}\\pi\\text{{ cm}}^2$")
                            else:
                                self.assertEqual(r % 3, 0)
                                self.assertEqual(p["expected"], f"${(4 * r * r * r) // 3}\\pi\\text{{ cm}}^3$")
                        elif sub == "sim_ratio":
                            m, n, sv = vp["m"], vp["n"], vp["small_val"]
                            if vp["ask"] == "area_ratio":
                                self.assertEqual(p["expected"], f"${m * m} : {n * n}$")
                            elif vp["ask"] == "vol_ratio":
                                self.assertEqual(p["expected"], f"${m ** 3} : {n ** 3}$")
                            elif vp["ask"] == "area_val":
                                self.assertEqual((sv * n * n) % (m * m), 0)
                                self.assertEqual(p["expected"], f"${(sv * n * n) // (m * m)}\\text{{ cm}}^2$")
                            else:
                                self.assertEqual((sv * (n ** 3)) % (m ** 3), 0)
                                self.assertEqual(p["expected"], f"${(sv * (n ** 3)) // (m ** 3)}\\text{{ cm}}^3$")
                        else:
                            self.fail(f"Unknown solid_factory submode: {sub}")

        self.assertEqual(checked, 400)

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
        # Also verify new 4 game JS modules if present in web/js/
        for optional_js in (
            "game_double_balance.js",
            "game_prob_treasure.js",
            "game_data_detective.js",
            "game_solid_factory.js",
        ):
            if (ROOT_DIR / "web" / "js" / optional_js).exists():
                assets.append(f"/js/{optional_js}")

        for a in assets:
            status, _, body = self._get(a)
            self.assertEqual(status, 200, a)
            self.assertGreater(len(body), 100, a)

    def test_health_games_curriculum_and_10_packs(self):
        status, _, body = self._get("/api/health")
        self.assertEqual(status, 200)
        h = json.loads(body)
        self.assertTrue(h["ok"])
        self.assertEqual(h["version"], "2.5.0")
        self.assertEqual(h["edition"], "arcade_vol2")
        self.assertEqual(h["games_count"], 10)
        self.assertEqual(h["gacha_count"], 24)

        status, _, body = self._get("/api/games")
        self.assertEqual(status, 200)
        gdata = json.loads(body)
        self.assertEqual(len(gdata["games"]), 10)
        self.assertIn("curriculum_map", gdata)
        self.assertEqual(sum(len(g["chapters"]) for g in gdata["curriculum_map"]), 22)

        for gid in ALL_GAME_IDS:
            status, _, body = self._get(f"/api/game/pack?game_id={gid}&level=1&count=5")
            self.assertEqual(status, 200, gid)
            pk = json.loads(body)
            self.assertTrue(pk["ok"])
            self.assertEqual(len(pk["problems"]), 5)
            self.assertIn("mini_lesson", pk)

    def test_result_revenge_gacha_and_leaderboard_flow(self):
        # Record a strong result on a classic game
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

        # Also record results on all 4 new games to verify progress, leaderboard, and revenge bank recognition
        for new_gid in ("double_balance", "prob_treasure", "data_detective", "solid_factory"):
            st2, res2 = self._post("/api/progress/result", {
                "game_id": new_gid,
                "level": 2,
                "mode": "challenge",
                "score": 1300,
                "max_combo": 5,
                "correct_count": 8,
                "total_count": 10,
                "mistakes": [],
            })
            self.assertEqual(st2, 200, new_gid)
            self.assertTrue(res2["ok"], new_gid)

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

        # Leaderboard check (all 10 game keys present in by_game)
        status, _, body = self._get("/api/leaderboard")
        self.assertEqual(status, 200)
        lb = json.loads(body)
        self.assertTrue(lb["ok"])
        self.assertEqual(set(lb["by_game"].keys()), set(ALL_GAME_IDS))
        self.assertGreaterEqual(len(lb["by_game"]["double_balance"]), 1)

        # Filter leaderboard by a new game
        status, _, body = self._get("/api/leaderboard?game_id=solid_factory")
        self.assertEqual(status, 200)
        lb_sf = json.loads(body)
        self.assertEqual(lb_sf["game_id"], "solid_factory")
        self.assertGreaterEqual(len(lb_sf["entries"]), 1)

    def test_security_jma2_and_zip(self):
        import app as arcade_app
        from security.asset_vault import AssetVault, pack_assets_to_vault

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
