"""
中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2)
全6大ゲーム × 難易度 Lv.0〜Lv.3 問題自動生成エンジン＆30秒直感ミニ講義カタログ
================================================================================
・Python標準ライブラリのみ（fractions.Fraction / math.gcd / random）で厳密逆算
・計算ミスゼロ・重複選択肢ゼロ・Lv.0（小学校やりなおし基礎）〜Lv.3（中3入試基礎）対応
"""
from __future__ import annotations

import copy
import math
import random
import uuid
from fractions import Fraction
from typing import Any

# ---------------------------------------------------------------------------
# Constants & Level Definitions
# ---------------------------------------------------------------------------

GAME_IDS = (
    "elevator",
    "balance",
    "graph_shooter",
    "algebra_drop",
    "geometry_bridge",
    "boss_rpg",
)

LEVEL_META = [
    {"level": 0, "label": "Lv.0 やりなおし基礎", "badge": "超やさしい", "summary": "小学校の計算・分数・小数・直感ルールから安心スタート！"},
    {"level": 1, "label": "Lv.1 中1基礎", "badge": "中1", "summary": "正負の数・文字式・一次方程式・比例・おうぎ形の基本"},
    {"level": 2, "label": "Lv.2 中2基礎", "badge": "中2", "summary": "多項式・連立方程式・一次関数・平行線と角・確率の基本"},
    {"level": 3, "label": "Lv.3 中3・入試基礎", "badge": "中3・入試", "summary": "因数分解・平方根・二次方程式・放物線・円周角・三平方の定理"},
]

# ---------------------------------------------------------------------------
# Formatting & Exact Math Helpers
# ---------------------------------------------------------------------------


def _uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def _fmt_signed_num(n: int) -> str:
    return f"({n})" if n < 0 else str(n)


def _fmt_frac_raw(fr: Fraction) -> str:
    if fr.denominator == 1:
        return str(fr.numerator)
    if fr.numerator < 0:
        return f"-\\frac{{{abs(fr.numerator)}}}{{{fr.denominator}}}"
    return f"\\frac{{{fr.numerator}}}{{{fr.denominator}}}"


def _fmt_frac(fr: Fraction) -> str:
    return f"${_fmt_frac_raw(fr)}$"


