# Junior High Math Arcade Vol.2.5 — 10-Game Expansion Contract

This contract defines the exact payloads and module interfaces for expanding Vol.2 from 6 games to **10 Original Math Games** + **Inverse Proportion & Construction/Congruence stages** + **Full 22-Chapter Curriculum-to-Game Map**.

---

## 1. All 10 Game IDs & Window Globals

Existing 6 games (KEEP 100% intact, with 2 stage additions):
1. `elevator` -> `window.MathGameElevator`
2. `balance` -> `window.MathGameBalance`
3. `graph_shooter` -> `window.MathGameGraphShooter` (**ADD** `func_type: "inverse"` for 反比例 $y = \frac{a}{x}$)
4. `algebra_drop` -> `window.MathGameAlgebraDrop`
5. `geometry_bridge` -> `window.MathGameGeometryBridge` (**ADD** `diagram_type: "construction"` and `"congruence_similarity"`)
6. `boss_rpg` -> `window.MathGameBossRPG`

New 4 games:
7. `double_balance` -> `window.MathGameDoubleBalance` (**⚖️ ダブル天秤：連立方程式パズル**)
8. `prob_treasure` -> `window.MathGameProbTreasure` (**🎲 トレジャー確率＆標本ラボ**)
9. `data_detective` -> `window.MathGameDataDetective` (**📊 データ探偵：代表値＆箱ひげミステリー**)
10. `solid_factory` -> `window.MathGameSolidFactory` (**🧊 立体クラフト＆相似ファクトリー**)

---

## 2. Exact Problem Payloads for New 4 Games & 2 New Stages

### A. `graph_shooter` — New `func_type: "inverse"` (反比例)
- `func_type`: `"inverse"`
- `target_a`: integer in `[-6, -4, -3, -2, 2, 3, 4, 6]`
- `target_b`: `0`
- `targets`: 2–3 integer points `[x, y]` with `x != 0`, `x * y == target_a`, and both in `[-6, 6]` (e.g., for `a=6`: `[[2, 3], [3, 2], [-2, -3]]`)
- `equation_display`: e.g. `"$y = \\frac{6}{x}$"`
- `a_options`: sorted list containing `target_a` (e.g. `[-6, -4, -3, -2, 2, 3, 4, 6]`)
- `b_options`: `[0]`

### B. `geometry_bridge` — New `diagram_type`s
- `diagram_type: "construction"`:
  - `diagram_params`: `{ kind: "perp_bisector" | "angle_bisector" | "perp_from_point", label: string }`
  - `choices`: 4 distinct Japanese/math strings, `answer_index: 0..3`, `expected == choices[answer_index]`
- `diagram_type: "congruence_similarity"`:
  - `diagram_params`: `{ mode: "congruence" | "right_congruence" | "similarity", condition_code: "SSS"|"SAS"|"ASA"|"RHS"|"RHA"|"AA"|"SIM_SAS"|"SIM_SSS", marks: object }`
  - `choices`: 4 distinct condition strings, `answer_index: 0..3`, `expected == choices[answer_index]`

### C. `double_balance` (⚖️ ダブル天秤：連立方程式パズル)
Each problem in `problems[]`:
- Common fields: `id`, `topic`, `prompt`, `hint`, `explanation`, `expected` (e.g. `"x = 3, y = 2"`)
- `eq1`: `{ a: int, b: int, c: int, display: string }` (representing $a x + b y = c$, e.g. `x + y = 5`)
- `eq2`: `{ a: int, b: int, c: int, display: string }` (representing $a x + b y = c$, e.g. `x - y = 1`)
- `sol_x`: int, `sol_y`: int (verified: `eq1.a*sol_x + eq1.b*sol_y == eq1.c` and `eq2.a*sol_x + eq2.b*sol_y == eq2.c`)
- `item_x_label`: string (e.g. `"🍎 x"`), `item_y_label`: string (e.g. `"🍊 y"`)
- `elim_step`: `{ op_label: string, op_desc: string, result_var: "x"|"y", result_coef: int, result_rhs: int, result_val: int, result_display: string }`
  - Example: `{ op_label: "式① ＋ 式② で y を消す！", op_desc: "y と -y を足すと 0 になるよ", result_var: "x", result_coef: 2, result_rhs: 6, result_val: 3, result_display: "$2x = 6 \\rightarrow x = 3$" }`
