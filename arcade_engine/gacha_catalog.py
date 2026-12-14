"""
中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2)
数学キャラ＆アイテム ガチャ図鑑 (全24体: N×10 / R×8 / SR×4 / SSR×2)
"""
from __future__ import annotations

import copy
import random
from typing import Any

GACHA_COST = 100
DUPLICATE_REFUND = 30

RARITY_WEIGHTS: dict[str, float] = {
    "N": 54.0,
    "R": 30.0,
    "SR": 12.0,
    "SSR": 4.0,
}

RARITY_ORDER = ("N", "R", "SR", "SSR")

GACHA_CHARACTERS: list[dict[str, Any]] = [
    # ------------------------------------------------------------------
    # N (Normal) — 10 characters
    # ------------------------------------------------------------------
    {
        "id": "zero_spirit",
        "name": "ゼロの精霊",
        "rarity": "N",
        "icon": "🫧",
        "color": "#38bdf8",
        "title": "すべての出発点",
        "cheer_quote": "ゼロから始めればOK！1歩すすむだけで大勝利だよ！",
        "math_trivia": "0は「何もない」だけでなく、プラスとマイナスのど真ん中の基準点なんだよ。",
    },
    {
        "id": "plus_boy",
        "name": "プラスボーイ",
        "rarity": "N",
        "icon": "➕",
        "color": "#f97316",
        "title": "前向きエレベーター隊員",
        "cheer_quote": "どんどん上へあがっていこう！きみのスコアもプラス上昇中！",
        "math_trivia": "たし算は順番を入れかえても答えが同じになる「交換法則」があるよ。",
    },
    {
        "id": "minus_knight",
        "name": "マイナスナイト",
        "rarity": "N",
        "icon": "🛡️",
        "color": "#6366f1",
        "title": "地下階の守護騎士",
        "cheer_quote": "マイナス×マイナスはプラス！ピンチをチャンスに変えるのだ！",
        "math_trivia": "マイナスを引くことは「反対の反対」だから、プラスをたすのと同じになるよ。",
    },
    {
        "id": "fraction_slime",
        "name": "ぶんすうスライム",
        "rarity": "N",
        "icon": "🍰",
        "color": "#ec4899",
        "title": "ホールケーキ分割名人",
        "cheer_quote": "分母をそろえれば怖くないよ！約分するとスッキリ変身するぷる！",
        "math_trivia": "どんな分数も分子と分母を同じ数でわって簡単にする「約分」ができるよ。",
    },
    {
        "id": "decimal_penguin",
        "name": "しょうすうペンギン",
        "rarity": "N",
        "icon": "🐧",
        "color": "#0ea5e9",
        "title": "小数点パトロール",
        "cheer_quote": "小数点の位置をピシッとそろえよう！それだけでミス激減だペン！",
        "math_trivia": "0.5 = 1/2、0.25 = 1/4 と覚えておくと計算スピードがぐんと上がるよ。",
    },
    {
        "id": "kuku_cat",
        "name": "九九にゃんこ",
        "rarity": "N",
        "icon": "🐱",
        "color": "#f59e0b",
        "title": "リズム暗算の達人",
        "cheer_quote": "リズムよくサクサク解こうにゃ！ミスしてもすぐやり直せばOKにゃ！",
        "math_trivia": "9の段の答えは、十の位と一の位をたすと必ず9になる不思議があるよ。",
    },
    {
        "id": "kakko_turtle",
        "name": "かっこガードガメ",
        "rarity": "N",
        "icon": "🐢",
        "color": "#10b981",
        "title": "計算の順番マスター",
        "cheer_quote": "かっこ()の中とかけ算・わり算が最優先！あわてずじっくりいこう！",
        "math_trivia": "かかっこの前にマイナスがついたら、中の符号がぜんぶひっくり返るよ。",
    },
    {
        "id": "percent_bee",
        "name": "パーセントみつばち",
        "rarity": "N",
        "icon": "🐝",
        "color": "#eab308",
        "title": "わりあいハンター",
        "cheer_quote": "10%は10分の1！まずは10%を見つければ割合はかんたんだブーン！",
        "math_trivia": "パーセント(%)の記号は「100ぶんの(per cent)」の文字が変化して生まれたよ。",
    },
    {
        "id": "compass_fox",
        "name": "コンパスきつね",
        "rarity": "N",
        "icon": "🦊",
        "color": "#fb7185",
        "title": "まんまる作図職人",
        "cheer_quote": "コンパスひとつで正確な円も垂直二等分線も描けるコン！",
        "math_trivia": "円の中心から円周までの距離（半径）はどこを測ってもぜんぶ同じ長さだよ。",
    },
    {
        "id": "ruler_dog",
        "name": "じょうぎワンコ",
        "rarity": "N",
        "icon": "🐶",
        "color": "#14b8a6",
        "title": "まっすぐ直線ボーイ",
        "cheer_quote": "2つの点が決まれば直線は1本にビシッと決まるワン！",
        "math_trivia": "三角形の3つの内角をぜんぶたすと、どんな形でも必ず180°になるよ。",
    },
    # ------------------------------------------------------------------
    # R (Rare) — 8 characters
    # ------------------------------------------------------------------
    {
        "id": "tenbin_mage",
        "name": "テンビン魔導士",
        "rarity": "R",
        "icon": "⚖️",
        "color": "#8b5cf6",
        "title": "等式バランスの守護者",
        "cheer_quote": "左右の皿に同じ操作をすればつり合いは崩れない！移項で符号チェンジ！",
        "math_trivia": "方程式の「移項」は、両辺から同じ数をひいたりたしたりする魔法の近道だよ。",
    },
    {
        "id": "pi_fairy",
        "name": "パイの妖精",
        "rarity": "R",
        "icon": "🥧",
        "color": "#f43f5e",
        "title": "無限小数の歌姫",
        "cheer_quote": "3.14のかわりに π を使えば計算が超ラクチンになるよ♪",
        "math_trivia": "円周率 π は 3.14159265… と規則なく永遠に続く無理数なんだよ。",
    },
    {
        "id": "slope_falcon",
        "name": "かたむきハヤブサ",
        "rarity": "R",
        "icon": "🦅",
        "color": "#2563eb",
        "title": "一次関数の空の王者",
        "cheer_quote": "右に1すすんで上下にa！切片bからスタートすればグラフは一撃だ！",
        "math_trivia": "一次関数 y = ax + b の a は直線の傾き、b は y軸と交わる切片を表すよ。",
    },
    {
        "id": "x_phantom",
        "name": "ミステリーX怪盗",
        "rarity": "R",
        "icon": "🎩",
        "color": "#4f46e5",
        "title": "未知数をあばく名探偵",
        "cheer_quote": "わからない数はとりあえず x と置け！正体を暴く瞬間が最高にクールだぜ！",
        "math_trivia": "未知数に x を使うようになったのは17世紀の数学者デカルトがきっかけだよ。",
    },
    {
        "id": "douruikou_robo",
        "name": "ドウルイコウ・ロボ",
        "rarity": "R",
        "icon": "🤖",
        "color": "#06b6d4",
        "title": "文字式合体マシーン",
        "cheer_quote": "同じ文字どうしをガシャンと合体！xとyと数字はしっかり仕分けせよ！",
        "math_trivia": "3x + 2x は 5x に合体できるけど、3x + 2y は文字が違うからそのままにするよ。",
    },
    {
        "id": "angle_owl",
        "name": "かくどフクロウ博士",
        "rarity": "R",
        "icon": "🦉",
        "color": "#0d9488",
        "title": "平行線Zの目の持ち主",
        "cheer_quote": "平行線を見つけたら『Z』の錯角と『F』の同位角を探すホウ！",
        "math_trivia": "n角形の内角の和は 180°×(n-2) で、外角の和は何角形でも常に360°だよ。",
    },
    {
        "id": "dice_rabbit",
        "name": "かくりつウサギ",
        "rarity": "R",
        "icon": "🎲",
        "color": "#d946ef",
        "title": "樹形図マジシャン",
        "cheer_quote": "ぜんぶで何通りあるか数えて分母にしよう！約分を忘れずにピョン！",
        "math_trivia": "サイコロ2個を振ったときの出目の組み合わせは全部で 6×6 = 36通りあるよ。",
    },
    {
        "id": "sector_dolphin",
        "name": "おうぎ形イルカ",
        "rarity": "R",
        "icon": "🐬",
        "color": "#0284c7",
        "title": "中心角サーファー",
        "cheer_quote": "おうぎ形は円の『中心角/360』のピザスライス！割合をかけるだけだよ！",
        "math_trivia": "おうぎ形の面積は 1/2 × 弧の長さ × 半径 でも一発で求められるんだよ。",
    },
    # ------------------------------------------------------------------
    # SR (Super Rare) — 4 characters
    # ------------------------------------------------------------------
    {
        "id": "pythagoras_knight",
        "name": "ピタゴラス騎士",
        "rarity": "SR",
        "icon": "⚔️",
        "color": "#f59e0b",
        "title": "直角三角形の英雄",
        "cheer_quote": "a² + b² = c²！3:4:5 や 5:12:13 の黄金比を覚えたら無敵の剣士だ！",
        "math_trivia": "三平方の定理には世界中に400通り以上の証明方法が存在するといわれているよ。",
    },
    {
        "id": "parabola_phoenix",
        "name": "放物線フェニックス",
        "rarity": "SR",
        "icon": "🔥",
        "color": "#ef4444",
        "title": "y=ax² の炎の翼",
        "cheer_quote": "y軸をはさんで左右対称に舞い上がれ！xが2倍ならyは4倍に羽ばたくぞ！",
        "math_trivia": "ボールを投げたときの軌道やパラボラアンテナの形もすべて放物線なんだよ。",
    },
    {
        "id": "root_dragon",
        "name": "ルートドラゴン",
        "rarity": "SR",
        "icon": "🐉",
        "color": "#16a34a",
        "title": "平方根の伝説竜",
        "cheer_quote": "2乗のペアができたらルートの外へ脱出だ！√12 = 2√3 の変身を使いこなせ！",
        "math_trivia": "√2 は約1.41421356（ひとよひとよにひとみごろ）でコピー用紙の縦横比にも使われているよ。",
    },
    {
        "id": "inscribed_angel",
        "name": "円周角の天使",
        "rarity": "SR",
        "icon": "🪽",
        "color": "#a855f7",
        "title": "半円90度の光の使い",
        "cheer_quote": "円周角は中心角のちょうど半分！直径の円周角はいつでも直角90°だよ✨",
        "math_trivia": "同じ弧の上に立つ円周角は、円周上のどこに点を動かしてもずっと同じ角度だよ。",
    },
    # ------------------------------------------------------------------
    # SSR (Super Super Rare) — 2 characters
    # ------------------------------------------------------------------
    {
        "id": "kainokoshiki_sage",
        "name": "カイノコウシキ賢者",
        "rarity": "SSR",
        "icon": "🧙",
        "color": "#eab308",
        "title": "あらゆる二次方程式を解く大賢者",
        "cheer_quote": "因数分解できなくても大丈夫！解の公式があればすべての二次方程式を制覇できるぞ！",
        "math_trivia": "二次方程式 ax²+bx+c=0 の解の公式は「平方完成」という変形から生まれるんだよ。",
    },
    {
        "id": "arcade_math_emperor",
        "name": "アーケード数理皇帝",
        "rarity": "SSR",
        "icon": "👑",
        "color": "#f97316",
        "title": "全6大ゲーム統括グランドマスター",
        "cheer_quote": "楽しむ心こそ最強の才能！きみはもう立派な中学数学マスターだ！！",
        "math_trivia": "数学の「発見する楽しさ」は小学校の計算から大学数学まですべて一本につながっているよ。",
    },
]

