#!/bin/bash
cd "$(dirname "$0")"
echo "============================================================"
echo "  Junior High Math Arcade Vol.2 (中学数学ゲームアーケード Vol.2)"
echo "  ローカルサーバーを起動します..."
echo "============================================================"
if command -v python3 >/dev/null 2>&1; then
  python3 app.py "$@"
else
  echo "[ERROR] python3 が見つかりませんでした。Python 3.10以降をインストールしてください。"
  echo "https://www.python.org/downloads/"
  read -r -p "Enterキーを押すと閉じます..."
  exit 1
fi