def _fmt_decimal_from_tenths(tenths: int) -> str:
    if tenths % 10 == 0:
        return str(tenths // 10)
    sign = "-" if tenths < 0 else ""
    a = abs(tenths)
    return f"{sign}{a // 10}.{a % 10}"


def _fmt_decimal_from_hundredths(hundredths: int) -> str:
    if hundredths % 100 == 0:
        return str(hundredths // 100)
    sign = "-" if hundredths < 0 else ""
    a = abs(hundredths)
    if a % 10 == 0:
        return f"{sign}{a // 100}.{(a // 10) % 10}"
    return f"{sign}{a // 100}.{a % 100:02d}"


def _simplify_sqrt(n: int) -> tuple[int, int]:
    """Return (outer, inner) where outer^2 * inner == n and inner is square-free."""
    if n <= 0:
        raise ValueError("n must be positive")
    outer = 1
    inner = n
    d = 2
    while d * d <= inner:
        while inner % (d * d) == 0:
            outer *= d
            inner //= (d * d)
        d += 1
    return outer, inner


def _fmt_sqrt_raw(outer: int, inner: int) -> str:
    if outer == 0:
        return "0"
    if inner == 1:
        return str(outer)
    if outer == 1:
        return f"\\sqrt{{{inner}}}"
    if outer == -1:
        return f"-\\sqrt{{{inner}}}"
    return f"{outer}\\sqrt{{{inner}}}"


def _fmt_linear_side(coef_x: int, const: int) -> str:
    parts: list[str] = []
    if coef_x != 0:
        if coef_x == 1:
            parts.append("x")
        elif coef_x == -1:
            parts.append("-x")
        else:
            parts.append(f"{coef_x}x")
    if const != 0:
        if not parts:
            parts.append(str(const))
        elif const > 0:
            parts.append(f"+ {const}")
        else:
            parts.append(f"- {abs(const)}")
    return " ".join(parts) if parts else "0"


def _fmt_poly_xyc_raw(cx: int, cy: int, cc: int) -> str:
    parts: list[str] = []
    for coef, sym in ((cx, "x"), (cy, "y"), (cc, "")):
        if coef == 0:
            continue
        if not parts:
            if sym:
                if coef == 1:
                    parts.append(sym)
                elif coef == -1:
                    parts.append(f"-{sym}")
                else:
                    parts.append(f"{coef}{sym}")
            else:
                parts.append(str(coef))
        else:
            sign = "+" if coef > 0 else "-"
            ac = abs(coef)
            if sym:
                term = sym if ac == 1 else f"{ac}{sym}"
            else:
                term = str(ac)
            parts.append(f"{sign} {term}")
    return " ".join(parts) if parts else "0"


def _fmt_poly_xyc(cx: int, cy: int, cc: int) -> str:
    return f"${_fmt_poly_xyc_raw(cx, cy, cc)}$"


def _fmt_quadratic_monic_raw(b: int, c: int) -> str:
    parts = ["x^2"]
    if b != 0:
        if b == 1:
            parts.append("+ x")
        elif b == -1:
            parts.append("- x")
        elif b > 0:
            parts.append(f"+ {b}x")
        else:
            parts.append(f"- {abs(b)}x")
    if c != 0:
        if c > 0:
            parts.append(f"+ {c}")
        else:
            parts.append(f"- {abs(c)}")
    return " ".join(parts)


def _fmt_factor_pair(p: int, q: int) -> str:
    a, b = sorted((p, q))

    def _f(v: int) -> str:
        if v > 0:
            return f"(x + {v})"
        if v < 0:
            return f"(x - {abs(v)})"
        return "x"

    if a == b:
        return f"${_f(a)}^2$"
    return f"${_f(a)}{_f(b)}$"


def _fmt_coeff_a(a: int | float) -> str:
    fr = Fraction(str(a))
    if fr == 1:
        return ""
    if fr == -1:
        return "-"
    return _fmt_frac_raw(fr)


def _fmt_graph_equation(func_type: str, a: int | float, b: int) -> str:
    ca = _fmt_coeff_a(a)
    if func_type == "quadratic":
        return f"$y = {ca}x^2$"
    if func_type == "proportion" or b == 0:
        return f"$y = {ca}x$"
    if b > 0:
        return f"$y = {ca}x + {b}$"
    return f"$y = {ca}x - {abs(b)}$"


def _fmt_pi_term(fr: Fraction) -> str:
    if fr == 0:
        return "$0$"
    if fr == 1:
        return "$\\pi$"
    if fr == -1:
        return "$-\\pi$"
    if fr.denominator == 1:
        return f"${fr.numerator}\\pi$"
    return f"${_fmt_frac_raw(fr)}\\pi$"


def _build_unique_int_choices(
    correct: int,
    candidates: list[int],
    low: int,
    high: int,
    rng: random.Random,
) -> list[int]:
    vals: list[int] = [correct]
    seen = {correct}
    for c in candidates:
        if low <= c <= high and c not in seen:
            seen.add(c)
            vals.append(c)
        if len(vals) == 4:
            break
    offset = 1
    while len(vals) < 4:
        for delta in (offset, -offset):
            cand = correct + delta
            if low <= cand <= high and cand not in seen:
                seen.add(cand)
                vals.append(cand)
                if len(vals) == 4:
                    break
        offset += 1
        if offset > (high - low) + 10:
            break
    rng.shuffle(vals)
    return vals


def _build_unique_str_choices(
    correct: str,
    distractors: list[str],
    rng: random.Random,
    fallback_fn=None,
) -> tuple[list[str], int]:
    vals: list[str] = [correct]
    seen = {correct}
    for d in distractors:
        if d and d not in seen:
            seen.add(d)
            vals.append(d)
        if len(vals) == 4:
            break
    step = 1
    while len(vals) < 4:
        cand = fallback_fn(step) if fallback_fn else f"${step}$"
        if cand and cand not in seen:
            seen.add(cand)
            vals.append(cand)
        step += 1
    rng.shuffle(vals)
    return vals, vals.index(correct)


# ---------------------------------------------------------------------------
# Games Catalog & 30-Second Intuitive Mini-Lessons (All 6 Games x Lv.0-Lv.3)
# ---------------------------------------------------------------------------

GAMES_CATALOG: list[dict[str, Any]] = [
    {
        "id": "elevator",
        "title": "プラス・マイナスエレベーター",
        "short_title": "エレベーター",
        "domain": "正負の数・絶対値・加減乗除",
        "global_name": "MathGameElevator",
        "icon": "🛗",
        "color": "#0ea5e9",
        "accent": "#38bdf8",
        "tagline": "ビルの地上階と地下階を移動して正負の数を体感！",
        "description": "エレベーターで階を上下移動しながら、正負の数のたし算・ひき算・かけ算を直感的にマスターしよう！",
        "controls": "到着する階ボタンをクリック（または数字キー）でエレベーターを動かそう！",
        "levels": LEVEL_META,
        "mini_lessons": {
            "0": {
                "title": "30秒直感ミニ講義：エレベーターで0階より下を知ろう！",
                "rules": [
                    "プラス（＋）は「上の階へあがる」、マイナス（－）は「下の階へおりる」合図！",
                    "0階（地上入口）より下は、地下1階＝ -1、地下2階＝ -2 になるよ。",
                    "例：2階から5階おりると、0階を通りすぎて地下3階（-3）に到着！",
                ],
                "example": {
                    "question": "$2 - 5$",
                    "steps": ["2階から2つおりると0階", "あと3つおりるから地下3階（$-3$）"],
                    "answer": "$-3$",
                },
                "tip": "まずは0階まで何階分あるか考えるとカンタン！",
            },
            "1": {
                "title": "30秒直感ミニ講義：かっこ付き正負のたし算・ひき算",
                "rules": [
                    "「＋（－数字）」は、そのまま下にさがる（ひき算）と同じ！",
                    "「－（－数字）」は、マイナスが2回でひっくり返って「＋（上にあがる）」になる！",
                    "スタートが地下階（マイナス）でも、上に行けば0に近づくよ。",
                ],
                "example": {
                    "question": "$-3 - (-5)$",
                    "steps": ["「$-(-5)$」は「$+ 5$」に変身！", "$-3 + 5 = 2$（地下3階から5階あがって2階）"],
                    "answer": "$2$",
                },
                "tip": "『－（－）』を見たらすかさず『＋』に書きかえよう！",
            },
            "2": {
                "title": "30秒直感ミニ講義：符号のルール（かけ算・わり算＆連続移動）",
                "rules": [
                    "同符号どうし（＋×＋、－×－）はプラス！異符号どうし（＋×－、－×＋）はマイナス！",
                    "わり算もかけ算とまったく同じ符号ルールでOK。",
                    "2ステップ移動は、左から順番に1回ずつエレベーターを動かせば確実！",
                ],
                "example": {
                    "question": "$(-3) \\times (-2)$",
                    "steps": ["マイナス × マイナス → 符号はプラス！", "$3 \\times 2 = 6$ なので答えは $6$"],
                    "answer": "$6$",
                },
                "tip": "計算する前に『まず答えの符号が＋か－か』を決めるとミスゼロ！",
            },
            "3": {
                "title": "30秒直感ミニ講義：累乗・四則混合エレベーター",
                "rules": [
                    "かけ算・わり算は、たし算・ひき算より先に計算するよ。",
                    "$(-2)^2 = (-2) \\times (-2) = +4$（かっこの外に2乗ならマイナスも2回かける！）",
                    "$-2^2 = -(2 \\times 2) = -4$（かっこがなければ2だけ2乗してマイナスは残る！）",
                ],
                "example": {
                    "question": "$3 + (-2) \\times 4$",
                    "steps": ["かけ算を先に計算：$(-2) \\times 4 = -8$", "つぎにたし算：$3 + (-8) = -5$"],
                    "answer": "$-5$",
                },
                "tip": "計算の順番は『累乗 → かけわり → たしひき』の3ステップ！",
            },
        },
    },
    {
        "id": "balance",
        "title": "バランス天秤マジック",
        "short_title": "天秤マジック",
        "domain": "一次方程式・移項・係数割り",
        "global_name": "MathGameBalance",
        "icon": "⚖️",
        "color": "#8b5cf6",
        "accent": "#a78bfa",
        "tagline": "左右の皿をつり合わせたまま『x = ？』の正体をあばけ！",
        "description": "天秤の左右に同じ操作をして、おもりを取り除いたり割ったりしながら一次方程式を直感的に解こう！",
        "controls": "ガイド操作ボタンで天秤を操作して、左皿を『x だけ』にしよう！（クイック回答もOK）",
        "levels": LEVEL_META,
        "mini_lessons": {
            "0": {
                "title": "30秒直感ミニ講義：天秤の基本（1ステップ方程式）",
                "rules": [
                    "＝（イコール）は『左の皿と右の皿の重さがぴったり同じ』という意味！",
                    "左に「＋3」がじゃまなら、両方の皿から「3をひく」とバランスを保ったまま消せるよ。",
                    "左が「$2x$」なら、両方の皿を「2でわる」と $x$ 1個分の重さがわかる！",
                ],
                "example": {
                    "question": "$x + 4 = 11$",
                    "steps": ["両辺から4をひく：$x + 4 - 4 = 11 - 4$", "$x = 7$"],
                    "answer": "$x = 7$",
                },
                "tip": "左を『xだけ』にするために、じゃまな数を反対の計算で消そう！",
            },
            "1": {
                "title": "30秒直感ミニ講義：2ステップ方程式（移項 → わり算）",
                "rules": [
                    "ステップ1：数字だけの項を右の皿へ移す（符号が＋と－でひっくり返る＝移項）！",
                    "ステップ2：最後に $x$ の前の数（係数）で両辺をわる！",
                    "答えが出たら元の式の $x$ に入れて、左＝右になるか確かめると完璧！",
                ],
                "example": {
                    "question": "$2x + 3 = 11$",
                    "steps": ["両辺から3をひく：$2x = 8$", "両辺を2でわる：$x = 4$"],
                    "answer": "$x = 4$",
                },
                "tip": "順番は『たしひき（移項）が先、わり算が最後』！",
            },
            "2": {
                "title": "30秒直感ミニ講義：両辺に x がある方程式",
                "rules": [
                    "$x$ のついた項はぜんぶ左辺へ、数字だけの項はぜんぶ右辺へ集めよう！",
                    "＝をまたいで引っ越す（移項する）ときは、必ず符号を逆（＋⇔－）にするよ。",
                    "整理して $ax = b$ の形になったら、両辺を $a$ でわってフィニッシュ！",
                ],
                "example": {
                    "question": "$5x - 4 = 2x + 8$",
                    "steps": ["$2x$ を左へ、$-4$ を右へ移項：$5x - 2x = 8 + 4$", "$3x = 12$ → 両辺を3でわって $x = 4$"],
                    "answer": "$x = 4$",
                },
                "tip": "『文字は左、数字は右』が方程式のゴールデンルール！",
            },
            "3": {
                "title": "30秒直感ミニ講義：負の係数＆マイナス解の方程式",
                "rules": [
                    "整理したあと $-2x = 10$ のように $x$ の前がマイナスになってもあわてない！",
                    "両辺をそのままマイナスごと（$-2$ で）われば、符号が反転して $x = -5$ になるよ。",
                    "負の数の移項とわり算の符号チェックが高校入試の計算力アップのカギ！",
                ],
                "example": {
                    "question": "$x + 7 = 3x - 5$",
                    "steps": ["両辺から $3x$ と $7$ を移項：$-2x = -12$", "両辺を $-2$ でわる：$x = 6$"],
                    "answer": "$x = 6$",
                },
                "tip": "両辺をマイナスでわるときは『マイナス÷マイナス＝プラス』に注意！",
            },
        },
    },
    {
        "id": "graph_shooter",
        "title": "グラフ・レーザーシューター",
        "short_title": "グラフレーザー",
        "domain": "座標・比例・一次関数・放物線 y=ax²",
        "global_name": "MathGameGraphShooter",
        "icon": "🎯",
        "color": "#f43f5e",
        "accent": "#fb7185",
        "tagline": "傾き a と切片 b を合わせてターゲットをレーザー撃ち抜き！",
        "description": "座標平面に光るターゲット星をすべて貫く直線・放物線の式を見つけて、レーザーを発射しよう！",
        "controls": "ダイヤルで a（傾き/開き）と b（切片）を調整して、発射ボタンでターゲットを一掃！",
        "levels": LEVEL_META,
        "mini_lessons": {
            "0": {
                "title": "30秒直感ミニ講義：比例 $y = ax$ のレーザー照準",
                "rules": [
                    "比例 $y = ax$ のグラフは、必ずど真ん中の原点 $(0, 0)$ を通るまっすぐな直線！",
                    "$a$ は『右に1すすんだとき、上にいくつ上がるか』を表す傾きだよ。",
                    "ターゲットの座標 $(x, y)$ を $a = y \\div x$ にあてはめるだけで一発命中！",
                ],
                "example": {
                    "question": "$(2, 4)$ を通る比例 $y = ax$",
                    "steps": ["右に2で上に4 → 右に1で上に2", "$a = 4 \\div 2 = 2$ だから $y = 2x$"],
                    "answer": "$y = 2x$",
                },
                "tip": "原点 $(0, 0)$ からターゲットまで『右にいくつ、上にいくつ』を数えよう！",
            },
            "1": {
                "title": "30秒直感ミニ講義：マイナス＆分数の傾きマスター",
                "rules": [
                    "$a$ がプラスなら「右上がり」、$a$ がマイナスなら「右下がり」のレーザーになるよ！",
                    "$a = \\frac{1}{2}$ (0.5) は「右に2すすんで上に1あがる」ゆるやかな坂道！",
                    "どんなターゲットでも $a = \\frac{y}{x}$ で確実に傾きが求まるよ。",
                ],
                "example": {
                    "question": "$(2, -4)$ を通る比例 $y = ax$",
                    "steps": ["右下がりなので $a$ はマイナス！", "$a = -4 \\div 2 = -2$ → $y = -2x$"],
                    "answer": "$y = -2x$",
                },
                "tip": "右上がりはプラス、右下がりはマイナス！まず向きを見よう！",
            },
            "2": {
                "title": "30秒直感ミニ講義：一次関数 $y = ax + b$ の2ステップ照準",
                "rules": [
                    "まず $y$ 軸（たての真ん中の線）と交わる高さが「切片 $b$」だよ！",
                    "つぎに、ある点から次の点へ『右にいくつ、上下にいくつ』動くかで傾き $a = \\frac{y\\text{の増加量}}{x\\text{の増加量}}$ を決める！",
                    "切片 $b$ で上下スライド、傾き $a$ で角度を回すイメージで狙おう！",
                ],
                "example": {
                    "question": "$(0, 1)$ と $(2, 5)$ を通る直線",
                    "steps": ["$y$ 軸と $(0, 1)$ で交わるから $b = 1$", "右に2で上に4あがるから $a = 4 \\div 2 = 2$ → $y = 2x + 1$"],
                    "answer": "$y = 2x + 1$",
                },
                "tip": "先に $b$（y軸の高さ）を合わせてから、$a$（傾き）を回すと超カンタン！",
            },
            "3": {
                "title": "30秒直感ミニ講義：放物線 $y = ax^2$ レーザー＆入試一次関数",
                "rules": [
                    "放物線 $y = ax^2$ は原点 $(0, 0)$ を頂点とする左右対称のU字カーブ！",
                    "$a > 0$ なら上に開くU字、$a < 0$ なら下に開く山なりになるよ。",
                    "通る点 $(x, y)$ を見つけたら $a = \\frac{y}{x^2}$ で一発決定！（例：$(2, 2)$ なら $a = 2/4 = 0.5$）",
                ],
                "example": {
                    "question": "$(-2, 4)$ と $(2, 4)$ を通る放物線 $y = ax^2$",
                    "steps": ["上に開くから $a > 0$", "$x = 2, y = 4$ を代入：$4 = a \\times 2^2 = 4a$ → $a = 1$"],
                    "answer": "$y = x^2$",
                },
                "tip": "$x = 1$ のときの $y$ の値がそのまま $a$ になるよ！",
            },
        },
    },
    {
        "id": "algebra_drop",
        "title": "どうるいこう・ブロック合体＆因数分解",
        "short_title": "ブロック合体",
        "domain": "文字式・同類項・展開・因数分解",
        "global_name": "MathGameAlgebraDrop",
        "icon": "🧩",
        "color": "#10b981",
        "accent": "#34d399",
        "tagline": "同じ文字ブロックをレーンに仕分け合体！Lv.3は因数分解ペア探し！",
        "description": "落ちてくる文字式ブロックを『xレーン』『yレーン』『数字レーン』に仕分けて合体！Lv.3では因数分解のペアを探し出そう！",
        "controls": "Lv.0〜2はブロックを正しいレーンに仕分けて合体！Lv.3は足してb・掛けてcになる2つの数字をタップ！",
        "levels": LEVEL_META,
        "mini_lessons": {
            "0": {
                "title": "30秒直感ミニ講義：同じなかま（同類項）を合体しよう！",
                "rules": [
                    "「$2x$」と「$3x$」みたいに同じ文字がついたものは、前の数字（係数）をたして合体できるよ！",
                    "文字がついた「$x$」と、数字だけの「$4$」は別チームだから混ぜずに並べて書くよ。",
                    "リンゴ2個＋リンゴ3個＝リンゴ5個（$5x$）と同じ感覚でOK！",
                ],
                "example": {
                    "question": "$2x + 3 + 4x$",
                    "steps": ["$x$ チームを合体：$2x + 4x = 6x$", "数字チームの $+3$ はそのまま → $6x + 3$"],
                    "answer": "$6x + 3$",
                },
                "tip": "『$x$ は $x$ どうし、数字は数字どうし』でレーン分けしよう！",
            },
            "1": {
                "title": "30秒直感ミニ講義：マイナス付きの同類項をスッキリ合体",
                "rules": [
                    "ブロックの左についている符号（＋や－）は、そのブロックとセットで動かそう！",
                    "$1x$ は「1」を省略して「$x$」、$-1x$ は「$-x$」と書くのが数学のルールだよ。",
                    "合体して係数が $0$ になったら、その文字ごとスッキリ消えるよ！",
                ],
                "example": {
                    "question": "$5x - 3 - 2x + 7$",
                    "steps": ["$x$ チーム：$5x - 2x = 3x$", "数字チーム：$-3 + 7 = +4$ → $3x + 4$"],
                    "answer": "$3x + 4$",
                },
                "tip": "符号をブロックの前にくっつけたままチーム分けするのがコツ！",
            },
            "2": {
                "title": "30秒直感ミニ講義：x・y・数字の3レーン仕分け合体",
                "rules": [
                    "$x$ レーン、$y$ レーン、数字レーンの3つにしっかり仕分けしよう！",
                    "$x$ と $y$ は文字が違うので絶対に足し合わせないよ（$3x + 2y$ はそれ以上合体しない）。",
                    "答えを書くときは『$x$ → $y$ → 数字』の順番に並べるとキレイ！",
                ],
                "example": {
                    "question": "$4x - 2y - x + 5y$",
                    "steps": ["$x$ チーム：$4x - 1x = 3x$", "$y$ チーム：$-2y + 5y = +3y$ → $3x + 3y$"],
                    "answer": "$3x + 3y$",
                },
                "tip": "『$-x$』は『$-1x$』のこと！隠れた1を忘れないようにしよう！",
            },
            "3": {
                "title": "30秒直感ミニ講義：因数分解『たしてb・かけてc』ペア探し",
                "rules": [
                    "$x^2 + bx + c = (x + p)(x + q)$ に分解するカギは、2つの数 $p, q$ を見つけること！",
                    "ルールはたった1つ：「たして $b$」「かけて $c$」になるペアを探すだけ！",
                    "コツ：先に「かけて $c$」になる組み合わせを思い浮かべてから、たして $b$ になる組を選ぼう！",
                ],
                "example": {
                    "question": "$x^2 + 5x + 6$",
                    "steps": ["かけて $+6$ になる組：$(1,6), (2,3)$", "たして $+5$ になるのは $2$ と $3$ → $(x + 2)(x + 3)$"],
                    "answer": "$(x + 2)(x + 3)$",
                },
                "tip": "『かけ算から探す』とスピードが3倍になるよ！",
            },
        },
    },
    {
        "id": "geometry_bridge",
        "title": "かくど＆ピタゴラス・ブリッジ",
        "short_title": "図形ブリッジ",
        "domain": "おうぎ形・平行線と角・多角形・円周角・三平方",
        "global_name": "MathGameGeometryBridge",
        "icon": "🌉",
        "color": "#f59e0b",
        "accent": "#fbbf24",
        "tagline": "図形の角度と長さを計算して、崩れた橋をつなげよう！",
        "description": "SVGのきれいな図形を見ながら、角度・多角形・おうぎ形・円周角・三平方の定理を解いて橋を完成させよう！",
        "controls": "図形のヒントを見て4つのパーツから正解を選ぶと、橋がつながってキャラクターが渡るよ！",
        "levels": LEVEL_META,
        "mini_lessons": {
            "0": {
                "title": "30秒直感ミニ講義：三角形の180°と一直線の180°",
                "rules": [
                    "三角形の3つの角をぜんぶたすと、必ず $180^\\circ$！",
                    "まっすぐな一直線の角度も $180^\\circ$（となりの角は $180^\\circ -$ わかっている角）。",
                    "半円（中心角 $180^\\circ$）は円のちょうど半分（$\\frac{1}{2}$）、$90^\\circ$ は $\\frac{1}{4}$ だよ！",
                ],
                "example": {
                    "question": "三角形の2つの角が $60^\\circ$ と $50^\\circ$ のとき、残りの角は？",
                    "steps": ["わかっている2つをたす：$60^\\circ + 50^\\circ = 110^\\circ$", "$180^\\circ - 110^\\circ = 70^\\circ$"],
                    "answer": "$70^\\circ$",
                },
                "tip": "『180からひく』だけで解ける図形問題がいっぱいあるよ！",
            },
            "1": {
                "title": "30秒直感ミニ講義：おうぎ形と平行線の基本角",
                "rules": [
                    "おうぎ形の弧の長さ $= 2\\pi r \\times \\frac{\\text{中心角}}{360}$、面積 $= \\pi r^2 \\times \\frac{\\text{中心角}}{360}$！",
                    "平行な2本の線に直線が交わると、同じ位置の「同位角」とZ字の「錯角」はぴったり等しい！",
                    "二等辺三角形は底の2つの角（底角）が同じ大きさだよ。",
                ],
                "example": {
                    "question": "半径 $6$、中心角 $60^\\circ$ のおうぎ形の弧の長さは？",
                    "steps": ["割合は $\\frac{60}{360} = \\frac{1}{6}$", "円周 $12\\pi \\times \\frac{1}{6} = 2\\pi$"],
                    "answer": "$2\\pi$",
                },
                "tip": "中心角の割合 $\\frac{a}{360}$ を最初に約分すると計算が一瞬！",
            },
            "2": {
                "title": "30秒直感ミニ講義：外角の定理と多角形の角",
                "rules": [
                    "三角形の1つの外角は、そのとなりにない2つの内角の和に等しい（スリッパの法則）！",
                    "$n$ 角形の内角の和は $180^\\circ \\times (n - 2)$（三角形が $n-2$ 個できるから！）。",
                    "多角形の外角の和は何角形でも必ず $360^\\circ$！正 $n$ 角形の1つの外角は $360^\\circ \\div n$。",
                ],
                "example": {
                    "question": "五角形の内角の和は？",
                    "steps": ["$n = 5$ を公式に代入：$180^\\circ \\times (5 - 2)$", "$180^\\circ \\times 3 = 540^\\circ$"],
                    "answer": "$540^\\circ$",
                },
                "tip": "正多角形の1つの内角は『180° − 1つの外角』で求めると超ラク！",
            },
            "3": {
                "title": "30秒直感ミニ講義：円周角の定理＆三平方の定理",
                "rules": [
                    "円周角は同じ弧の中心角のちょうど半分！直径の上に立つ円周角はいつでも $90^\\circ$！",
                    "直角三角形では、斜辺 $c$ に対して $a^2 + b^2 = c^2$（三平方の定理）が必ず成り立つ！",
                    "よく出る黄金比 $(3,4,5), (5,12,13), (1,1,\\sqrt{2})$ を覚えると入試で圧倒的有利！",
                ],
                "example": {
                    "question": "直角をはさむ2辺が $6, 8$ のとき、斜辺 $c$ は？",
                    "steps": ["$c^2 = 6^2 + 8^2 = 36 + 64 = 100$", "$c > 0$ より $c = \\sqrt{100} = 10$"],
                    "answer": "$10$",
                },
                "tip": "斜辺を求めるなら『たし算』、他の辺を求めるなら『ひき算』！",
            },
        },
    },
    {
        "id": "boss_rpg",
        "title": "ルート＆計算ダンジョン・ボスバトル",
        "short_title": "計算ボスRPG",
        "domain": "分数・小数・四則・連立・確率・平方根・二次方程式",
        "global_name": "MathGameBossRPG",
        "icon": "⚔️",
        "color": "#ef4444",
        "accent": "#f87171",
        "tagline": "計算スキルで攻撃！コンボを決めて数学モンスターを撃破せよ！",
        "description": "小学校のやりなおし分数・小数から、中3の平方根・二次方程式まで！立ちはだかる数学ボスを正解アタックで倒そう！",
        "controls": "4つの魔法コマンドから正しい答えを選んで攻撃！連続正解でクリティカルコンボ発動！",
        "levels": LEVEL_META,
        "mini_lessons": {
            "0": {
                "title": "30秒直感ミニ講義：分数・小数・割合のやりなおし必殺技",
                "rules": [
                    "分数のたし算・ひき算は「分母（下の数）」をそろえてから分子（上の数）だけ計算！",
                    "小数のたしひきは「小数点の位置をたてにそろえる」だけ！",
                    "割合の○%は「$\\times \\frac{\\bigcirc}{100}$」（例：10%＝$\\frac{1}{10}$、25%＝$\\frac{1}{4}$）で一発！",
                ],
                "example": {
                    "question": "$\\frac{1}{2} + \\frac{1}{6}$",
                    "steps": ["分母を6にそろえる：$\\frac{3}{6} + \\frac{1}{6} = \\frac{4}{6}$", "2で約分して $\\frac{2}{3}$"],
                    "answer": "$\\frac{2}{3}$",
                },
                "tip": "最後に約分できないかチェックするのがクリティカルの秘訣！",
            },
            "1": {
                "title": "30秒直感ミニ講義：中1計算・代入・一次方程式アタック",
                "rules": [
                    "文字への代入は、負の数を入れるとき必ずかっこ()をつけて符号ミスを防ごう！",
                    "正負の四則混合は「かけわり → たしひき」の順で確実に仕留める！",
                    "一次方程式は「移項してわり算」でスッキリ解けるよ。",
                ],
                "example": {
                    "question": "$x = -3$ のとき $2x + 5$ の値は？",
                    "steps": ["$x$ に $(-3)$ を代入：$2 \\times (-3) + 5$", "$-6 + 5 = -1$"],
                    "answer": "$-1$",
                },
                "tip": "マイナスの代入には『かっこバリア()』をつけよう！",
            },
            "2": {
                "title": "30秒直感ミニ講義：連立方程式・一次関数・確率の必殺技",
                "rules": [
                    "連立方程式は2つの式をたしたりひいたりして、文字を1つ消す（加減法）のが王道！",
                    "確率 $= \\frac{\\text{あてはまる場合の数}}{\\text{起こりうるすべての場合の数}}$（必ず最後まで約分！）。",
                    "一次関数 $y = ax + b$ の変化の割合は、いつでも傾き $a$ と同じ！",
                ],
                "example": {
                    "question": "$x + y = 7,\\; x - y = 3$ のとき $x$ は？",
                    "steps": ["2つの式をそのまま足す：$2x = 10$", "両辺を2でわって $x = 5$"],
                    "answer": "$5$",
                },
                "tip": "連立は『符号が逆の文字を足して消す』と一撃必殺！",
            },
            "3": {
                "title": "30秒直感ミニ講義：平方根・展開・二次方程式ドラゴン攻略",
                "rules": [
                    "平方根は中身の2乗ペアを外に出して簡単化！（例：$\\sqrt{12} = \\sqrt{4 \\times 3} = 2\\sqrt{3}$）",
                    "ルートの中身が同じものどうしだけ、文字式みたいにたし算・ひき算できるよ！",
                    "二次方程式 $(x - a)(x - b) = 0$ の解は $x = a, b$（符号が逆になることに注意！）。",
                ],
                "example": {
                    "question": "$\\sqrt{12} + \\sqrt{27}$",
                    "steps": ["$\\sqrt{12} = 2\\sqrt{3}$、$\\sqrt{27} = 3\\sqrt{3}$ に変身！", "$2\\sqrt{3} + 3\\sqrt{3} = 5\\sqrt{3}$"],
                    "answer": "$5\\sqrt{3}$",
                },
                "tip": "$4, 9, 16, 25$ の倍数がルートの中にあったら外へ出そう！",
            },
        },
    },
]

_GAMES_BY_ID: dict[str, dict[str, Any]] = {g["id"]: g for g in GAMES_CATALOG}


def get_games_catalog() -> list[dict[str, Any]]:
    """Return metadata and 30-second mini-lessons for all 6 games."""
    return copy.deepcopy(GAMES_CATALOG)


def get_mini_lesson(game_id: str, level: int) -> dict[str, Any]:
    game = _GAMES_BY_ID[game_id]
    lv = max(0, min(3, int(level)))
    return copy.deepcopy(game["mini_lessons"][str(lv)])


# ---------------------------------------------------------------------------
# Game 1: elevator (プラス・マイナスエレベーター)
# ---------------------------------------------------------------------------


def _gen_elevator(level: int, rng: random.Random) -> dict[str, Any]:
    min_f, max_f = -12, 12

    if level == 0:
        # Lv.0: Very gentle! Start >= 0, simple + or - crossing 0 gently
        for _ in range(100):
            start = rng.randint(0, 8)
            if rng.random() < 0.45:
                delta = rng.randint(1, 6)
                target = start + delta
                if min_f <= target <= max_f:
                    op_label = f"+ {delta}"
                    prompt = f"${start}$ 階から上へ ${delta}$ 階あがると何階？ ($ {start} + {delta} $)"
                    hint = f"{start} から {delta} つ上へ数えよう！"
                    expl = f"{start} 階から上へ {delta} 階あがるので、${start} + {delta} = {target}$ 階です。"
                    topic = "たし算（上の階へ）"
                    traps = [start - delta, target + 1, target - 1, target + 2]
                    break
            else:
                delta = rng.randint(1, 8)
                target = start - delta
                if -5 <= target <= max_f:
                    op_label = f"- {delta}"
                    prompt = f"${start}$ 階から下へ ${delta}$ 階おりると何階？ ($ {start} - {delta} $)"
                    hint = "0階より下へおりるとマイナス（地下階）になるよ！" if target < 0 else f"{start} から {delta} つ下へおりよう！"
                    if target < 0:
                        expl = f"{start} 階から {start} つおりて0階、さらにあと ${abs(target)}$ つおりるので ${start} - {delta} = {target}$ 階（地下{abs(target)}階）です。"
                        topic = "0をこえるひき算"
                    else:
                        expl = f"{start} 階から下へ {delta} 階おりるので、${start} - {delta} = {target}$ 階です。"
                        topic = "ひき算（下の階へ）"
                    traps = [start + delta, -target, target + 1, target - 1]
                    break

    elif level == 1:
        # Lv.1: Signed addition & subtraction with parentheses
        for _ in range(100):
            start = rng.randint(-8, 8)
            kind = rng.choice(["add_pos", "add_neg", "sub_pos", "sub_neg"])
            k = rng.randint(1, 8)
            if kind == "add_pos":
                target = start + k
                op_label = f"+ {k}"
                expr = f"{start} + {k}"
                topic = "正負のたし算"
                hint = f"{start} 階から上へ {k} 階あがろう！"
                expl = f"${start} + {k} = {target}$ です。"
                traps = [start - k, -target, target + 2, target - 1]
            elif kind == "add_neg":
                target = start - k
                op_label = f"+ (-{k})"
                expr = f"{start} + (-{k})"
                topic = "負の数をたす"
                hint = f"「+(-{k})」は下へ {k} 階おりるのと同じだよ！"
                expl = f"負の数をたすのはひき算と同じ。${start} - {k} = {target}$ です。"
                traps = [start + k, -target, target + 1, target - 2]
            elif kind == "sub_pos":
                target = start - k
                op_label = f"- {k}"
                expr = f"{start} - {k}"
                topic = "正負のひき算"
                hint = f"{start} 階から下へ {k} 階おりよう！"
                expl = f"${start} - {k} = {target}$ です。"
                traps = [start + k, -target, target - 1, target + 2]
            else:
                target = start + k
                op_label = f"- (-{k})"
                expr = f"{start} - (-{k})"
                topic = "負の数をひく"
                hint = f"「-(-{k})」はマイナスが2回で「+{k}」（上へあがる）になるよ！"
                expl = f"負の数をひくのは正の数をたすのと同じ。${start} - (-{k}) = {start} + {k} = {target}$ です。"
                traps = [start - k, -target, target + 1, target - 2]
            if min_f <= target <= max_f:
                prompt = f"現在 ${start}$ 階。操作 ${op_label}$ のあと何階？ (${expr}$)"
                break

    elif level == 2:
        # Lv.2: Multiplication, exact division, or 2-step signed moves
        for _ in range(120):
            mode = rng.choice(["mul", "div", "two_step"])
            if mode == "mul":
                start = rng.choice([-6, -5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6])
                mult = rng.choice([-3, -2, 2, 3])
                target = start * mult
                if min_f <= target <= max_f:
                    op_label = f"× {_fmt_signed_num(mult)}"
                    expr = f"{_fmt_signed_num(start)} \\times {_fmt_signed_num(mult)}"
                    topic = "正負のかけ算"
                    hint = "同符号どうしは＋、異符号どうしは－になるよ！"
                    expl = f"符号に注意して計算すると、${expr} = {target}$ です。"
                    prompt = f"現在 ${start}$ 階。操作 ${op_label}$ で何階へワープ？ (${expr}$)"
                    traps = [-target, start + mult, target + mult, target - 2]
                    break
            elif mode == "div":
                div = rng.choice([-4, -3, -2, 2, 3, 4])
                quot = rng.choice([-4, -3, -2, -1, 1, 2, 3, 4])
                start = div * quot
                target = quot
                if min_f <= start <= max_f and min_f <= target <= max_f:
                    op_label = f"÷ {_fmt_signed_num(div)}"
                    expr = f"{_fmt_signed_num(start)} \\div {_fmt_signed_num(div)}"
                    topic = "正負のわり算"
                    hint = "わり算の符号もかけ算と同じ（同符号→＋、異符号→－）！"
                    expl = f"${expr} = {target}$ です。"
                    prompt = f"現在 ${start}$ 階。操作 ${op_label}$ で何階へ移動？ (${expr}$)"
                    traps = [-target, target + 2, target - 2, start - div]
                    break
            else:
                start = rng.randint(-6, 6)
                a = rng.choice([-5, -4, -3, -2, -1, 1, 2, 3, 4, 5])
                b = rng.choice([-5, -4, -3, -2, -1, 1, 2, 3, 4, 5])
                op2 = rng.choice(["+", "-"])
                mid = start + a
                target = mid + b if op2 == "+" else mid - b
                if min_f <= target <= max_f and min_f <= mid <= max_f:
                    s_a = f"+ {a}" if a > 0 else f"+ ({a})"
                    s_b = f"+ {_fmt_signed_num(b)}" if op2 == "+" else f"- {_fmt_signed_num(b)}"
                    op_label = f"{s_a} {s_b}"
                    expr = f"{start} {op_label}"
                    topic = "2ステップ正負加減"
                    hint = f"まず左から計算して {start} と {a} を合わせたあと、後ろを計算しよう！"
                    expl = f"左から順に計算：${start} {s_a} = {mid}$、つぎに ${mid} {s_b} = {target}$ です。"
                    prompt = f"現在 ${start}$ 階。連続操作 ${op_label}$ のあと何階？ (${expr}$)"
                    traps = [-target, mid + (-b if op2 == "+" else b), target + 2, target - 2]
                    break

    else:
        # Lv.3: Powers & mixed order-of-operations
        for _ in range(150):
            mode = rng.choice(["mul_add", "add_sq", "sub_sq", "div_add"])
            if mode == "mul_add":
                start = rng.choice([-5, -4, -3, -2, -1, 1, 2, 3, 4, 5])
                m = rng.choice([-3, -2, 2, 3])
                c = rng.choice([-6, -5, -4, -3, -2, 2, 3, 4, 5, 6])
                prod = start * m
                target = prod + c
                if min_f <= target <= max_f:
                    sc = f"+ {c}" if c > 0 else f"- {abs(c)}"
                    op_label = f"× {_fmt_signed_num(m)} {sc}"
                    expr = f"{_fmt_signed_num(start)} \\times {_fmt_signed_num(m)} {sc}"
                    topic = "四則混合エレベーター"
                    hint = "かけ算を先に計算してから、たし算・ひき算をしよう！"
                    expl = f"かけ算が先：${_fmt_signed_num(start)} \\times {_fmt_signed_num(m)} = {prod}$。つぎに ${prod} {sc} = {target}$ です。"
                    prompt = f"現在 ${start}$ 階。混合操作 ${op_label}$ のあと何階？ (${expr}$)"
                    traps = [-target, (start + c) * m, prod - c, target + 2]
                    break
            elif mode == "add_sq":
                start = rng.randint(-9, 3)
                base = rng.choice([-3, -2, 2, 3])
                sq = base * base
                target = start + sq
                if min_f <= target <= max_f:
                    bstr = f"({base})^2" if base < 0 else f"{base}^2"
                    op_label = f"+ {bstr}"
                    expr = f"{start} + {bstr}"
                    topic = "累乗を含む計算"
                    hint = f"${bstr} = {base} \\times {base} = {sq}$ を先に計算しよう！"
                    expl = f"累乗が先：${bstr} = {sq}$。よって ${start} + {sq} = {target}$ です。"
                    prompt = f"現在 ${start}$ 階。操作 ${op_label}$ のあと何階？ (${expr}$)"
                    traps = [start - sq, start + base * 2, -target, target + 1]
                    break
            elif mode == "sub_sq":
                start = rng.randint(-2, 10)
                base = rng.choice([-3, -2, 2, 3])
                sq = base * base
                target = start - sq
                if min_f <= target <= max_f:
                    bstr = f"({base})^2" if base < 0 else f"{base}^2"
                    op_label = f"- {bstr}"
                    expr = f"{start} - {bstr}"
                    topic = "累乗をひく計算"
                    hint = f"まず ${bstr} = {sq}$ を計算してから、{start} からひこう！"
                    expl = f"${bstr} = {sq}$ なので、${start} - {sq} = {target}$ です。"
                    prompt = f"現在 ${start}$ 階。操作 ${op_label}$ のあと何階？ (${expr}$)"
                    traps = [start + sq, start - base * 2, -target, target - 1]
                    break
            else:
                div = rng.choice([-3, -2, 2, 3])
                quot = rng.choice([-4, -3, -2, -1, 1, 2, 3, 4])
                start = div * quot
                c = rng.choice([-5, -4, -3, -2, 2, 3, 4, 5])
                target = quot + c
                if min_f <= start <= max_f and min_f <= target <= max_f:
                    sc = f"+ {c}" if c > 0 else f"- {abs(c)}"
                    op_label = f"÷ {_fmt_signed_num(div)} {sc}"
                    expr = f"{_fmt_signed_num(start)} \\div {_fmt_signed_num(div)} {sc}"
                    topic = "わり算と加減の混合"
                    hint = "わり算を先に計算してから、後ろの数をたしひきしよう！"
                    expl = f"わり算が先：${_fmt_signed_num(start)} \\div {_fmt_signed_num(div)} = {quot}$。つぎに ${quot} {sc} = {target}$ です。"
                    prompt = f"現在 ${start}$ 階。混合操作 ${op_label}$ のあと何階？ (${expr}$)"
                    traps = [-target, quot - c, target + 2, target - 2]
                    break

    choices = _build_unique_int_choices(target, traps, min_f, max_f, rng)
    return {
        "id": _uid("elev"),
        "topic": topic,
        "prompt": prompt,
        "hint": hint,
        "explanation": expl,
        "expected": str(target),
        "start_floor": start,
        "operation_label": op_label,
        "target_floor": target,
        "min_floor": min_f,
        "max_floor": max_f,
        "choices": choices,
    }


# ---------------------------------------------------------------------------
# Game 2: balance (バランス天秤マジック)
# ---------------------------------------------------------------------------


def _build_balance_steps(lx: int, lc: int, rx: int, rc: int) -> list[dict[str, Any]]:
    """Build exact sequential balance-scale steps transforming (lx, lc, rx, rc) -> (1, 0, 0, solution)."""
    steps: list[dict[str, Any]] = []
    cur_lx, cur_lc, cur_rx, cur_rc = lx, lc, rx, rc

    if cur_rx != 0:
        d = -cur_rx
        if cur_rx > 0:
            lbl = f"両辺から {cur_rx}x をひく"
            desc = f"右辺の {cur_rx}x を消すために、左右の皿から {cur_rx}x を取り除きます。"
        else:
            lbl = f"両辺に {abs(cur_rx)}x をたす"
            desc = f"右辺の {cur_rx}x を消すために、左右の皿に {abs(cur_rx)}x をのせます。"
        steps.append({
            "label": lbl,
            "desc": desc,
            "delta_lx": d,
            "delta_lc": 0,
            "delta_rx": d,
            "delta_rc": 0,
            "divide_by": 1,
        })
        cur_lx += d
        cur_rx += d

    if cur_lc != 0:
        d = -cur_lc
        if cur_lc > 0:
            lbl = f"両辺から {cur_lc} をひく"
            desc = f"左辺の +{cur_lc} を消すために、左右の皿から {cur_lc} を引きます。"
        else:
            lbl = f"両辺に {abs(cur_lc)} をたす"
            desc = f"左辺の {cur_lc} を消すために、左右の皿に {abs(cur_lc)} を足します。"
        steps.append({
            "label": lbl,
            "desc": desc,
            "delta_lx": 0,
            "delta_lc": d,
            "delta_rx": 0,
            "delta_rc": d,
            "divide_by": 1,
        })
        cur_lc += d
        cur_rc += d

    if cur_lx != 1:
        div = cur_lx
        lbl = f"両辺を {div} でわる"
        desc = f"左辺を x 1個分にするために、左右の皿を {div} でわります。"
        steps.append({
            "label": lbl,
            "desc": desc,
            "delta_lx": 0,
            "delta_lc": 0,
            "delta_rx": 0,
            "delta_rc": 0,
            "divide_by": div,
        })
        cur_lx //= div
        cur_rc //= div

    return steps


def _gen_balance(level: int, rng: random.Random) -> dict[str, Any]:
    if level == 0:
        # Lv.0: 1-step equations (x + a = b, x - a = b, or a*x = b)
        kind = rng.choice(["add", "sub", "mul"])
        if kind == "add":
            sol = rng.randint(1, 10)
            lx, rx = 1, 0
            lc = rng.randint(1, 9)
            rc = sol + lc
            topic = "1ステップ方程式（たし算）"
            hint = f"左の皿の +{lc} を消すために、両辺から {lc} をひこう！"
        elif kind == "sub":
            sol = rng.randint(2, 12)
            lx, rx = 1, 0
            lc = -rng.randint(1, min(8, sol - 1))
            rc = sol + lc
            topic = "1ステップ方程式（ひき算）"
            hint = f"左の皿の {lc} を消すために、両辺に {abs(lc)} をたそう！"
        else:
            sol = rng.randint(1, 9)
            lx = rng.randint(2, 5)
            rx, lc = 0, 0
            rc = lx * sol
            topic = "1ステップ方程式（かけ算）"
            hint = f"x が {lx} 個あるので、両辺を {lx} でわろう！"
    elif level == 1:
        # Lv.1: 2-step equations ax + b = c
        sol = rng.choice([v for v in range(-6, 10) if v != 0])
        lx = rng.randint(2, 5)
        rx = 0
        lc = rng.choice([v for v in range(-9, 10) if v != 0])
        rc = lx * sol + lc
        topic = "一次方程式（移項とわり算）"
        if lc > 0:
            hint = f"まず両辺から {lc} をひいて、そのあと {lx} でわろう！"
        else:
            hint = f"まず両辺に {abs(lc)} をたして、そのあと {lx} でわろう！"
    elif level == 2:
        # Lv.2: Variables on both sides ax + b = cx + d (positive net coefficient)
        sol = rng.choice([v for v in range(-7, 9) if v != 0])
        diff = rng.randint(2, 5)
        rx = rng.choice([-2, -1, 1, 2, 3])
        lx = rx + diff
        lc = rng.choice([v for v in range(-9, 10) if v != 0])
        rc = (lx - rx) * sol + lc
        topic = "両辺に文字がある方程式"
        hint = "x の項は左の皿へ、数字だけの項は右の皿へ集めよう！"
    else:
        # Lv.3: Harder both-sides equations including negative net x-coeff & negative solutions
        sol = rng.choice([v for v in range(-9, 10) if v != 0])
        if rng.random() < 0.5:
            # Negative net coefficient (lx < rx)
            diff = -rng.randint(2, 5)
            rx = rng.randint(3, 7)
            lx = rx + diff
            if lx == 0:
                lx = 1
                rx = lx - diff
        else:
            diff = rng.randint(3, 6)
            rx = rng.choice([-4, -3, -2, 2, 3])
            lx = rx + diff
        lc = rng.choice([v for v in range(-12, 13) if v != 0])
        rc = (lx - rx) * sol + lc
        topic = "入試基礎・一次方程式"
        hint = "移項の符号チェンジと、最後の負の数のわり算に気をつけよう！"

    left_str = _fmt_linear_side(lx, lc)
    right_str = _fmt_linear_side(rx, rc)
    eq_disp = f"${left_str} = {right_str}$"
    step_ops = _build_balance_steps(lx, lc, rx, rc)

    # Build step-by-step explanation
    expl_parts = [f"元の式：{eq_disp}"]
    cur_lx, cur_lc, cur_rx, cur_rc = lx, lc, rx, rc
    for st in step_ops:
        if st["divide_by"] != 1:
            cur_lx //= st["divide_by"]
            cur_lc //= st["divide_by"]
            cur_rx //= st["divide_by"]
            cur_rc //= st["divide_by"]
        else:
            cur_lx += st["delta_lx"]
            cur_lc += st["delta_lc"]
            cur_rx += st["delta_rx"]
            cur_rc += st["delta_rc"]
        expl_parts.append(f"→ {st['label']}：${_fmt_linear_side(cur_lx, cur_lc)} = {_fmt_linear_side(cur_rx, cur_rc)}$")
    explanation = " ".join(expl_parts)

    traps = [-sol, sol + 1, sol - 1, sol + 2, sol - 2]
    choices = _build_unique_int_choices(sol, traps, -20, 20, rng)

    return {
        "id": _uid("bal"),
        "topic": topic,
        "prompt": f"天秤をつり合わせたまま方程式 {eq_disp} を解こう！",
        "hint": hint,
        "explanation": explanation,
        "expected": f"$x = {sol}$",
        "equation_display": eq_disp,
        "left_x": lx,
        "left_c": lc,
        "right_x": rx,
        "right_c": rc,
        "solution": sol,
        "step_ops": step_ops,
        "choices": choices,
    }


# ---------------------------------------------------------------------------
# Game 3: graph_shooter (グラフ・レーザーシューター)
# ---------------------------------------------------------------------------


def _curve_lattice_points(func_type: str, a: int | float, b: int) -> list[list[int]]:
    fa = Fraction(str(a))
    pts: list[list[int]] = []
    for x in range(-6, 7):
        y_fr = fa * x * x if func_type == "quadratic" else fa * x + b
        if y_fr.denominator == 1 and -6 <= y_fr.numerator <= 6:
            pts.append([x, y_fr.numerator])
    return pts


def _gen_graph_shooter(level: int, rng: random.Random) -> dict[str, Any]:
    if level == 0:
        func_type = "proportion"
        a_options: list[int | float] = [1, 2, 3]
        b_options: list[int] = [0]
        target_a = rng.choice(a_options)
        target_b = 0
        topic = "比例のグラフ（正の傾き）"
        hint = "原点 (0, 0) から右に1すすんで上にいくつ上がるか数えよう！"
    elif level == 1:
        func_type = "proportion"
        a_options = [-3, -2, -1, -0.5, 0.5, 1, 2, 3]
        b_options = [0]
        target_a = rng.choice(a_options)
        target_b = 0
        topic = "比例のグラフ（負・分数あり）"
        hint = "右上がりなら a > 0、右下がりなら a < 0！ターゲットの y÷x で一発だよ！"
    elif level == 2:
        func_type = "linear"
        a_options = [-2, -1, -0.5, 0.5, 1, 2, 3]
        b_options = [-4, -3, -2, -1, 0, 1, 2, 3, 4]
        for _ in range(100):
            target_a = rng.choice(a_options)
            target_b = rng.choice([v for v in b_options if v != 0])
            pts = _curve_lattice_points(func_type, target_a, target_b)
            if len(pts) >= 3:
                break
        topic = "一次関数 y = ax + b"
        hint = "まず y 軸と交わる高さ（切片 b）を合わせてから、傾き a を調整しよう！"
    else:
        if rng.random() < 0.65:
            func_type = "quadratic"
            a_options = [-2, -1, -0.5, 0.5, 1, 2]
            b_options = [0]
            target_a = rng.choice(a_options)
            target_b = 0
            topic = "放物線 y = ax²"
            hint = "上に開くU字なら a > 0、下に開くなら a < 0！通る点 (x, y) で a = y ÷ x² を計算しよう！"
        else:
            func_type = "linear"
            a_options = [-3, -2, -1, -0.5, 0.5, 1, 2, 3]
            b_options = [-5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5]
            for _ in range(100):
                target_a = rng.choice(a_options)
                target_b = rng.choice([v for v in b_options if v != 0])
                pts = _curve_lattice_points(func_type, target_a, target_b)
                if len(pts) >= 3:
                    break
            topic = "入試基礎・一次関数レーザー"
            hint = "2点の座標から『yの増加量 ÷ xの増加量』で傾き a を求め、切片 b を合わせよう！"

    all_pts = _curve_lattice_points(func_type, target_a, target_b)
    nonzero_pts = [p for p in all_pts if p[0] != 0]

    # Select 2-3 targets ensuring at least 2 non-zero x points (uniquely determines curve!)
    if func_type == "quadratic":
        # Prefer symmetric pair + origin or 3 non-zero points
        if len(nonzero_pts) >= 3:
            # Always include a symmetric pair if available
            pos_x = [p for p in nonzero_pts if p[0] > 0]
            neg_x = [p for p in nonzero_pts if p[0] < 0]
            chosen = [rng.choice(neg_x), [0, 0], rng.choice(pos_x)]
            # Sort by x
            targets = sorted(chosen, key=lambda p: p[0])
        else:
            targets = sorted(all_pts, key=lambda p: p[0])[:3]
    elif func_type == "proportion":
        if len(nonzero_pts) >= 3:
            targets = sorted(rng.sample(nonzero_pts, 3), key=lambda p: p[0])
        elif len(nonzero_pts) == 2:
            targets = sorted(nonzero_pts + ([[0, 0]] if [0, 0] in all_pts else []), key=lambda p: p[0])
        else:
            targets = sorted(all_pts, key=lambda p: p[0])
    else:
        # Linear: try to include y-intercept [0, target_b] in Lv.2 for intuition, mixed in Lv.3
        if level == 2 and [0, target_b] in all_pts and len(nonzero_pts) >= 2:
            picked = rng.sample(nonzero_pts, 2) + [[0, target_b]]
            targets = sorted(picked, key=lambda p: p[0])
        else:
            k = min(3, len(all_pts))
            targets = sorted(rng.sample(all_pts, k), key=lambda p: p[0])

    eq_disp = _fmt_graph_equation(func_type, target_a, target_b)
    pts_str = "、".join(f"$({p[0]}, {p[1]})$" for p in targets)
    prompt = f"ターゲット {pts_str} をすべて撃ち抜くグラフの式に照準を合わせよう！"

    sample_pt = next((p for p in targets if p[0] != 0), targets[0])
    if func_type == "quadratic":
        expl = (
            f"点 $({sample_pt[0]}, {sample_pt[1]})$ を $y = ax^2$ に代入すると "
            f"${sample_pt[1]} = a \\times ({sample_pt[0]})^2 = {sample_pt[0] ** 2}a$ より "
            f"$a = {_fmt_frac_raw(Fraction(str(target_a)))}$。よって {eq_disp} です。"
        )
    elif func_type == "proportion":
        expl = (
            f"比例 $y = ax$ に $({sample_pt[0]}, {sample_pt[1]})$ を代入すると "
            f"$a = {sample_pt[1]} \\div {_fmt_signed_num(sample_pt[0])} = {_fmt_frac_raw(Fraction(str(target_a)))}$。"
            f"よって {eq_disp} です。"
        )
    else:
        expl = (
            f"傾き $a = {_fmt_frac_raw(Fraction(str(target_a)))}$、切片 $b = {target_b}$ を合わせると "
            f"{eq_disp} になり、すべてのターゲット {pts_str} を貫きます！"
        )

    return {
        "id": _uid("grf"),
        "topic": topic,
        "prompt": prompt,
        "hint": hint,
        "explanation": expl,
        "expected": eq_disp,
        "func_type": func_type,
        "target_a": target_a,
        "target_b": target_b,
        "targets": targets,
        "equation_display": eq_disp,
        "a_options": sorted(a_options),
        "b_options": sorted(b_options),
    }


# ---------------------------------------------------------------------------
# Game 4: algebra_drop (どうるいこう・ブロック合体＆因数分解)
# ---------------------------------------------------------------------------


def _fmt_term_block(group: str, coef: int, is_first: bool) -> str:
    sign = "" if (is_first and coef > 0) else ("+" if coef > 0 else "-")
    ac = abs(coef)
    if group == "const":
        return f"{sign}{ac}"
    if ac == 1:
        return f"{sign}{group}"
    return f"{sign}{ac}{group}"


def _gen_algebra_drop(level: int, rng: random.Random) -> dict[str, Any]:
    if level < 3:
        # Submode: combine (同類項合体)
        for _ in range(100):
            terms_raw: list[tuple[str, int]] = []
            if level == 0:
                # Positive x and const only (3 blocks)
                c1 = rng.randint(1, 6)
                c2 = rng.randint(1, 6)
                k1 = rng.randint(1, 8)
                terms_raw = [("x", c1), ("const", k1), ("x", c2)]
                if rng.random() < 0.45:
                    k2 = rng.randint(1, 6)
                    terms_raw = [("x", c1), ("const", k1), ("const", k2)]
                topic = "同類項の合体（基礎）"
                hint = "x のブロックは x レーン、数字だけのブロックは数字レーンに仕分けよう！"
            elif level == 1:
                # Signed x and const (3-4 blocks)
                nz = [v for v in range(-6, 7) if v != 0]
                terms_raw = [
                    ("x", rng.choice(nz)),
                    ("const", rng.choice(nz)),
                    ("x", rng.choice(nz)),
                    ("const", rng.choice(nz)),
                ]
                topic = "正負つき同類項の合体"
                hint = "符号（＋や－）ごとレーンに入れて足し合わせよう！"
            else:
                # Signed x, y, and const (4 blocks)
                nz = [v for v in range(-6, 7) if v != 0]
                if rng.random() < 0.65:
                    terms_raw = [
                        ("x", rng.choice(nz)),
                        ("y", rng.choice(nz)),
                        ("x", rng.choice(nz)),
                        ("y", rng.choice(nz)),
                    ]
                else:
                    terms_raw = [
                        ("x", rng.choice(nz)),
                        ("y", rng.choice(nz)),
                        ("x", rng.choice(nz)),
                        ("const", rng.choice(nz)),
                    ]
                topic = "多項式の加法・減法（xとy）"
                hint = "x、y、数字の3つのレーンにきっちり仕分けよう！"

            rng.shuffle(terms_raw)
            rx = sum(c for g, c in terms_raw if g == "x")
            ry = sum(c for g, c in terms_raw if g == "y")
            rc = sum(c for g, c in terms_raw if g == "const")
            if (rx, ry, rc) != (0, 0, 0):
                break

        terms = [
            {"text": _fmt_term_block(g, c, idx == 0), "group": g, "coef": c}
            for idx, (g, c) in enumerate(terms_raw)
        ]
        expr_display = " ".join(
            (t["text"] if idx == 0 else (f"+ {t['text'][1:]}" if t["text"].startswith("+") else f"- {t['text'][1:]}"))
            for idx, t in enumerate(terms)
        )
        expected = _fmt_poly_xyc(rx, ry, rc)

        # Build plausible distractors
        distractors = [
            _fmt_poly_xyc(rx + 2, ry, rc),
            _fmt_poly_xyc(rx - 2, ry, rc),
            _fmt_poly_xyc(-rx, ry, rc),
            _fmt_poly_xyc(rx, ry + 2 if ry != 0 else 0, rc - 2 if rc != 0 else 2),
            _fmt_poly_xyc(rx + 1, ry - 1 if ry != 0 else 0, rc + 1),
            _fmt_poly_xyc(rx + rc, ry, 0),
        ]
        choices, _ = _build_unique_str_choices(
            expected,
            distractors,
            rng,
            fallback_fn=lambda k: _fmt_poly_xyc(rx + k, ry, rc + k),
        )

        # Explanation
        step_lines = []
        x_terms = [c for g, c in terms_raw if g == "x"]
        y_terms = [c for g, c in terms_raw if g == "y"]
        c_terms = [c for g, c in terms_raw if g == "const"]
        if x_terms:
            step_lines.append(f"$x$ の項：係数合計 $= {rx}$")
        if y_terms:
            step_lines.append(f"$y$ の項：係数合計 $= {ry}$")
        if c_terms:
            step_lines.append(f"数字の項：合計 $= {rc}$")
        expl = f"同類項ごとにまとめると、{'、'.join(step_lines)}。よって {expected} です。"

        return {
            "id": _uid("alg"),
            "submode": "combine",
            "topic": topic,
            "prompt": f"同じ種類のブロックを合体しよう：${expr_display}$",
            "hint": hint,
            "explanation": expl,
            "expected": expected,
            "terms": terms,
            "result_x": rx,
            "result_y": ry,
            "result_const": rc,
            "choices": choices,
        }

    # Level 3: submode = "factor" (因数分解ペア探し)
    pool_roots = [v for v in range(-8, 9) if v != 0]
    root_p, root_q = sorted(rng.sample(pool_roots, 2))
    sum_b = root_p + root_q
    prod_c = root_p * root_q
    poly_disp = f"${_fmt_quadratic_monic_raw(sum_b, prod_c)}$"
    expected = _fmt_factor_pair(root_p, root_q)

    # Build 6-8 distinct candidate integers in number_pool strictly containing root_p and root_q
    pool_set = {root_p, root_q}
    candidates = [-root_p, -root_q, sum_b, root_p + 1, root_q - 1, root_p - 1, root_q + 1]
    # Add other divisors of abs(prod_c)
    ac = abs(prod_c)
    for d in range(1, min(ac + 1, 13)):
        if ac % d == 0:
            candidates.extend([d, -d])
    rng.shuffle(candidates)
    for v in candidates:
        if -12 <= v <= 12 and v != 0 and v not in pool_set:
            pool_set.add(v)
        if len(pool_set) >= 7:
            break
    while len(pool_set) < 6:
        v = rng.choice(pool_roots)
        pool_set.add(v)
    number_pool = sorted(pool_set)

    distractors = [
        _fmt_factor_pair(-root_p, -root_q),
        _fmt_factor_pair(root_p, -root_q),
        _fmt_factor_pair(-root_p, root_q),
        _fmt_factor_pair(root_p + 1, root_q - 1),
        _fmt_factor_pair(root_p - 1, root_q + 1),
    ]
    choices, _ = _build_unique_str_choices(
        expected,
        distractors,
        rng,
        fallback_fn=lambda k: _fmt_factor_pair(root_p + k, root_q),
    )

    expl = (
        f"たして ${sum_b}$、かけて ${prod_c}$ になる2つの数は "
        f"${root_p}$ と ${root_q}$ です（${root_p} + {_fmt_signed_num(root_q)} = {sum_b}$、"
        f"${root_p} \\times {_fmt_signed_num(root_q)} = {prod_c}$）。よって {expected}！"
    )
    return {
        "id": _uid("alg"),
        "submode": "factor",
        "topic": "因数分解（ペア探し）",
        "prompt": f"{poly_disp} を因数分解する2つの数を選ぼう！",
        "hint": f"『たして {sum_b}、かけて {prod_c}』になる2つの数のペアを探そう！",
        "explanation": expl,
        "expected": expected,
        "poly_display": poly_disp,
        "sum_b": sum_b,
        "prod_c": prod_c,
        "root_p": root_p,
        "root_q": root_q,
        "number_pool": number_pool,
        "choices": choices,
    }


# ---------------------------------------------------------------------------
# Game 5: geometry_bridge (かくど＆ピタゴラス・ブリッジ)
# ---------------------------------------------------------------------------


def _gen_geo_triangle(level: int, rng: random.Random) -> dict[str, Any]:
    if level <= 1:
        a = rng.randrange(30, 95, 5)
        b = rng.randrange(25, 145 - a, 5)
        ans = 180 - a - b
        expected = f"${ans}^\\circ$"
        traps = [f"${180 - ans}^\\circ$", f"${a + b}^\\circ$", f"${ans + 10}^\\circ$", f"${max(10, ans - 10)}^\\circ$"]
        choices, ans_idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k * 5}^\\circ$")
        return {
            "id": _uid("geo"),
            "diagram_type": "triangle_angle",
            "diagram_params": {"a": a, "b": b, "ask": "c", "kind": "interior"},
            "topic": "三角形の内角の和",
            "prompt": f"三角形の2つの角が ${a}^\\circ$ と ${b}^\\circ$ のとき、残りの角 $x$ は何度？",
            "hint": "三角形の3つの角をたすと必ず 180° になるよ！",
            "explanation": f"三角形の内角の和は $180^\\circ$ なので、$x = 180^\\circ - ({a}^\\circ + {b}^\\circ) = 180^\\circ - {a + b}^\\circ = {ans}^\\circ$ です。",
            "expected": expected,
            "choices": choices,
            "answer_index": ans_idx,
        }
    else:
        # Exterior angle theorem
        a = rng.randrange(35, 85, 5)
        b = rng.randrange(30, 80, 5)
        ans = a + b
        expected = f"${ans}^\\circ$"
        traps = [f"${180 - ans}^\\circ$", f"${abs(a - b) + 20}^\\circ$", f"${ans + 15}^\\circ$", f"${ans - 10}^\\circ$"]
        choices, ans_idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k * 5}^\\circ$")
        return {
            "id": _uid("geo"),
            "diagram_type": "triangle_angle",
            "diagram_params": {"a": a, "b": b, "ask": "exterior", "kind": "exterior"},
            "topic": "三角形の外角の定理",
            "prompt": f"三角形の内角が ${a}^\\circ$ と ${b}^\\circ$ のとき、となりにない外角 $x$ は何度？",
            "hint": "三角形の1つの外角は『となりにない2つの内角の和』だよ！",
            "explanation": f"外角の定理より、$x = {a}^\\circ + {b}^\\circ = {ans}^\\circ$ です。",
            "expected": expected,
            "choices": choices,
            "answer_index": ans_idx,
        }


