#!/usr/bin/env python3
"""
中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2) — 配布保護版 .exe 自動ビルダー
=============================================================================================
このスクリプトを実行すると、以下を全自動で行います:
  1. web/ 配下の全フロントエンド資産を暗号化バイナリ (assets.jma2) に封入
     → 配布先でフォルダを見てもHTML/CSS/JSの生ファイルは一切見えない！
     → user_data/ や admin_tools/ は絶対に封入しない！
  2. PROTECTED_RELEASE = True をビルド用コピーに焼き込み
     → 起動時ライセンス認証必須（JMA2.〜）・PC固有IDロック・期限＆時計巻き戻し検知・
       再配布ボタン封印・画面透かし＆コピー抑止が完全有効化！
  3. インディゴ(#4f46e5)＆ゴールド(#f59e0b)のカスタム 32x32 .ico アイコンを純Python生成し、
     PyInstaller (--onefile --noconsole) で単体実行ファイル JuniorHighMathArcadeVol2.exe をビルド！
     （arcade_engine と security 配下の全モジュールを漏れなく同梱）
  4. 配布専用フォルダ dist_release/ に .exe と利用者向けガイドだけを出力
     （秘密鍵ツール admin_tools/ や元ソース・セーブデータは絶対に混入させない！）
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, 'reconfigure'):
        try:
            _stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass

APP_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP_DIR))

from security import build_config  # noqa: E402
from security.asset_vault import VAULT_FILENAME, pack_assets_to_vault  # noqa: E402


def generate_jma2_ico(out_path: Path) -> None:
    """
    Pillow不要: インディゴ(#4f46e5) ＆ ゴールド(#f59e0b) の 32x32 RGBA .ico を純Python生成。
    丸角アーケードバッジにゴールド枠線、中央に白色の「M」とゴールドの「2」アクセントを描画。
    """
    w, h = 32, 32
    pixels = bytearray()

    TRANSPARENT = (0x00, 0x00, 0x00, 0x00)
    INDIGO = (0xE5, 0x46, 0x4F, 0xFF)       # #4f46e5 in BGRA
    INDIGO_DARK = (0xB8, 0x33, 0x3A, 0xFF)  # #3a33b8 shade
    GOLD = (0x0B, 0x9E, 0xF5, 0xFF)         # #f59e0b in BGRA
    CYAN = (0xF8, 0xBD, 0x38, 0xFF)         # #38bdf8 in BGRA
    WHITE = (0xFC, 0xFA, 0xF8, 0xFF)        # #f8fafc

    for y in range(h - 1, -1, -1):  # BMP bottom-up scanlines
        for x in range(w):
            dx = abs(x - 15.5)
            dy = abs(y - 15.5)

            corner_clip = (dx > 12.5 and dy > 12.5 and ((dx - 12.5) ** 2 + (dy - 12.5) ** 2) > 9.0)
            if dx > 14.5 or dy > 14.5 or corner_clip:
                color = TRANSPARENT
            else:
                inner_corner = (dx > 10.5 and dy > 10.5 and ((dx - 10.5) ** 2 + (dy - 10.5) ** 2) > 6.5)
                if dx > 12.5 or dy > 12.5 or inner_corner:
                    color = GOLD
                else:
                    color = INDIGO_DARK if y >= 21 else INDIGO

                    # Crisp white geometric 'M' (x: 6..20, y: 9..23)
                    is_m_left = (6 <= x <= 8 and 9 <= y <= 23)
                    is_m_right = (18 <= x <= 20 and 9 <= y <= 23)
                    is_m_diag_l = (8 <= x <= 13 and 9 <= y <= 18 and abs((y - 9) - (x - 8) * 1.45) <= 1.2)
                    is_m_diag_r = (13 <= x <= 18 and 9 <= y <= 18 and abs((y - 9) - (18 - x) * 1.45) <= 1.2)

                    # Arcade D-pad / star plus sparkle at upper right (x: 22..26, y: 7..11)
                    is_plus_h = (22 <= x <= 26 and y == 9)
                    is_plus_v = (x == 24 and 7 <= y <= 11)
                    # Bottom cyan arcade bar
                    is_bar = (7 <= x <= 24 and y == 25)

                    if is_m_left or is_m_right or is_m_diag_l or is_m_diag_r:
                        color = WHITE
                    elif is_plus_h or is_plus_v:
                        color = GOLD
                    elif is_bar:
                        color = CYAN

            pixels.extend(color)

    and_mask = bytes(((w + 31) // 32) * 4 * h)
    bih = struct.pack('<IiiHHIIiiII', 40, w, h * 2, 1, 32, 0, len(pixels) + len(and_mask), 0, 0, 0, 0)
    img_data = bih + bytes(pixels) + and_mask
    ico_hdr = struct.pack('<HHH', 0, 1, 1)
    ico_dir = struct.pack('<BBBBHHII', w, h, 0, 0, 1, 32, len(img_data), 6 + 16)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(ico_hdr + ico_dir + img_data)


def discover_package_modules(stage_dir: Path, package_name: str) -> list[str]:
    """指定パッケージ配下の全 .py モジュールを列挙して --hidden-import 漏れを防ぐ"""
    pkg_dir = stage_dir / package_name
    modules: list[str] = []
    if not pkg_dir.exists():
        return modules
    modules.append(package_name)
    for py_file in sorted(pkg_dir.rglob('*.py')):
        if '__pycache__' in py_file.parts:
            continue
        rel = py_file.relative_to(stage_dir).with_suffix('')
        parts = list(rel.parts)
        if parts[-1] == '__init__':
            parts = parts[:-1]
        mod_name = '.'.join(parts)
        if mod_name and mod_name not in modules:
            modules.append(mod_name)
    return modules


def main():
    parser = argparse.ArgumentParser(
        description='中学数学ゲームアーケード Vol.2 保護済み単体 .exe ビルドツール'
    )
    parser.add_argument(
        '--name',
        default='JuniorHighMathArcadeVol2',
        help='出力実行ファイル名 (既定: JuniorHighMathArcadeVol2)',
    )
    parser.add_argument('--console', action='store_true', help='デバッグ用にコンソール窓を表示する')
    parser.add_argument('--anti-copy-off', action='store_true', help='ブラウザ右クリック/選択抑止をOFFにする')
    args = parser.parse_args()

    print('=' * 72)
    print('  中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2)')
    print('  配布保護版 .exe 自動ビルド開始')
    print('=' * 72)

    if 'DEFAULT-MASTER-SECRET' in build_config.MASTER_SECRET:
        print('⚠️ 警告: MASTER_SECRET が初期値のままです！')
        print('   本番配布前に `3_license_manager.bat` で')
        print('   あなた専用の秘密鍵を作成しておくことを強くおすすめします。\n')

    stage_dir = Path(tempfile.mkdtemp(prefix='jma2_exe_build_'))
    try:
        # 1. Copy ONLY runtime code (NEVER admin_tools/, user_data/, tests/, docs/)
        shutil.copy2(APP_DIR / 'app.py', stage_dir / 'app.py')
        shutil.copytree(
            APP_DIR / 'arcade_engine',
            stage_dir / 'arcade_engine',
            ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo'),
        )
        shutil.copytree(
            APP_DIR / 'security',
            stage_dir / 'security',
            ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo'),
        )

        # 2. Bake PROTECTED_RELEASE = True into staged security/build_config.py
        cfg_file = stage_dir / 'security' / 'build_config.py'
        cfg_txt = cfg_file.read_text(encoding='utf-8')
        cfg_txt = re.sub(r'^PROTECTED_RELEASE\s*=\s*(?:True|False)', 'PROTECTED_RELEASE = True', cfg_txt, flags=re.M)
        if args.anti_copy_off:
            cfg_txt = re.sub(r'^ANTI_COPY_UI\s*=\s*(?:True|False)', 'ANTI_COPY_UI = False', cfg_txt, flags=re.M)
        cfg_file.write_text(cfg_txt, encoding='utf-8')

        # 3. Encrypt web/ into assets.jma2 (NEVER user_data/ or admin_tools/)
        vault_out = stage_dir / VAULT_FILENAME
        f_cnt, v_size, _packed_list = pack_assets_to_vault(
            APP_DIR,
            vault_out,
            secret=build_config.MASTER_SECRET,
        )
        print(f'[1/3] Webアセット暗号化完了: {f_cnt}ファイル → {VAULT_FILENAME} ({v_size / 1024:.1f} KB)')
        print('      ※ user_data/（セーブデータ・ライセンス）および admin_tools/ は完全除外済みです。')

        # 4. Generate custom indigo & gold 32x32 .ico icon
        ico_path = stage_dir / 'app_icon.ico'
        generate_jma2_ico(ico_path)

        # 5. Collect all hidden imports for arcade_engine and security
        hidden_imports = []
        for pkg in ('arcade_engine', 'security'):
            hidden_imports.extend(discover_package_modules(stage_dir, pkg))

        sep = ';' if os.name == 'nt' else ':'
        pyi_cmd = [
            sys.executable, '-m', 'PyInstaller',
            '--noconfirm',
            '--clean',
            '--onefile',
            '--name', args.name,
            '--icon', str(ico_path),
            '--add-data', f'{vault_out}{sep}.',
            '--paths', str(stage_dir),
            '--collect-submodules', 'arcade_engine',
            '--collect-submodules', 'security',
        ]
        for mod in hidden_imports:
            pyi_cmd.extend(['--hidden-import', mod])
        pyi_cmd.extend([
            '--distpath', str(stage_dir / 'dist'),
            '--workpath', str(stage_dir / 'build'),
            '--specpath', str(stage_dir),
            str(stage_dir / 'app.py'),
        ])
        if not args.console:
            pyi_cmd.insert(4, '--noconsole')

        print(f'[2/3] PyInstaller で単体実行ファイル ({args.name}) をビルド中...')
        print('      同梱モジュール: ' + ', '.join(hidden_imports))
        subprocess.run(pyi_cmd, check=True)

        # 6. Prepare clean dist_release/ folder
        release_dir = APP_DIR / 'dist_release'
        release_dir.mkdir(parents=True, exist_ok=True)
        exe_ext = '.exe' if os.name == 'nt' else ''
        built_bin = stage_dir / 'dist' / f'{args.name}{exe_ext}'
        target_bin = release_dir / f'{args.name}{exe_ext}'
        shutil.copy2(built_bin, target_bin)

        guide = release_dir / '起動とライセンス認証ガイド.txt'
        guide.write_text(
            '==================================================================\n'
            '  中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2)\n'
            '  ご利用・ライセンス認証ガイド\n'
            '==================================================================\n\n'
            f'1. {args.name}{exe_ext} をダブルクリックして起動してください。\n'
            '   （自動でブラウザが開きます。初回は起動に数秒かかります）\n\n'
            '2. 初回起動時は「ライセンス認証画面」が表示されます。\n'
            '   - 発行されたライセンスキー（JMA2.〜）を入力して「認証する」を押してください。\n'
            '   - PC専用キーの発行が必要な場合は、画面に表示される「端末ID (PC-XXXX-...)」を\n'
            '     管理者（先生）へお知らせください。\n\n'
            '3. 注意事項:\n'
            '   - 本アプリは端末固有ライセンスおよび利用期限で保護されています。\n'
            '   - 別のPCへコピーしても起動できません。\n'
            '   - セーブデータ（コイン・ガチャ・ランキング）は同フォルダ内の user_data に保存されます。\n',
            encoding='utf-8',
        )

        print('\n' + '=' * 72)
        print('  ✅ 配布保護版 実行ファイルのビルドが完了しました！')
        print('=' * 72)
        print(f'  出力ファイル : {target_bin}')
        print(f'  配布フォルダ : {release_dir}')
        print('  ※ dist_release/ の中身だけを配布してください。')
        print('  ※ admin_tools/ と security/build_config.py は絶対に配布しないでください！')
        print('=' * 72)
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)


if __name__ == '__main__':
    main()
