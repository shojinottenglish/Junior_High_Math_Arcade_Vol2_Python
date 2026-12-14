# Junior High Math Arcade Vol.2 — Architecture & Interface Contract

This document defines the exact API, data, and game-module contract shared by all Swarm agents building **中学数学ゲームアーケード Vol.2 (`Junior_High_Math_Arcade_Vol2_Python`)**.

---

## 1. Directory Layout

```
Junior_High_Math_Arcade_Vol2_Python/
├── app.py                        # Zero-dependency Python HTTP server (default port 8795)
├── arcade_engine/
│   ├── __init__.py
│   ├── game_problems.py          # Problem & mini-lesson generator for all 6 games (Lv.0–Lv.3)
│   └── gacha_catalog.py          # 24 collectible math characters + gacha logic
├── security/                     # Protected distribution kit (JMA2. prefix, assets.jma2)
├── admin_tools/                  # License manager + JuniorHighMathArcadeVol2.exe builder
├── scripts/
│   └── setup_portable_python.ps1
├── tests/
│   └── test_all.py               # Automated full verification suite
├── user_data/                    # Local progress.json (auto-created, gitignored)
└── web/
    ├── index.html
    ├── styles/arcade.css
    └── js/
        ├── math_render.js        # Offline LaTeX-like math renderer
        ├── sound_fx.js           # Web Audio API retro/pop SFX engine
        ├── license_ui.js         # JMA2 license modal & lock gate
        ├── game_elevator.js      # Game 1: プラス・マイナスエレベーター
        ├── game_balance.js       # Game 2: バランス天秤マジック
        ├── game_graph_shooter.js # Game 3: グラフ・レーザーシューター
        ├── game_algebra_drop.js  # Game 4: どうるいこう・ブロック合体＆因数分解
        ├── game_geometry_bridge.js # Game 5: かくど＆ピタゴラス・ブリッジ
        ├── game_boss_rpg.js      # Game 6: ルート＆計算ダンジョン・ボスバトル
        └── app.js                # Arcade Lobby, Mini-Lesson, Game Host, Gacha, Revenge, Leaderboard
```

---

## 2. Game IDs & Difficulty Levels

| Game ID | Japanese Title | Target Math Domain | Window Global |
| --- | --- | --- | --- |
| `elevator` | プラス・マイナスエレベーター | 正負の数・絶対値・加減乗除 | `window.MathGameElevator` |
| `balance` | バランス天秤マジック | 一次方程式・移項・かっこ・係数割り | `window.MathGameBalance` |
| `graph_shooter` | グラフ・レーザーシューター | 座標・比例・一次関数・放物線 $y=ax^2$ | `window.MathGameGraphShooter` |
| `algebra_drop` | どうるいこう・ブロック合体 | 文字式・同類項・展開・因数分解 | `window.MathGameAlgebraDrop` |
| `geometry_bridge` | かくど＆ピタゴラス・ブリッジ | おうぎ形・平行線と角・多角形・円周角・三平方 | `window.MathGameGeometryBridge` |
| `boss_rpg` | ルート＆計算ダンジョン | 小学校の分数/小数〜四則・連立・平方根・二次方程式 | `window.MathGameBossRPG` |

Difficulty levels:
- `0`: **Lv.0 やりなおし基礎**（小学校の分数・小数・直感スタート）
- `1`: **Lv.1 中1基礎**
- `2`: **Lv.2 中2基礎**
- `3`: **Lv.3 中3・入試基礎**

---

## 3. Shared Game Module JS Contract (CRITICAL!)

Every game module (`game_elevator.js`, `game_balance.js`, `game_graph_shooter.js`, `game_algebra_drop.js`, `game_geometry_bridge.js`, `game_boss_rpg.js`) MUST expose a global object with the exact signature:

```js
window.MathGame<Name> = {
  mount(container, config, callbacks) {
    // container: HTMLElement to render the game inside
    // config: {
    //   gameId: string,
    //   level: 0 | 1 | 2 | 3,
    //   mode: "challenge" | "endless",  // challenge = fixed count (default 10), endless = play until 3 lives lost or quit
    //   problems: Array<ProblemObj>,    // fetched from /api/game/pack
    //   avatar: { id, name, icon, color } | null,
    //   renderMath: (str) => htmlString,
    //   sfx: window.ArcadeSFX,
    //   fetchMoreProblems: async () => Array<ProblemObj>  // for endless mode!
    // }
    // callbacks: {
    //   onFinish(summary): void
    //     // summary = {
    //     //   game_id: string,
    //     //   level: number,
    //     //   mode: string,
    //     //   score: number,
    //     //   max_combo: number,
    //     //   correct_count: number,
    //     //   total_count: number,
    //     //   mistakes: Array<{ id, prompt, expected, user_answer, hint, explanation, topic }>
    //     // }
    //   onExit(): void
    // }
    // MUST return a cleanup object: { destroy() { /* cancel rAF/timers/listeners */ } }
  }
};
```

---

## 4. Game Problem Pack Payloads (`GET /api/game/pack?game_id=...&level=0..3&count=10`)

Common fields on every problem in `problems[]`:
- `id`: unique string
- `topic`: short Japanese topic label (e.g. `"正負のたし算"`, `"移項の基本"`)
- `prompt`: readable question text (supports `$...$`)
- `hint`: gentle 1-sentence hint
- `explanation`: clear step-by-step explanation
- `expected`: canonical display answer string

Game-specific extra fields (so every game has rich native math mechanics!):