_CATALOG_BY_ID: dict[str, dict[str, Any]] = {c["id"]: c for c in GACHA_CHARACTERS}


def get_catalog() -> list[dict[str, Any]]:
    """Return a safe copy of all 24 collectible math characters."""
    return copy.deepcopy(GACHA_CHARACTERS)


def get_character_by_id(char_id: str | None) -> dict[str, Any] | None:
    if not char_id:
        return None
    item = _CATALOG_BY_ID.get(str(char_id))
    return copy.deepcopy(item) if item else None


def pull_gacha(
    owned_ids: list[str] | set[str],
    rng: random.Random | None = None,
) -> tuple[dict[str, Any], bool, int]:
    """
    Draw 1 character from the 24-character pool with guaranteed-new bias.
    Returns: (character_dict, is_new, refund_coins)
    """
    r = rng or random
    owned = set(owned_ids or [])

    # Step 1: Roll rarity using configured weights
    rarities = list(RARITY_ORDER)
    weights = [RARITY_WEIGHTS[k] for k in rarities]
    chosen_rarity = r.choices(rarities, weights=weights, k=1)[0]

    # Step 2: Guaranteed-new bias!
    # If the rolled rarity has no unowned characters left, 75% chance to pivot
    # to a rarity that still has unowned characters (preserving relative weights).
    unowned_all = [c for c in GACHA_CHARACTERS if c["id"] not in owned]
    pool_in_rarity = [c for c in GACHA_CHARACTERS if c["rarity"] == chosen_rarity]
    unowned_in_rarity = [c for c in pool_in_rarity if c["id"] not in owned]

    if unowned_all:
        if not unowned_in_rarity and r.random() < 0.75:
            avail_rarities = [k for k in rarities if any(c["rarity"] == k and c["id"] not in owned for c in GACHA_CHARACTERS)]
            avail_weights = [RARITY_WEIGHTS[k] for k in avail_rarities]
            chosen_rarity = r.choices(avail_rarities, weights=avail_weights, k=1)[0]
            pool_in_rarity = [c for c in GACHA_CHARACTERS if c["rarity"] == chosen_rarity]
            unowned_in_rarity = [c for c in pool_in_rarity if c["id"] not in owned]

        # Within the chosen rarity, strongly prefer unowned characters (85% chance when unowned exist)
        if unowned_in_rarity and (len(unowned_in_rarity) == len(pool_in_rarity) or r.random() < 0.85):
            picked = r.choice(unowned_in_rarity)
        else:
            picked = r.choice(pool_in_rarity)
    else:
        picked = r.choice(pool_in_rarity)

    is_new = picked["id"] not in owned
    refund = 0 if is_new else DUPLICATE_REFUND
    return copy.deepcopy(picked), is_new, refund
