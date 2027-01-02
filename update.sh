#!/usr/bin/env bash
# 試合結果の取り込みからサイト再生成までを一括実行する。
# 使い方: ./update.sh [--dry-run]
#   --dry-run: 取得・検証・差分表示のみ（games.csvも生成物も変更しない）
# 差分が取り込まれた場合は、README/サイト考察文の日付・数字の見直しを
# してからコミットすること。
set -euo pipefail
cd "$(dirname "$0")"

if [ "${1:-}" = "--dry-run" ]; then
  python3 update.py --dry-run
  exit 0
fi

python3 update.py
python3 analyze.py
python3 forecast.py
python3 backtest.py
python3 network.py
python3 past_seasons.py
python3 make_html.py
python3 make_methods.py
python3 make_teams.py
echo
echo "再生成完了。git diff で差分を確認し、考察文の日付・数字を"
echo "見直してからコミットしてください。"