1. **`elevator`**:
   - `start_floor`: int (e.g. `-3`)
   - `operation_label`: string (e.g. `"+ 5"`, `"- (-4)"`, `"+ (-6)"`, `"× (-2)"`)
   - `target_floor`: int (exact answer floor, guaranteed within `[-12, 12]`)
   - `min_floor`: `-12`, `max_floor`: `12`
   - `choices`: array of 4 distinct ints including `target_floor`

2. **`balance`**:
   - `equation_display`: string (e.g. `"$2x + 3 = 11$"`)
   - `left_x`: int (coefficient of x on left, e.g. `2`), `left_c`: int (constant on left, e.g. `3`)
   - `right_x`: int (coefficient of x on right, e.g. `0` or `1`), `right_c`: int (constant on right, e.g. `11`)
   - `solution`: int (exact integer solution `x`)
   - `step_ops`: recommended guided steps list `[{ label, desc, delta_lx, delta_lc, delta_rx, delta_rc, divide_by }]`
   - `choices`: 4 distinct integer options (fallback quick-solve mode)

3. **`graph_shooter`**:
   - `func_type`: `"proportion"` | `"linear"` | `"quadratic"`
   - `target_a`: number (integer or `0.5` / `-0.5`, within `[-3, 3]`)
   - `target_b`: number (integer within `[-5, 5]`, `0` for proportion/quadratic)
   - `targets`: list of `[x, y]` integer coordinate points lying strictly on the curve inside `[-6, 6] × [-6, 6]` (2–3 targets!)
   - `equation_display`: e.g. `"$y = 2x - 1$"`
   - `a_options`: sorted array of allowed dial values for `a` (always includes `target_a`)
   - `b_options`: sorted array of allowed dial values for `b` (always includes `target_b`)

4. **`algebra_drop`**:
   - `submode`: `"combine"` (同類項合体) | `"factor"` (因数分解ペア探し)
   - For `"combine"`:
     - `terms`: list of `{ text, group: "x"|"y"|"const", coef: int }` (3–4 falling blocks to sort into lanes!)
     - `result_x`, `result_y`, `result_const`: target sums
     - `choices`: 4 expression strings including `expected`
   - For `"factor"`:
     - `poly_display`: e.g. `"$x^2 + 5x + 6$"`
     - `sum_b`: int (e.g. `5`), `prod_c`: int (e.g. `6`)
     - `root_p`: int (e.g. `2`), `root_q`: int (e.g. `3`) such that `p + q = sum_b`, `p * q = prod_c`
     - `number_pool`: 6–8 candidate integers including `root_p` and `root_q`

5. **`geometry_bridge`**:
   - `diagram_type`: `"parallel_angles"` | `"triangle_angle"` | `"polygon_sum"` | `"inscribed_angle"` | `"pythagoras"` | `"sector_arc"`
   - `diagram_params`: object with exact numeric parameters for SVG drawing (e.g. `{ known_angle: 55, rel: "alternate" }` or `{ a: 6, b: 8, ask: "c" }` or `{ central: 110 }` or `{ sides: 5 }`)
   - `choices`: 4 distinct answer strings (supports `$...$` like `"$5$"`, `"$4\\sqrt{2}$"`, `"$55^\\circ$"`, `"$6\\pi$"`)
   - `answer_index`: int `0..3`

6. **`boss_rpg`**:
   - `monster_name`: string (e.g. `"ブン数スライム"`, `"マイナスゴーレム"`, `"ルートドラゴン"`, `"カイノコウシキ魔王"`)
   - `monster_kind`: `"slime"` | `"golem"` | `"ghost"` | `"dragon"` | `"knight"` | `"wizard"`
   - `choices`: 4 distinct answer strings
   - `answer_index`: int `0..3`
   - `damage`: int (base damage on hit, e.g. `25`)

---

## 5. REST API Contract (`app.py`, default port `8795`)

| Method | Path | Description |
| --- | --- | --- |
| GET | `/api/health` | `{ok, version, edition: "arcade_vol2", games_count: 6, gacha_count: 24}` |
| GET | `/api/games` | Metadata + 30-second mini-lessons (Lv.0–Lv.3) for all 6 games |
| GET | `/api/game/pack?game_id=...&level=1&count=10` | Returns `{ok, game_id, level, mini_lesson, problems: [...]}` |
| GET | `/api/progress` | Full player progress (coins, xp, level, rank, streak, game_best_scores, unlocked_chars, active_avatar, revenge_bank, settings) |
| POST | `/api/progress/result` | Records game run, calculates rank (`S`/`A`/`B`/`C`), awards coins & XP, updates leaderboard & revenge bank |
| POST | `/api/progress/revenge/resolve` | Marks a revenge bank mistake as conquered (+bonus coins!) |
| POST | `/api/progress/settings` | Updates player name, theme (`light`/`dark`), mute, active_avatar |
| POST | `/api/progress/reset` | Resets local progress |
| GET | `/api/gacha/catalog` | Returns all 24 characters + player's owned IDs + coins |
| POST | `/api/gacha/pull` | Spends 100 coins, draws character (guaranteed new bias!), returns `{ok, character, is_new, refund_coins, coins}` |
| GET | `/api/leaderboard` | Top local classroom scores per game & overall |
| GET | `/api/license/status` | License status (`JMA2.` prefix) |
| POST | `/api/license/activate` / `deactivate` / `issue` | License management |
| GET | `/api/download-zip` | Portable ZIP download (blocked in `--protected` mode) |
