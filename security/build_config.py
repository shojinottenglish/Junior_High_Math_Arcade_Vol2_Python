"""
中学数学ゲームアーケード Vol.2 (Junior High Math Arcade Vol.2) — ビルド＆ライセンス設定
========================================================================================
※ 他人へ配布する .exe をビルドする際、admin_tools/build_protected_exe.py が
  この設定（特に MASTER_SECRET と PROTECTED_RELEASE = True）を自動で焼き込みます。
※ MASTER_SECRET は絶対に配布先へ公開しないでください！
"""

# 配布ビルド識別子（アプリごとに固有のローカルアンカー名に使用）
APP_BUILD_ID = 'jma_vol2_v1'

# True にするとライセンス未認証時の強制ロック・コピー抑止・再配布ボタン封印が有効化されます
# （通常開発時は False。コマンド引数 --protected または .exe 配布ビルド時に True）
PROTECTED_RELEASE = False

# 暗号署名・暗号化パック用のマスター秘密鍵（配布ビルド前に license_manager.py で固有鍵へ変更可能）
MASTER_SECRET = 'JMA2-DEFAULT-MASTER-SECRET-CHANGE-BEFORE-PUBLIC-RELEASE-2026'

# 配布時のブラウザ保護オプション（右クリック・Ctrl+S/U/P・教材テキスト選択の抑止）
ANTI_COPY_UI = True

# 画面透かし（ウォーターマーク）表示（登録者名・ライセンスID・端末IDを薄く表示）
ENABLE_WATERMARK = True

# 失効済みライセンスID一覧（特定の流出キーを次回ビルドで無効化したい場合に追記）
REVOKED_LICENSE_IDS: list[str] = []

# 任意のオンライン失効チェックURL（オフライン教室利用では空のままにしてください）
ONLINE_REVOCATION_URL = ''