def _gen_geo_parallel(level: int, rng: random.Random) -> dict[str, Any]:
    known = rng.randrange(35, 145, 5)
    if known == 90:
        known = 65
    if level == 0:
        rel = rng.choice(["corresponding", "supplementary"])
    elif level == 1:
        rel = rng.choice(["corresponding", "alternate"])
    else:
        rel = rng.choice(["alternate", "co_interior", "corresponding"])

    if rel in ("corresponding", "alternate"):
        ans = known
        rel_jp = "同位角" if rel == "corresponding" else "錯角"
        prompt = f"平行な2直線 $\\ell \\parallel m$ で、${known}^\\circ$ の{rel_jp}にあたる角 $x$ は何度？"
        hint = f"平行線では「{rel_jp}」はぴったり同じ大きさになるよ！"
        expl = f"$\\ell \\parallel m$ より{rel_jp}は等しいので、$x = {known}^\\circ$ です。"
        traps = [f"${180 - known}^\\circ$", f"${known + 15}^\\circ$", f"${max(10, known - 15)}^\\circ$", "$90^\\circ$"]
    elif rel == "co_interior":
        ans = 180 - known
        prompt = f"平行な2直線 $\\ell \\parallel m$ の内側で同じ側にある角（同側内角）が ${known}^\\circ$ のとき、もう一方の角 $x$ は何度？"
        hint = "平行線の同側内角は、2つたすと一直線の 180° になるよ！"
        expl = f"同位角を使うと一直線 $180^\\circ$ になるため、$x = 180^\\circ - {known}^\\circ = {ans}^\\circ$ です。"
        traps = [f"${known}^\\circ$", f"${ans + 10}^\\circ$", f"${max(10, ans - 10)}^\\circ$", "$90^\\circ$"]
    else:
        ans = 180 - known
        prompt = f"一直線にならぶ2つの角の一方が ${known}^\\circ$ のとき、となりの角 $x$ は何度？"
        hint = "まっすぐな一直線の角度は 180° だよ！"
        expl = f"一直線は $180^\\circ$ なので、$x = 180^\\circ - {known}^\\circ = {ans}^\\circ$ です。"
        traps = [f"${known}^\\circ$", f"${ans + 10}^\\circ$", f"${max(10, ans - 10)}^\\circ$", "$90^\\circ$"]

    expected = f"${ans}^\\circ$"
    choices, ans_idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k * 5}^\\circ$")
    return {
        "id": _uid("geo"),
        "diagram_type": "parallel_angles",
        "diagram_params": {"known_angle": known, "rel": rel},
        "topic": "平行線と角",
        "prompt": prompt,
        "hint": hint,
        "explanation": expl,
        "expected": expected,
        "choices": choices,
        "answer_index": ans_idx,
    }


