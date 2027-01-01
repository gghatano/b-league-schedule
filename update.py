#!/usr/bin/env python3
"""試合結果の更新: DAZNまとめページから games.csv を更新する

出典ページ（月別日程表9個、SSR HTML）を1回だけ取得し、全780試合を
パースして既存 games.csv と突き合わせる。

安全策:
  - 既存スコアの改変は行わない。新規に埋まった試合だけを取り込む。
    既存と食い違うスコアがあれば異常として報告し、書き込まない。
    取得側で既存スコアが欠けている場合は出典の反映遅延とみなし、
    既存スコアを保持して新規分だけを取り込む（警告を表示）。
  - 検証: 780試合、26チーム×60試合、チーム名が既知の26チームのみ、
    日付・対戦カードが既存と一致、新規スコアは過去日の試合のみ、
    スコアは妥当な範囲（0〜200、同点なし。不戦勝20-0は許容）。
  - --dry-run では取得・パース・検証・差分表示のみで書き込まない。
  - 取得失敗・パース異常時は非ゼロ終了し、games.csv に触らない。

使い方:
  python3 update.py --dry-run   # 差分確認のみ
  python3 update.py             # games.csv を更新（差分がある場合のみ）
  python3 update.py --html-file page.html   # 保存済みHTMLから（テスト用）

更新後は次を実行して再生成する（update.sh がまとめて行う）:
  python3 analyze.py && python3 forecast.py && python3 backtest.py \
      && python3 network.py && python3 make_html.py && python3 make_methods.py

注意: README とサイトの考察文には「○月○日時点」の数字が文章として
書かれている。データ更新時は考察・日付表記の見直しも必要。
そのため定期自動実行は「PR作成まで」とし、マージは人が行う運用を想定
（.github/workflows/update.yml）。
"""
import argparse
import csv
import os
import re
import sys
import time
import urllib.request
from collections import Counter
from datetime import date
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
DAZN_URL = ("https://www.dazn.com/ja-JP/news/"
            "%E3%83%90%E3%82%B9%E3%82%B1%E3%83%83%E3%83%88%E3%83%9C%E3%83%BC%E3%83%AB/"
            "bleague-premier-2026-2027-schedule-broadcast-standings/"
            "1gvkar426arrz1qipwvhq5bf9r")
USER_AGENT = ("Mozilla/5.0 (compatible; b-league-schedule/0.1; "
              "+https://github.com/gghatano/b-league-schedule)")

TEAMS = {
    "仙台89ERS", "群馬クレインサンダーズ", "アルバルク東京", "サンロッカーズ渋谷",
    "富山グラウジーズ", "レバンガ北海道", "千葉ジェッツ", "茨城ロボッツ",
    "宇都宮ブレックス", "川崎ブレイブサンダース", "横浜ビー・コルセアーズ",
    "秋田ノーザンハピネッツ", "アルティーリ千葉",
    "名古屋ダイヤモンドドルフィンズ", "広島ドラゴンフライズ", "京都ハンナリーズ",
    "三遠ネオフェニックス", "シーホース三河", "琉球ゴールデンキングス",
    "長崎ヴェルカ", "島根スサノオマジック", "滋賀レイクス",
    "信州ブレイブウォリアーズ", "神戸ストークス", "大阪エヴェッサ",
    "佐賀バルーナーズ",
}