- `choices`: 4 distinct strings like `"x = 3, y = 2"` (including `expected`), `answer_index: 0..3`

### D. `prob_treasure` (🎲 トレジャー確率＆標本ラボ)
Each problem in `problems[]`:
- Common fields: `id`, `topic`, `prompt`, `hint`, `explanation`, `expected`
- `submode`: `"dice"` | `"marble"` | `"coin"` | `"sampling"`
- `visual_params`:
  - `"dice"`: `{ num_dice: 1|2, condition_desc: string, favorable: int, total: int, highlight_cells: Array<[r, c]> }` (for 2 dice, 1-indexed pairs `[1..6, 1..6]`)
  - `"marble"`: `{ red: int, blue: int, yellow: int, target_color: "red"|"blue"|"yellow", draw_count: 1|2 }`
  - `"coin"`: `{ flips: 2|3, target_desc: string, favorable: int, total: int }`
  - `"sampling"`: `{ tagged_total: int, caught: int, tagged_in_caught: int, estimated_pop: int }` (exact integer: `tagged_total * caught / tagged_in_caught == estimated_pop`)
- `choices`: 4 distinct strings (supports `$...$`, e.g. `"$\\frac{1}{6}$"`, `"$300$匹"`), `answer_index: 0..3`, `expected == choices[answer_index]`

### E. `data_detective` (📊 データ探偵：代表値＆箱ひげミステリー)
Each problem in `problems[]`:
- Common fields: `id`, `topic`, `prompt`, `hint`, `explanation`, `expected`
- `submode`: `"averages"` | `"histogram"` | `"boxplot"`
- `case_title`: string (e.g. `"事件ファイル #1：バスケ部シュート記録"`)
- `visual_params`:
  - `"averages"`: `{ values: Array<number>, ask: "mean"|"median"|"mode"|"range", unit: string }`
  - `"histogram"`: `{ bins: Array<{ label: string, count: number }>, total: int, ask_bin_idx: int, ask: "freq"|"rel_freq"|"mode_class" }`
  - `"boxplot"`: `{ min_v: number, q1: number, q2: number, q3: number, max_v: number, values: Array<number>, ask: "q1"|"q2"|"q3"|"iqr"|"range"|"max", unit: string }`
- `choices`: 4 distinct strings, `answer_index: 0..3`, `expected == choices[answer_index]`

### F. `solid_factory` (🧊 立体クラフト＆相似ファクトリー)
Each problem in `problems[]`:
- Common fields: `id`, `topic`, `prompt`, `hint`, `explanation`, `expected`
- `submode`: `"prism"` | `"cylinder"` | `"pyramid"` | `"cone"` | `"sphere"` | `"sim_ratio"`
- `visual_params`:
  - `"prism"`: `{ base_w: int, base_d: int, height: int, ask: "volume"|"surface" }`
  - `"cylinder"`: `{ radius: int, height: int, ask: "volume"|"surface" }`
  - `"pyramid"`: `{ base_side: int, height: int, ask: "volume" }` (base_side^2 * height divisible by 3)
  - `"cone"`: `{ radius: int, height: int, slant: int, ask: "volume"|"lateral"|"surface" }`
  - `"sphere"`: `{ radius: int, ask: "volume"|"surface" }` (radius divisible by 3 for volume)
  - `"sim_ratio"`: `{ m: int, n: int, ask: "area_ratio"|"vol_ratio"|"area_val"|"vol_val", small_val: int }`
- `choices`: 4 distinct strings (supports `$...$` with `\pi`), `answer_index: 0..3`, `expected == choices[answer_index]`

---

## 3. Curriculum-to-Game Map (`GET /api/games` returns `curriculum_map`)

`GET /api/games` returns:
```json
{
  "ok": true,
  "games": [ ...10 games... ],
  "curriculum_map": [
    {
      "grade": 1,
      "grade_title": "中学1年（全7章）",
      "chapters": [
        { "chapter_num": 1, "title": "正の数と負の数", "game_id": "elevator", "level": 1, "tag": "⚡ エレベーター" },
        ...
      ]
    }
  ]
}
```
All 22 chapters across Grade 1 (7 chapters), Grade 2 (7 chapters), and Grade 3 (8 chapters) MUST be mapped to one of the 10 games with the best matching `level`!