def _gen_geo_sector(level: int, rng: random.Random) -> dict[str, Any]:
    if level == 0:
        configs = [(4, 180), (6, 180), (4, 90), (8, 90), (6, 90)]
    elif level == 1:
        configs = [(3, 120), (6, 60), (6, 120), (4, 90), (6, 180), (9, 120)]
    else:
        configs = [(6, 120), (8, 45), (8, 135), (6, 240), (9, 80), (12, 60), (4, 270)]

    r, deg = rng.choice(configs)
    ratio = Fraction(deg, 360)
    ask = rng.choice(["arc", "area"])
    if ask == "arc":
        val = Fraction(2 * r) * ratio
        expected = _fmt_pi_term(val)
        prompt = f"半径 ${r}$、中心角 ${deg}^\\circ$ のおうぎ形の「弧の長さ」は？"
        hint = f"円周 $2\\pi r = {2 * r}\\pi$ に、割合 $\\frac{{{deg}}}{{360}} = {_fmt_frac_raw(ratio)}$ をかけよう！"
        expl = f"弧の長さ $= 2\\pi \\times {r} \\times \\frac{{{deg}}}{{360}} = {2 * r}\\pi \\times {_fmt_frac_raw(ratio)} = {expected[1:-1]}$ です。"
        traps = [
            _fmt_pi_term(Fraction(r * r) * ratio),
            _fmt_pi_term(val * 2),
            _fmt_pi_term(val + 1),
            _fmt_pi_term(val + 2),
        ]
    else:
        val = Fraction(r * r) * ratio
        expected = _fmt_pi_term(val)
        prompt = f"半径 ${r}$、中心角 ${deg}^\\circ$ のおうぎ形の「面積」は？"
        hint = f"円の面積 $\\pi r^2 = {r * r}\\pi$ に、割合 $\\frac{{{deg}}}{{360}} = {_fmt_frac_raw(ratio)}$ をかけよう！"
        expl = f"面積 $= \\pi \\times {r}^2 \\times \\frac{{{deg}}}{{360}} = {r * r}\\pi \\times {_fmt_frac_raw(ratio)} = {expected[1:-1]}$ です。"
        traps = [
            _fmt_pi_term(Fraction(2 * r) * ratio),
            _fmt_pi_term(val * 2),
            _fmt_pi_term(val + 2),
            _fmt_pi_term(val + 3),
        ]

    choices, ans_idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: _fmt_pi_term(val + k))
    return {
        "id": _uid("geo"),
        "diagram_type": "sector_arc",
        "diagram_params": {"radius": r, "central": deg, "ask": ask},
        "topic": "おうぎ形の弧と面積",
        "prompt": prompt,
        "hint": hint,
        "explanation": expl,
        "expected": expected,
        "choices": choices,
        "answer_index": ans_idx,
    }