class TableParser(HTMLParser):
    """HTML内の全<table>を行×セルのテキストとして取り出す。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self._table = None
        self._row = None
        self._cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag == "table" and self._table is not None:
            self.tables.append(self._table)
            self._table = None
        elif tag == "tr" and self._row is not None:
            if self._table is not None:
                self._table.append(self._row)
            self._row = None
        elif tag in ("td", "th") and self._cell is not None:
            if self._row is not None:
                self._row.append("".join(self._cell).strip())
            self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


DATE_RE = re.compile(r"(\d{1,2})月(\d{1,2})日")
SCORE_RE = re.compile(r"(\d{1,3})\s*-\s*(\d{1,3})")


def parse_dazn(html):
    """DAZNページHTMLから試合リスト [(date, home, away, hs, as_)] を返す。
    スコア未実施は hs=as_=None。日程表以外の表は列構成で除外する。"""
    parser = TableParser()
    parser.feed(html)
    games = []
    for table in parser.tables:
        for row in table:
            if len(row) < 3:
                continue
            # 日程表の列: 日時 | 対戦カード | 結果 | 配信
            date_m = DATE_RE.search(row[0])
            if not date_m or " vs " not in row[1]:
                continue
            month, day = int(date_m.group(1)), int(date_m.group(2))
            year = 2026 if month >= 9 else 2027
            home, away = [s.strip() for s in row[1].split(" vs ", 1)]
            score_m = SCORE_RE.search(row[2])
            if score_m:
                hs, as_ = int(score_m.group(1)), int(score_m.group(2))
            else:
                hs = as_ = None
            games.append((f"{year:04d}-{month:02d}-{day:02d}",
                          home, away, hs, as_))
    return games


def load_existing():
    path = os.path.join(HERE, "games.csv")
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    return [(r["date"], r["home"], r["away"],
             int(r["home_score"]) if r["home_score"] else None,
             int(r["away_score"]) if r["away_score"] else None)
            for r in rows]


def validate_and_merge(existing, fetched, today=None):
    """検証して (merged, new_games, problems, warnings) を返す。
    problems が空でなければ merged は None。"""
    today = today or date.today().isoformat()
    problems = []
    warnings = []
    if len(fetched) != 780:
        problems.append(f"取得試合数が780でない: {len(fetched)}")
    teams_seen = Counter()
    for _, h, a, _, _ in fetched:
        teams_seen[h] += 1
        teams_seen[a] += 1
    unknown = set(teams_seen) - TEAMS
    if unknown:
        problems.append(f"未知のチーム名: {sorted(unknown)}")
    bad_counts = {t: c for t, c in teams_seen.items() if c != 60}
    if bad_counts:
        problems.append(f"試合数が60でないチーム: {bad_counts}")

    existing_by_key = {}
    for g in existing:
        existing_by_key.setdefault(g[:3], []).append(g)
    fetched_by_key = {}
    for g in fetched:
        fetched_by_key.setdefault(g[:3], []).append(g)
    if set(existing_by_key) != set(fetched_by_key):
        only_old = set(existing_by_key) - set(fetched_by_key)
        only_new = set(fetched_by_key) - set(existing_by_key)
        problems.append(f"対戦カード集合が不一致: 既存のみ{len(only_old)}件 "
                        f"取得のみ{len(only_new)}件 例: "
                        f"{list(only_old)[:2]} {list(only_new)[:2]}")
        return None, [], problems, warnings

    merged = []
    new_games = []
    # 同一カード・同一日が複数ある場合に備え、キーごとに順序で対応付ける
    fetched_queues = {k: list(v) for k, v in fetched_by_key.items()}
    for g in existing:
        f = fetched_queues[g[:3]].pop(0)
        d, h, a, hs, as_ = g
        fhs, fas = f[3], f[4]
        if hs is not None:
            if fhs is None:
                warnings.append(
                    f"既存スコアが取得側に未反映（遅延とみなし保持）: {g}")
            elif (fhs, fas) != (hs, as_):
                problems.append(f"既存スコアと不一致: 既存{g} 取得{f}")
            merged.append(g)
        elif fhs is not None:
            if d > today:
                problems.append(f"未来日の試合にスコアがある: {f}")
            if fhs == fas:
                problems.append(f"同点スコア（あり得ない）: {f}")
            if not (0 <= fhs <= 200 and 0 <= fas <= 200):
                problems.append(f"スコアが範囲外: {f}")
            merged.append((d, h, a, fhs, fas))
            new_games.append((d, h, a, fhs, fas))
        else:
            merged.append(g)
    if problems:
        return None, new_games, problems, warnings
    return merged, new_games, problems, warnings


def fetch_html(attempts=3):
    """DAZNページを取得する。403等の場合は間隔を空けて再試行する。"""
    headers = {"User-Agent": USER_AGENT,
               "Accept-Language": "ja-JP,ja;q=0.9"}
    last_error = None
    for attempt in range(attempts):
        if attempt:
            wait = 20 * attempt
            print(f"{wait}秒待って再試行します（{attempt + 1}/{attempts}）...")
            time.sleep(wait)
        req = urllib.request.Request(DAZN_URL, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as e:  # HTTPError / URLError / timeout
            last_error = e
            print(f"取得試行{attempt + 1}回目失敗: {e}", file=sys.stderr)
    raise last_error


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true",
                    help="取得・検証・差分表示のみ（書き込まない）")
    ap.add_argument("--html-file", help="保存済みHTMLファイルから読む")
    args = ap.parse_args()

    if args.html_file:
        html = open(args.html_file, encoding="utf-8").read()
        print(f"HTMLファイルから読み込み: {args.html_file}")
    else:
        print("DAZNページを取得中（1リクエスト）...")
        try:
            html = fetch_html()
        except Exception as e:
            print(f"取得失敗: {e}", file=sys.stderr)
            return 1
        print(f"取得完了: {len(html)}文字")

    fetched = parse_dazn(html)
    played_fetched = sum(1 for g in fetched if g[3] is not None)
    print(f"パース結果: {len(fetched)}試合（スコア入り{played_fetched}試合）")

    existing = load_existing()
    played_existing = sum(1 for g in existing if g[3] is not None)
    print(f"既存games.csv: {len(existing)}試合"
          f"（スコア入り{played_existing}試合）")

    merged, new_games, problems, warnings = validate_and_merge(
        existing, fetched)
    for w in warnings:
        print(f"警告: {w}")
    if problems:
        print("\n検証で問題が見つかりました。games.csvは変更しません:")
        for p in problems[:20]:
            print(f"  - {p}")
        return 1
    print("検証OK（780試合・26チーム×60・既存スコア改変なし）")

    if not new_games:
        print("新規に埋まった試合はありません。更新不要です。")
        return 0
    print(f"\n新規{len(new_games)}試合:")
    for d, h, a, hs, as_ in new_games:
        print(f"  {d} {h} {hs}-{as_} {a}")

    if args.dry_run:
        print("\n--dry-run のため書き込みません。")
        return 0

    path = os.path.join(HERE, "games.csv")
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "home", "away", "home_score", "away_score"])
        for d, h, a, hs, as_ in merged:
            w.writerow([d, h, a,
                        "" if hs is None else hs,
                        "" if as_ is None else as_])
    print(f"\ngames.csv を更新しました（スコア入り"
          f"{played_existing + len(new_games)}試合）。")
    print("次に ./update.sh の再生成ステップ、または手動で:")
    print("  python3 analyze.py && python3 forecast.py && python3 backtest.py"
          " && python3 network.py && python3 make_html.py"
          " && python3 make_methods.py")
    print("README/サイトの考察文の日付・数字の見直しも忘れずに。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