def _gen_geo_polygon(level: int, rng: random.Random) -> dict[str, Any]:
    names = {5: "五角形", 6: "六角形", 7: "七角形", 8: "八角形", 9: "九角形", 10: "十角形", 12: "十二角形"}
    if level <= 2 and rng.random() < 0.65:
        n = rng.choice([5, 6, 7, 8, 9, 10])
        ans = 180 * (n - 2)
        expected = f"${ans}^\\circ$"
        prompt = f"{names[n]}（${n}$ 角形）の内角の和は何度？"
        hint = f"公式 $180^\\circ \\times (n - 2)$ に $n = {n}$ を入れよう！"
        expl = f"${n}$ 角形は三角形が ${n - 2}$ 個できるので、$180^\\circ \\times ({n} - 2) = {ans}^\\circ$ です。"
        traps = [f"${180 * n}^\\circ$", f"${180 * (n - 1)}^\\circ$", f"${180 * (n - 3)}^\\circ$", "$360^\\circ$"]
        ask = "sum"
    else:
        n = rng.choice([5, 6, 8, 9, 10, 12])
        ext = 360 // n
        if rng.random() < 0.5:
            ans = ext
            ask = "regular_exterior"
            prompt = f"正{names[n]}の「1つの外角」の大きさは何度？"
            hint = "どんな多角形も外角の和は 360°！それを辺の数でわろう！"
            expl = f"外角の和は常に $360^\\circ$ なので、$360^\\circ \\div {n} = {ans}^\\circ$ です。"
            traps = [f"${180 - ext}^\\circ$", f"${ext + 10}^\\circ$", f"${max(10, ext - 10)}^\\circ$", f"${ext * 2}^\\circ$"]
        else:
            ans = 180 - ext
            ask = "regular_interior"
            prompt = f"正{names[n]}の「1つの内角」の大きさは何度？"
            hint = f"まず1つの外角 $360^\\circ \\div {n}$ を求めて、$180^\\circ$ からひくと早いよ！"
            expl = f"1つの外角は $360^\\circ \\div {n} = {ext}^\\circ$。よって1つの内角は $180^\\circ - {ext}^\\circ = {ans}^\\circ$ です。"
            traps = [f"${ext}^\\circ$", f"${ans + 12}^\\circ$", f"${ans - 12}^\\circ$", f"${180 * (n - 2)}^\\circ$"]
        expected = f"${ans}^\\circ$"

    choices, ans_idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k * 10}^\\circ$")
    return {
        "id": _uid("geo"),
        "diagram_type": "polygon_sum",
        "diagram_params": {"sides": n, "ask": ask},
        "topic": "多角形の角",
        "prompt": prompt,
        "hint": hint,
        "explanation": expl,
        "expected": expected,
        "choices": choices,
        "answer_index": ans_idx,
    }


def _gen_geo_inscribed_clean(rng: random.Random) -> dict[str, Any]:
    kind = rng.choice(["inscribed", "central", "semicircle"])
    if kind == "inscribed":
        inscribed = rng.randrange(20, 76, 5)
        central = inscribed * 2
        ans = inscribed
        params = {"central": central, "inscribed": inscribed, "ask": "inscribed"}
        topic = "円周角の定理"
        prompt = f"同じ弧に対する中心角が ${central}^\\circ$ のとき、円周角 $x$ は何度？"
        hint = "円周角は、中心角のちょうど半分だよ！"
        expl = f"円周角の定理より、$x = {central}^\\circ \\div 2 = {ans}^\\circ$ です。"
        traps = [f"${central}^\\circ$", f"${180 - central}^\\circ$", f"${ans + 10}^\\circ$", f"${max(10, ans - 10)}^\\circ$"]
    elif kind == "central":
        inscribed = rng.randrange(25, 71, 5)
        central = inscribed * 2
        ans = central
        params = {"central": central, "inscribed": inscribed, "ask": "central"}
        topic = "円周角の定理"
        prompt = f"同じ弧に対する円周角が ${inscribed}^\\circ$ のとき、中心角 $x$ は何度？"
        hint = "中心角は、円周角のちょうど2倍だよ！"
        expl = f"円周角の定理より、中心角 $x = {inscribed}^\\circ \\times 2 = {ans}^\\circ$ です。"
        traps = [f"${inscribed}^\\circ$", f"${180 - inscribed}^\\circ$", f"${ans + 10}^\\circ$", f"${ans - 10}^\\circ$"]
    else:
        other = rng.randrange(25, 66, 5)
        ans = 90 - other
        params = {"central": 180, "inscribed": 90, "other_angle": other, "ask": "semicircle"}
        topic = "円周角の定理（半円）"
        prompt = f"円の直径を1辺とする三角形で、1つの角が ${other}^\\circ$ のとき、もう1つの鋭角 $x$ は何度？"
        hint = "直径に対する円周角は必ず 90°！残りの2つの角の和は 90° だよ！"
        expl = f"半円の弧に対する円周角は $90^\\circ$ なので、$x = 180^\\circ - 90^\\circ - {other}^\\circ = {ans}^\\circ$ です。"
        traps = [f"${other}^\\circ$", "$90^\\circ$", f"${180 - other}^\\circ$", f"${ans + 10}^\\circ$"]

    expected = f"${ans}^\\circ$"
    choices, ans_idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k * 5}^\\circ$")
    return {
        "id": _uid("geo"),
        "diagram_type": "inscribed_angle",
        "diagram_params": params,
        "topic": topic,
        "prompt": prompt,
        "hint": hint,
        "explanation": expl,
        "expected": expected,
        "choices": choices,
        "answer_index": ans_idx,
    }


def _gen_geo_pythagoras(rng: random.Random) -> dict[str, Any]:
    if rng.random() < 0.65:
        # Clean integer Pythagorean triples
        a, b, c = rng.choice([(3, 4, 5), (6, 8, 10), (5, 12, 13), (8, 15, 17), (9, 12, 15), (7, 24, 25)])
        ask = rng.choice(["c", "a", "b"])
        if ask == "c":
            expected = f"${c}$"
            params = {"a": a, "b": b, "ask": "c"}
            prompt = f"直角をはさむ2辺が ${a}$ と ${b}$ の直角三角形で、斜辺 $c$ の長さは？"
            hint = f"三平方の定理 $c^2 = {a}^2 + {b}^2$ を使おう！"
            expl = f"$c^2 = {a}^2 + {b}^2 = {a*a} + {b*b} = {c*c}$。$c > 0$ より $c = {c}$ です。"
            traps = [f"${a + b}$", f"${c + 1}$", f"${c - 1}$", f"${c + 2}$"]
        elif ask == "a":
            expected = f"${a}$"
            params = {"b": b, "c": c, "ask": "a"}
            prompt = f"斜辺が ${c}$、もう1辺が ${b}$ の直角三角形で、残りの辺 $a$ の長さは？"
            hint = f"斜辺の2乗からひき算！$a^2 = {c}^2 - {b}^2$ だよ！"
            expl = f"$a^2 = {c}^2 - {b}^2 = {c*c} - {b*b} = {a*a}$。$a > 0$ より $a = {a}$ です。"
            traps = [f"${c - b}$", f"${a + 1}$", f"${max(1, a - 1)}$", f"${a + 2}$"]
        else:
            expected = f"${b}$"
            params = {"a": a, "c": c, "ask": "b"}
            prompt = f"斜辺が ${c}$、もう1辺が ${a}$ の直角三角形で、残りの辺 $b$ の長さは？"
            hint = f"斜辺の2乗からひき算！$b^2 = {c}^2 - {a}^2$ だよ！"
            expl = f"$b^2 = {c}^2 - {a}^2 = {c*c} - {a*a} = {b*b}$。$b > 0$ より $b = {b}$ です。"
            traps = [f"${c - a}$", f"${b + 1}$", f"${max(1, b - 1)}$", f"${b + 2}$"]
        choices, ans_idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${c + k + 2}$")
    else:
        # Exact radical hypotenuse
        a, b = rng.choice([(1, 1), (2, 2), (3, 3), (4, 4), (1, 2), (2, 4), (2, 3), (3, 6)])
        c_sq = a * a + b * b
        outer, inner = _simplify_sqrt(c_sq)
        expected = f"${_fmt_sqrt_raw(outer, inner)}$"
        params = {"a": a, "b": b, "ask": "c"}
        prompt = f"直角をはさむ2辺が ${a}$ と ${b}$ の直角三角形で、斜辺 $c$ の長さは？"
        hint = f"$c = \\sqrt{{{a}^2 + {b}^2}}$ を計算して、ルートを簡単にしよう！"
        expl = f"$c^2 = {a}^2 + {b}^2 = {a*a} + {b*b} = {c_sq}$。よって $c = \\sqrt{{{c_sq}}} = {_fmt_sqrt_raw(outer, inner)}$ です。"
        traps = [
            f"${_fmt_sqrt_raw(outer + 1, inner)}$",
            f"${_fmt_sqrt_raw(max(1, outer), inner + 1)}$",
            f"${a + b}$",
            f"$\\sqrt{{{a + b}}}$",
        ]
        choices, ans_idx = _build_unique_str_choices(
            expected,
            traps,
            rng,
            fallback_fn=lambda k: f"${_fmt_sqrt_raw(outer + k + 1, inner)}$",
        )

    return {
        "id": _uid("geo"),
        "diagram_type": "pythagoras",
        "diagram_params": params,
        "topic": "三平方の定理",
        "prompt": prompt,
        "hint": hint,
        "explanation": expl,
        "expected": expected,
        "choices": choices,
        "answer_index": ans_idx,
    }


def _gen_geometry_bridge(level: int, rng: random.Random) -> dict[str, Any]:
    if level == 0:
        kind = rng.choice(["triangle_angle", "parallel_angles", "sector_arc"])
    elif level == 1:
        kind = rng.choice(["sector_arc", "triangle_angle", "parallel_angles"])
    elif level == 2:
        kind = rng.choice(["parallel_angles", "triangle_angle", "polygon_sum"])
    else:
        kind = rng.choice(["inscribed_angle", "pythagoras", "pythagoras", "inscribed_angle", "polygon_sum", "sector_arc"])

    if kind == "triangle_angle":
        return _gen_geo_triangle(level, rng)
    if kind == "parallel_angles":
        return _gen_geo_parallel(level, rng)
    if kind == "sector_arc":
        return _gen_geo_sector(level, rng)
    if kind == "polygon_sum":
        return _gen_geo_polygon(level, rng)
    if kind == "inscribed_angle":
        return _gen_geo_inscribed_clean(rng)
    return _gen_geo_pythagoras(rng)


# ---------------------------------------------------------------------------
# Game 6: boss_rpg (ルート＆計算ダンジョン・ボスバトル)
# ---------------------------------------------------------------------------

BOSS_MONSTERS = {
    "slime": {"name": "ブン数スライム", "kind": "slime"},
    "golem": {"name": "小数ゴーレム", "kind": "golem"},
    "ghost": {"name": "もじしき亡霊", "kind": "ghost"},
    "knight": {"name": "マイナスナイト", "kind": "knight"},
    "wizard": {"name": "ホウテイシキ魔導士", "kind": "wizard"},
    "dragon": {"name": "ルートドラゴン", "kind": "dragon"},
}


def _gen_boss_lv0(rng: random.Random) -> dict[str, Any]:
    cat = rng.choice(["kuku_div", "decimal", "fraction", "percent"])
    if cat == "kuku_div":
        monster = BOSS_MONSTERS["slime"]
        if rng.random() < 0.5:
            a, b = rng.randint(3, 9), rng.randint(3, 9)
            ans = a * b
            prompt = f"かけ算アタック！ ${a} \\times {b}$ は？"
            hint = f"{a} の段の九九を思い出そう！"
            expl = f"${a} \\times {b} = {ans}$ です。"
            traps = [f"${ans + a}$", f"${ans - a}$", f"${ans + b}$", f"${a + b}$"]
        else:
            b = rng.randint(3, 9)
            ans = rng.randint(3, 12)
            a = b * ans
            prompt = f"わり算アタック！ ${a} \\div {b}$ は？"
            hint = f"${b} \\times$ いくつ が ${a}$ になるかな？"
            expl = f"${b} \\times {ans} = {a}$ なので、${a} \\div {b} = {ans}$ です。"
            traps = [f"${ans + 1}$", f"${ans - 1}$", f"${ans + 2}$", f"${max(1, ans - 2)}$"]
        expected = f"${ans}$"
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k + 3}$")
        topic = "九九・わり算の基礎"
    elif cat == "decimal":
        monster = BOSS_MONSTERS["golem"]
        mode = rng.choice(["add", "sub", "mul"])
        if mode == "add":
            a10 = rng.randint(12, 68)
            b10 = rng.randint(5, 45)
            ans10 = a10 + b10
            sa, sb, sans = _fmt_decimal_from_tenths(a10), _fmt_decimal_from_tenths(b10), _fmt_decimal_from_tenths(ans10)
            prompt = f"小数のたし算！ ${sa} + {sb}$ は？"
            hint = "小数点の位置をたてにそろえて足そう！"
            expl = f"${sa} + {sb} = {sans}$ です。"
            traps = [
                f"${_fmt_decimal_from_tenths(ans10 + 10)}$",
                f"${_fmt_decimal_from_tenths(max(1, ans10 - 10))}$",
                f"${_fmt_decimal_from_tenths(ans10 + 1)}$",
                f"${_fmt_decimal_from_tenths(ans10 + 2)}$",
            ]
            expected = f"${sans}$"
            choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${_fmt_decimal_from_tenths(ans10 + k * 3)}$")
        elif mode == "sub":
            b10 = rng.randint(6, 39)
            diff10 = rng.randint(5, 45)
            a10 = b10 + diff10
            sa, sb, sans = _fmt_decimal_from_tenths(a10), _fmt_decimal_from_tenths(b10), _fmt_decimal_from_tenths(diff10)
            prompt = f"小数のひき算！ ${sa} - {sb}$ は？"
            hint = "小数点をそろえて、くり下がりに気をつけてひこう！"
            expl = f"${sa} - {sb} = {sans}$ です。"
            traps = [
                f"${_fmt_decimal_from_tenths(diff10 + 10)}$",
                f"${_fmt_decimal_from_tenths(max(1, diff10 - 1))}$",
                f"${_fmt_decimal_from_tenths(diff10 + 1)}$",
                f"${_fmt_decimal_from_tenths(diff10 + 2)}$",
            ]
            expected = f"${sans}$"
            choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${_fmt_decimal_from_tenths(diff10 + k * 3)}$")
        else:
            a10 = rng.choice([2, 3, 4, 5, 6, 8, 12, 15, 25])
            b = rng.randint(2, 6)
            ans10 = a10 * b
            sa, sans = _fmt_decimal_from_tenths(a10), _fmt_decimal_from_tenths(ans10)
            prompt = f"小数のかけ算！ ${sa} \\times {b}$ は？"
            hint = f"まず整数どうし ${a10} \\times {b}$ を計算して、小数点を1けた左へ動かそう！"
            expl = f"${a10} \\times {b} = {ans10}$ の小数点を1けた動かして ${sans}$ です。"
            traps = [
                f"${_fmt_decimal_from_tenths(ans10 * 10)}$",
                f"${_fmt_decimal_from_tenths(ans10 + b)}$",
                f"${_fmt_decimal_from_tenths(max(1, ans10 - b))}$",
                f"${_fmt_decimal_from_tenths(ans10 + 10)}$",
            ]
            expected = f"${sans}$"
            choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${_fmt_decimal_from_tenths(ans10 + k * 2)}$")
        topic = "小数の計算"
    elif cat == "fraction":
        monster = BOSS_MONSTERS["slime"]
        pairs = [
            (Fraction(1, 2), Fraction(1, 4)),
            (Fraction(1, 2), Fraction(1, 6)),
            (Fraction(1, 3), Fraction(1, 6)),
            (Fraction(2, 3), Fraction(1, 6)),
            (Fraction(3, 4), Fraction(1, 4)),
            (Fraction(2, 5), Fraction(1, 5)),
            (Fraction(3, 5), Fraction(2, 5)),
            (Fraction(5, 6), Fraction(1, 6)),
            (Fraction(3, 4), Fraction(1, 2)),
            (Fraction(5, 6), Fraction(1, 3)),
            (Fraction(1, 2), Fraction(1, 3)),
        ]
        f1, f2 = rng.choice(pairs)
        if rng.random() < 0.65:
            ans = f1 + f2
            op = "+"
            verb = "たし算"
        else:
            if f1 < f2:
                f1, f2 = f2, f1
            ans = f1 - f2
            if ans == 0:
                ans = f1 + f2
                op = "+"
                verb = "たし算"
            else:
                op = "-"
                verb = "ひき算"
        expected = _fmt_frac(ans)
        lcm_d = math.lcm(f1.denominator, f2.denominator)
        n1 = f1.numerator * (lcm_d // f1.denominator)
        n2 = f2.numerator * (lcm_d // f2.denominator)
        prompt = f"分数の{verb}！ ${_fmt_frac_raw(f1)} {op} {_fmt_frac_raw(f2)}$ は？（約分まで）"
        hint = f"分母を {lcm_d} にそろえて（通分して）計算しよう！"
        expl = f"分母を ${lcm_d}$ に通分すると $\\frac{{{n1}}}{{{lcm_d}}} {op} \\frac{{{n2}}}{{{lcm_d}}} = \\frac{{{n1 + n2 if op == '+' else n1 - n2}}}{{{lcm_d}}} = {_fmt_frac_raw(ans)}$ です。"
        traps = [
            _fmt_frac(Fraction(f1.numerator + f2.numerator, f1.denominator + f2.denominator)),
            _fmt_frac(ans + Fraction(1, max(2, lcm_d))),
            _fmt_frac(abs(ans - Fraction(1, max(2, lcm_d))) + Fraction(1, 6)),
            _fmt_frac(ans + Fraction(1, 2)),
        ]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: _fmt_frac(ans + Fraction(k, 6)))
        topic = "分数のたし算・ひき算"
    else:
        monster = BOSS_MONSTERS["ghost"]
        base, pct = rng.choice([(100, 30), (200, 10), (200, 25), (200, 30), (300, 20), (400, 25), (500, 10), (500, 40), (800, 25), (1000, 15)])
        ans = (base * pct) // 100
        expected = f"${ans}$"
        prompt = f"割合の魔法！ ${base}$ の ${pct}\\%$ はいくつ？"
        hint = f"${pct}\\%$ は $\\frac{{{pct}}}{{100}}$ 倍することだよ！"
        expl = f"${base} \\times \\frac{{{pct}}}{{100}} = {ans}$ です。"
        traps = [f"${ans // 2 if ans > 10 else ans + 5}$", f"${ans * 2}$", f"${base - ans}$", f"${ans + 10}$"]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k * 10}$")
        topic = "割合・パーセントの基礎"

    return {
        "id": _uid("rpg"),
        "topic": topic,
        "prompt": prompt,
        "hint": hint,
        "explanation": expl,
        "expected": expected,
        "monster_name": monster["name"],
        "monster_kind": monster["kind"],
        "choices": choices,
        "answer_index": idx,
        "damage": 25,
    }


def _gen_boss_lv1(rng: random.Random) -> dict[str, Any]:
    cat = rng.choice(["signed_mix", "substitution", "linear_eq", "proportion_val"])
    if cat == "signed_mix":
        monster = BOSS_MONSTERS["knight"]
        a = rng.randint(-8, 8)
        b = rng.choice([-5, -4, -3, -2, 2, 3, 4, 5])
        c = rng.choice([-4, -3, -2, 2, 3, 4])
        ans = a + b * c
        expected = f"${ans}$"
        sb = f"+ ({b})" if b < 0 else f"+ {b}"
        prompt = f"四則混合斬り！ ${a} {sb} \\times {_fmt_signed_num(c)}$ は？"
        hint = "かけ算を先に計算してから、前の数とたし合わせよう！"
        expl = f"かけ算が先：${_fmt_signed_num(b)} \\times {_fmt_signed_num(c)} = {b*c}$。よって ${a} + {_fmt_signed_num(b*c)} = {ans}$ です。"
        traps = [f"${(a + b) * c}$", f"${a - b * c}$", f"${-ans}$", f"${ans + 2}$"]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k * 3}$")
        topic = "正負の四則混合"
    elif cat == "substitution":
        monster = BOSS_MONSTERS["ghost"]
        x = rng.choice([-5, -4, -3, -2, 2, 3, 4])
        a = rng.choice([-3, -2, 2, 3, 4])
        b = rng.choice([-7, -5, -3, 3, 5, 7])
        ans = a * x + b
        expected = f"${ans}$"
        expr = _fmt_linear_side(a, b)
        prompt = f"代入スペル！ $x = {x}$ のとき、${expr}$ の値は？"
        hint = f"$x$ のところに $({x})$ をかっこ付きで入れて計算しよう！"
        expl = f"${a} \\times {_fmt_signed_num(x)} {'+' if b > 0 else '-'} {abs(b)} = {a*x} {'+' if b > 0 else '-'} {abs(b)} = {ans}$ です。"
        traps = [f"${-a * x + b}$", f"${a * x - b}$", f"${-ans}$", f"${ans + 2}$"]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k * 2}$")
        topic = "文字式の値（代入）"
    elif cat == "linear_eq":
        monster = BOSS_MONSTERS["wizard"]
        sol = rng.choice([v for v in range(-7, 9) if v != 0])
        a = rng.randint(2, 6)
        b = rng.choice([v for v in range(-9, 10) if v != 0])
        c = a * sol + b
        expected = f"$x = {sol}$"
        eq = f"{_fmt_linear_side(a, b)} = {c}"
        prompt = f"方程式ブレイク！ ${eq}$ の解は？"
        hint = f"まず左辺の定数を右辺へ移項して、最後に {a} でわろう！"
        expl = f"${a}x = {c} {'-' if b > 0 else '+'} {abs(b)} = {c - b}$ → 両辺を ${a}$ でわって $x = {sol}$ です。"
        traps = [f"$x = {-sol}$", f"$x = {sol + 1}$", f"$x = {sol - 1}$", f"$x = {sol + 2}$"]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"$x = {sol + k + 2}$")
        topic = "一次方程式"
    else:
        monster = BOSS_MONSTERS["golem"]
        if rng.random() < 0.5:
            a = rng.choice([-4, -3, -2, 2, 3, 4, 5])
            x1 = rng.choice([-3, -2, 2, 3, 4])
            y1 = a * x1
            x2 = rng.choice([v for v in [-5, -4, 3, 4, 5, 6] if v != x1])
            ans = a * x2
            expected = f"${ans}$"
            prompt = f"$y$ は $x$ に比例し、$x = {x1}$ のとき $y = {y1}$。$x = {x2}$ のとき $y$ は？"
            hint = f"まず比例定数 $a = y \\div x = {y1} \\div {_fmt_signed_num(x1)}$ を求めよう！"
            expl = f"$a = {y1} \\div {_fmt_signed_num(x1)} = {a}$ より $y = {a}x$。$x = {x2}$ を代入して $y = {ans}$ です。"
            traps = [f"${-ans}$", f"${ans + a}$", f"${ans - a}$", f"${a + x2}$"]
        else:
            k = rng.choice([12, 18, 24, 36, -12, -24])
            divs = [d for d in (-6, -4, -3, -2, 2, 3, 4, 6) if k % d == 0]
            x1, x2 = rng.sample(divs, 2)
            y1 = k // x1
            ans = k // x2
            expected = f"${ans}$"
            prompt = f"$y$ は $x$ に反比例し、$x = {x1}$ のとき $y = {y1}$。$x = {x2}$ のとき $y$ は？"
            hint = "反比例では $x \\times y = a$ がいつでも一定だよ！"
            expl = f"比例定数 $a = {x1} \\times {_fmt_signed_num(y1)} = {k}$。よって $y = {k} \\div {_fmt_signed_num(x2)} = {ans}$ です。"
            traps = [f"${-ans}$", f"${ans + 2}$", f"${ans - 2}$", f"${k // x1}$"]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k2: f"${ans + k2 * 3}$")
        topic = "比例・反比例の式"

    return {
        "id": _uid("rpg"),
        "topic": topic,
        "prompt": prompt,
        "hint": hint,
        "explanation": expl,
        "expected": expected,
        "monster_name": monster["name"],
        "monster_kind": monster["kind"],
        "choices": choices,
        "answer_index": idx,
        "damage": 25,
    }


def _gen_boss_lv2(rng: random.Random) -> dict[str, Any]:
    cat = rng.choice(["simultaneous", "linear_func", "probability", "monomial"])
    if cat == "simultaneous":
        monster = BOSS_MONSTERS["wizard"]
        x = rng.randint(1, 7)
        y = rng.randint(1, 6)
        if rng.random() < 0.5:
            # x + y = s, x - y = d
            s = x + y
            d = x - y
            ask_var = rng.choice(["x", "y"])
            ans = x if ask_var == "x" else y
            prompt = f"連立魔法！ $x + y = {s},\\; x - y = {d}$ のとき、${ask_var}$ の値は？"
            hint = "2つの式をそのまま足すと $y$ が消えて $2x$ になるよ！"
            expl = f"2式を足すと $2x = {s + d} \\Rightarrow x = {x}$、$y = {s} - {x} = {y}$。よって ${ask_var} = {ans}$ です。"
        else:
            # 2x + y = c1, x + y = c2
            c1 = 2 * x + y
            c2 = x + y
            ask_var = rng.choice(["x", "y"])
            ans = x if ask_var == "x" else y
            prompt = f"連立魔法！ $2x + y = {c1},\\; x + y = {c2}$ のとき、${ask_var}$ の値は？"
            hint = "上の式から下の式をひくと $y$ が消えて $x$ が一発で出るよ！"
            expl = f"上の式 $-$ 下の式より $x = {c1} - {c2} = {x}$、$y = {c2} - {x} = {y}$。よって ${ask_var} = {ans}$ です。"
        expected = f"${ans}$"
        traps = [f"${y if ask_var == 'x' else x}$", f"${ans + 1}$", f"${max(0, ans - 1)}$", f"${ans + 2}$"]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k + 2}$")
        topic = "連立方程式"
    elif cat == "linear_func":
        monster = BOSS_MONSTERS["knight"]
        a = rng.choice([-3, -2, -1, 2, 3, 4])
        b = rng.choice([-5, -3, -2, 1, 2, 4, 5])
        x1 = rng.randint(1, 4)
        x2 = x1 + rng.randint(2, 4)
        y1 = a * x1 + b
        if rng.random() < 0.5:
            # Find y-intercept b given slope a and point (x1, y1)
            ans = b
            prompt = f"傾きが ${a}$ で、点 $({x1}, {y1})$ を通る一次関数の切片 $b$ は？"
            hint = f"$y = {a}x + b$ に $x = {x1}, y = {y1}$ を代入して $b$ を求めよう！"
            expl = f"${y1} = {a} \\times {x1} + b = {a * x1} + b$ より $b = {y1} - {a * x1} = {b}$ です。"
            traps = [f"${-b}$", f"${b + 2}$", f"${b - 2}$", f"${a}$"]
        else:
            # Increase in y when x increases from x1 to x2
            ans = a * (x2 - x1)
            eq = _fmt_graph_equation("linear", a, b)
            prompt = f"一次関数 {eq} で、$x$ が ${x1}$ から ${x2}$ まで増加するときの「$y$ の増加量」は？"
            hint = f"$y$ の増加量 $= (\\text{{変化の割合 }} a) \\times (x\\text{{ の増加量}})$ だよ！"
            expl = f"$x$ の増加量は ${x2} - {x1} = {x2 - x1}$。よって $y$ の増加量は ${a} \\times {x2 - x1} = {ans}$ です。"
            traps = [f"${a}$", f"${-ans}$", f"${ans + b}$", f"${x2 - x1}$"]
        expected = f"${ans}$"
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k * 2}$")
        topic = "一次関数"
    elif cat == "probability":
        monster = BOSS_MONSTERS["ghost"]
        scenarios = [
            ("1つのサイコロを1回投げるとき、偶数の目が出る確率は？", 3, 6, "偶数は 2, 4, 6 の3通り。全6通りなので"),
            ("1つのサイコロを1回投げるとき、3の倍数の目が出る確率は？", 2, 6, "3の倍数は 3, 6 の2通り。全6通りなので"),
            ("1つのサイコロを1回投げるとき、4以下の目が出る確率は？", 4, 6, "4以下は 1, 2, 3, 4 の4通り。全6通りなので"),
            ("1つのサイコロを1回投げるとき、5以上の目が出る確率は？", 2, 6, "5以上は 5, 6 の2通り。全6通りなので"),
            ("1つのサイコロを1回投げるとき、素数（2, 3, 5）の目が出る確率は？", 3, 6, "素数は 2, 3, 5 の3通り。全6通りなので"),
            ("赤玉3個・白玉5個が入った袋から1個引くとき、赤玉が出る確率は？", 3, 8, "全8個のうち赤玉は3個なので"),
            ("赤玉2個・青玉4個・黄玉2個が入った袋から1個引くとき、青玉が出る確率は？", 4, 8, "全8個のうち青玉は4個なので"),
            ("2枚のコインを同時に投げるとき、2枚とも表が出る確率は？", 1, 4, "(表,表)(表,裏)(裏,表)(裏,裏) の4通りのうち1通りなので"),
            ("2枚のコインを同時に投げるとき、1枚が表で1枚が裏になる確率は？", 2, 4, "(表,裏)と(裏,表)の2通り。全4通りなので"),
            ("大小2つのサイコロを投げるとき、目の和が7になる確率は？", 6, 36, "(1,6)(2,5)(3,4)(4,3)(5,2)(6,1)の6通り。全36通りなので"),
            ("大小2つのサイコロを投げるとき、同じ目（ゾロ目）が出る確率は？", 6, 36, "(1,1)〜(6,6)の6通り。全36通りなので"),
        ]
        q_text, num, den, reason = rng.choice(scenarios)
        ans = Fraction(num, den)
        expected = _fmt_frac(ans)
        prompt = f"確率の試練！ {q_text}"
        hint = "『あてはまる場合の数 ÷ すべての場合の数』を約分しよう！"
        expl = f"{reason} $\\frac{{{num}}}{{{den}}} = {_fmt_frac_raw(ans)}$ です。"
        cand_fracs = [
            Fraction(1, 2), Fraction(1, 3), Fraction(2, 3), Fraction(1, 4),
            Fraction(3, 4), Fraction(1, 6), Fraction(5, 6), Fraction(3, 8), Fraction(5, 8),
        ]
        rng.shuffle(cand_fracs)
        traps = [_fmt_frac(fr) for fr in cand_fracs if fr != ans]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: _fmt_frac(Fraction(1, k + 4)))
        topic = "確率の基礎"
    else:
        monster = BOSS_MONSTERS["golem"]
        a = rng.choice([-4, -3, -2, 2, 3, 4, 5])
        b = rng.choice([-4, -3, -2, 2, 3, 4])
        ans = a * b
        expected = f"${ans}x^2$"
        prompt = f"単項式アタック！ $({a}x) \\times ({b}x)$ は？"
        hint = "数字どうしをかけ算して、$x \\times x = x^2$ をつけよう！"
        expl = f"係数どうし ${a} \\times {_fmt_signed_num(b)} = {ans}$、文字は $x \\times x = x^2$ より {expected} です。"
        traps = [f"${ans}x$", f"${-ans}x^2$", f"${a + b}x^2$", f"${ans + 2}x^2$"]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k * 2}x^2$")
        topic = "単項式の乗法"

    return {
        "id": _uid("rpg"),
        "topic": topic,
        "prompt": prompt,
        "hint": hint,
        "explanation": expl,
        "expected": expected,
        "monster_name": monster["name"],
        "monster_kind": monster["kind"],
        "choices": choices,
        "answer_index": idx,
        "damage": 30,
    }


def _gen_boss_lv3(rng: random.Random) -> dict[str, Any]:
    cat = rng.choice(["sqrt_add", "sqrt_mul", "quad_eq", "expand", "quad_rate"])
    if cat == "sqrt_add":
        monster = BOSS_MONSTERS["dragon"]
        base = rng.choice([2, 3, 5])
        m1, m2 = rng.sample([1, 2, 3, 4, 5], 2)
        n1, n2 = m1 * m1 * base, m2 * m2 * base
        op = "+" if (rng.random() < 0.65 or m1 <= m2) else "-"
        res_m = m1 + m2 if op == "+" else m1 - m2
        expected = f"${_fmt_sqrt_raw(res_m, base)}$"
        prompt = f"ルート竜のブレス！ $\\sqrt{{{n1}}} {op} \\sqrt{{{n2}}}$ を簡単にすると？"
        hint = f"どちらも $a\\sqrt{{{base}}}$ の形に直してから計算しよう！"
        expl = f"$\\sqrt{{{n1}}} = {_fmt_sqrt_raw(m1, base)}$、$\\sqrt{{{n2}}} = {_fmt_sqrt_raw(m2, base)}$ なので、${_fmt_sqrt_raw(m1, base)} {op} {_fmt_sqrt_raw(m2, base)} = {_fmt_sqrt_raw(res_m, base)}$ です。"
        traps = [
            f"$\\sqrt{{{n1 + n2 if op == '+' else abs(n1 - n2)}}}$",
            f"${_fmt_sqrt_raw(res_m + 1, base)}$",
            f"${_fmt_sqrt_raw(max(1, res_m - 1), base)}$",
            f"${_fmt_sqrt_raw(res_m, base + 1)}$",
        ]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${_fmt_sqrt_raw(res_m + k + 1, base)}$")
        topic = "平方根の加法・減法"
    elif cat == "sqrt_mul":
        monster = BOSS_MONSTERS["dragon"]
        a, b = rng.choice([(2, 6), (3, 6), (2, 8), (3, 12), (2, 10), (3, 15), (6, 8), (6, 12)])
        prod = a * b
        outer, inner = _simplify_sqrt(prod)
        expected = f"${_fmt_sqrt_raw(outer, inner)}$"
        prompt = f"ルート乗法斬り！ $\\sqrt{{{a}}} \\times \\sqrt{{{b}}}$ を簡単にすると？"
        hint = "中身どうしをかけてから、2乗のペアを外へ出そう！"
        expl = f"$\\sqrt{{{a}}} \\times \\sqrt{{{b}}} = \\sqrt{{{prod}}} = {_fmt_sqrt_raw(outer, inner)}$ です。"
        traps = [
            f"${_fmt_sqrt_raw(outer + 1, inner)}$",
            f"${_fmt_sqrt_raw(max(1, outer - 1), inner)}$" if outer > 1 else f"$\\sqrt{{{a + b}}}$",
            f"$\\sqrt{{{a + b}}}$",
            f"${outer * inner}$",
        ]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${_fmt_sqrt_raw(outer + k + 1, inner)}$")
        topic = "平方根の乗法"
    elif cat == "quad_eq":
        monster = BOSS_MONSTERS["wizard"]
        r1, r2 = sorted(rng.sample([v for v in range(-6, 7) if v != 0], 2))
        b = -(r1 + r2)
        c = r1 * r2
        poly = _fmt_quadratic_monic_raw(b, c)
        expected = f"$x = {r1},\\; {r2}$"
        prompt = f"魔王の二次方程式！ ${poly} = 0$ の解は？"
        hint = f"左辺を因数分解して $(x - {r1})(x - {r2}) = 0$ の形にしよう！"
        fac = _fmt_factor_pair(-r1, -r2)
        expl = f"因数分解すると {fac} $= 0$ となるので、解は $x = {r1},\\; {r2}$ です。"
        traps = [
            f"$x = {-r2},\\; {-r1}$",
            f"$x = {r1},\\; {-r2}$",
            f"$x = {-r1},\\; {r2}$",
            f"$x = {r1 + 1},\\; {r2 + 1}$",
        ]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"$x = {r1 + k},\\; {r2 + k}$")
        topic = "二次方程式の解"
    elif cat == "expand":
        monster = BOSS_MONSTERS["knight"]
        p, q = sorted(rng.sample([v for v in range(-6, 7) if v != 0], 2))
        b = p + q
        c = p * q
        fac = _fmt_factor_pair(p, q)
        expected = f"${_fmt_quadratic_monic_raw(b, c)}$"
        prompt = f"乗法公式アタック！ {fac} を展開すると？"
        hint = "$(x + a)(x + b) = x^2 + (a + b)x + ab$ を使おう！"
        expl = f"和は ${p} + {_fmt_signed_num(q)} = {b}$、積は ${p} \\times {_fmt_signed_num(q)} = {c}$ より {expected} です。"
        traps = [
            f"${_fmt_quadratic_monic_raw(-b, c)}$",
            f"${_fmt_quadratic_monic_raw(b, -c)}$",
            f"${_fmt_quadratic_monic_raw(c, b)}$",
            f"${_fmt_quadratic_monic_raw(b + 2, c)}$",
        ]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${_fmt_quadratic_monic_raw(b + k, c + k)}$")
        topic = "乗法公式の展開"
    else:
        monster = BOSS_MONSTERS["dragon"]
        a = rng.choice([-2, -1, 1, 2, 3])
        x1 = rng.randint(1, 3)
        x2 = x1 + rng.randint(2, 4)
        ans = a * (x1 + x2)
        expected = f"${ans}$"
        eq = _fmt_graph_equation("quadratic", a, 0)
        prompt = f"関数 {eq} で、$x$ が ${x1}$ から ${x2}$ まで増加するときの「変化の割合」は？"
        hint = "裏ワザ公式：変化の割合 $= a(p + q)$ で一発！"
        expl = f"$y = ax^2$ の変化の割合は $a(p + q) = {a} \\times ({x1} + {x2}) = {a} \\times {x1 + x2} = {ans}$ です。"
        traps = [f"${a * (x2 - x1)}$", f"${-ans}$", f"${a * x1 * x2}$", f"${ans + a}$"]
        choices, idx = _build_unique_str_choices(expected, traps, rng, fallback_fn=lambda k: f"${ans + k * 2}$")
        topic = "二次関数の変化の割合"

    return {
        "id": _uid("rpg"),
        "topic": topic,
        "prompt": prompt,
        "hint": hint,
        "explanation": expl,
        "expected": expected,
        "monster_name": monster["name"],
        "monster_kind": monster["kind"],
        "choices": choices,
        "answer_index": idx,
        "damage": 35,
    }


def _gen_boss_rpg(level: int, rng: random.Random) -> dict[str, Any]:
    if level == 0:
        return _gen_boss_lv0(rng)
    if level == 1:
        return _gen_boss_lv1(rng)
    if level == 2:
        return _gen_boss_lv2(rng)
    return _gen_boss_lv3(rng)


# ---------------------------------------------------------------------------
# Public Generator Dispatch
# ---------------------------------------------------------------------------

_GENERATORS = {
    "elevator": _gen_elevator,
    "balance": _gen_balance,
    "graph_shooter": _gen_graph_shooter,
    "algebra_drop": _gen_algebra_drop,
    "geometry_bridge": _gen_geometry_bridge,
    "boss_rpg": _gen_boss_rpg,
}


def generate_game_pack(
    game_id: str,
    level: int = 1,
    count: int = 10,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    """
    Generate `count` verified problems for `game_id` at `level` (0..3).
    Raises KeyError if `game_id` is unknown.
    """
    if game_id not in _GENERATORS:
        raise KeyError(f"Unknown game_id: {game_id}")
    lv = max(0, min(3, int(level)))
    n = max(1, min(50, int(count)))
    rng = random.Random(seed) if seed is not None else random.Random()
    gen_fn = _GENERATORS[game_id]

    problems: list[dict[str, Any]] = []
    recent_prompts: list[str] = []

    for _ in range(n):
        picked = None
        for _attempt in range(15):
            cand = gen_fn(lv, rng)
            if cand["prompt"] not in recent_prompts[-4:]:
                picked = cand
                break
            picked = cand
        assert picked is not None
        problems.append(picked)
        recent_prompts.append(picked["prompt"])

    return problems
