#!/usr/bin/env python3
"""試合結果の更新: B.LEAGUE公式サイトから games.csv を更新する

出典は公式の日程・結果ページ（bleague.jp/schedule/）。
「もっと見る」方式（data_format=json&index=N、20試合ずつ）で、
試合結果（fb=2）リストの末尾だけを取得する。既存 games.csv を
キャッシュとして使い、既存の実施済み試合と重なる直近40試合を
照合してから、新規に埋まった試合だけを取り込む。あわせて
試合日程（fb=1）の先頭20試合を取得し、直近の日程・対戦カードが
既存と一致するか確認する（日程変更の検知）。

通常実行のリクエスト数は、結果の末尾2〜3回＋日程1回程度。
リクエスト間隔は1秒空ける。robots.txt に該当パスの禁止はない
（2027-01-01確認。Crawl-delayはmsnbot/bingbotのみ）。

安全策:
  - 既存スコアの改変は行わない。照合範囲で既存と食い違うスコアが
    あれば異常として報告し、書き込まない。
  - 検証: 既存が780試合・26チーム×60試合、チーム名が既知の
    26チームのみ、新規スコアは過去日の試合のみ、スコアは妥当な
    範囲（0〜200、同点なし。不戦勝20-0は許容）。
  - オールスター等、レギュラーシーズン外の試合（未知チーム名、
    レギュラー終了日より後の日付）は警告して除外する。
  - --full では試合結果を全件取得し、既存の実施済み全試合と
    照合する（出典切り替え時や定期的な全件照合用）。
  - --dry-run では取得・パース・検証・差分表示のみで書き込まない。
  - 取得失敗・パース異常時は非ゼロ終了し、games.csv に触らない。

使い方:
  python3 update.py --dry-run   # 差分確認のみ
  python3 update.py             # games.csv を更新（差分がある場合のみ）
  python3 update.py --full --dry-run  # 全件照合

更新後は次を実行して再生成する（update.sh がまとめて行う）:
  python3 analyze.py && python3 forecast.py && python3 backtest.py \
      && python3 network.py && python3 make_html.py && python3 make_methods.py

注意: README とサイトの考察文には「○月○日時点」の数字が文章として
書かれている。データ更新時は考察・日付表記の見直しも必要。
そのため定期自動実行は「PR作成まで」とし、マージは人が行う運用
（.github/workflows/update.yml）。
"""
import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.request
from collections import Counter
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEDULE_URL = "https://www.bleague.jp/schedule/"
USER_AGENT = ("Mozilla/5.0 (compatible; b-league-schedule/0.1; "
              "+https://github.com/gghatano/b-league-schedule)")
SEASON_YEAR = 2026          # 2026-27シーズン（開始年）
REGULAR_END = "2027-05-02"  # レギュラーシーズン最終日
OVERLAP = 40                # 照合する既存実施済み試合数
REQUEST_INTERVAL = 1.0      # リクエスト間隔（秒）

# 公式ページの短縮名 -> 正式名称（games.csv の表記）
SHORT_TO_FULL = {
    "北海道": "レバンガ北海道",
    "仙台": "仙台89ERS",
    "秋田": "秋田ノーザンハピネッツ",
    "茨城": "茨城ロボッツ",
    "宇都宮": "宇都宮ブレックス",
    "群馬": "群馬クレインサンダーズ",
    "A千葉": "アルティーリ千葉",
    "千葉J": "千葉ジェッツ",
    "A東京": "アルバルク東京",
    "東京SR": "サンロッカーズ渋谷",
    "川崎": "川崎ブレイブサンダース",
    "横浜BC": "横浜ビー・コルセアーズ",
    "富山": "富山グラウジーズ",
    "信州": "信州ブレイブウォリアーズ",
    "三遠": "三遠ネオフェニックス",
    "三河": "シーホース三河",
    "名古屋D": "名古屋ダイヤモンドドルフィンズ",
    "滋賀": "滋賀レイクス",
    "京都": "京都ハンナリーズ",
    "大阪": "大阪エヴェッサ",
    "神戸": "神戸ストークス",
    "島根": "島根スサノオマジック",
    "広島": "広島ドラゴンフライズ",
    "佐賀": "佐賀バルーナーズ",
    "長崎": "長崎ヴェルカ",
    "琉球": "琉球ゴールデンキングス",
}
TEAMS = set(SHORT_TO_FULL.values())

DATE_RE = re.compile(r"(20\d\d)\.(\d\d)\.(\d\d)")
TEAM_RE = re.compile(r'team-name">([^<]+)<')
SCORE_RE = re.compile(r'(?:home|away)-score[^>]*><span>(\d+)</span>')


def parse_topics(topics, current_date=None):
    """JSONの topics（HTML断片のリスト）を試合リストに変換する。

    各断片は「日付見出し＋試合」か「試合のみ」。日付見出しがない
    試合は直前の日付を引き継ぐ。先頭で日付が不明な試合は
    date=None のまま返す（呼び出し側で既存と対応付ける）。
    戻り値: [(date|None, home, away, hs|None, as_|None), ...]
    チーム名は正式名称に変換し、未知の短縮名はそのまま残す。
    """
    games = []
    for topic in topics:
        m = DATE_RE.search(topic)
        if m:
            current_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        teams = TEAM_RE.findall(topic)
        if len(teams) != 2:
            continue
        scores = SCORE_RE.findall(topic)
        if len(scores) == 2:
            hs, as_ = int(scores[0]), int(scores[1])
        elif len(scores) == 0:
            hs = as_ = None
        else:
            raise ValueError(f"スコアが1つだけの試合: {teams} {scores}")
        home = SHORT_TO_FULL.get(teams[0], teams[0])
        away = SHORT_TO_FULL.get(teams[1], teams[1])
        games.append((current_date, home, away, hs, as_))
    return games


def fetch_page(fb, index, attempts=3):
    """日程・結果ページのJSONを1ページ分取得する。"""
    url = (f"{SCHEDULE_URL}?data_format=json&year={SEASON_YEAR}"
           f"&mon=all&day=&event=2&club=&tab=1&ha=&fb={fb}&index={index}")
    headers = {"User-Agent": USER_AGENT,
               "Accept-Language": "ja-JP,ja;q=0.9"}
    last_error = None
    for attempt in range(attempts):
        if attempt:
            wait = 20 * attempt
            print(f"{wait}秒待って再試行します（{attempt + 1}/{attempts}）...")
            time.sleep(wait)
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:  # HTTPError / URLError / timeout / JSON異常
            last_error = e
            print(f"取得試行{attempt + 1}回目失敗: {e}", file=sys.stderr)
    raise last_error


def fetch_list(fb, start_index, max_pages=100):
    """fb のリストを start_index から末尾まで取得して試合リストを返す。"""
    games = []
    index = start_index
    for page in range(max_pages):
        if page:
            time.sleep(REQUEST_INTERVAL)
        data = fetch_page(fb, index)
        topics = data.get("topics")
        if not isinstance(topics, list):
            raise ValueError(f"topics がない応答: {list(data)}")
        games.extend(parse_topics(
            topics, current_date=games[-1][0] if games else None))
        next_index = data.get("index")
        if not next_index:
            return games
        if int(next_index) <= index:
            raise ValueError(f"index が進まない: {index} -> {next_index}")
        index = int(next_index)
    raise ValueError(f"{max_pages}ページを超えたため打ち切り")


def load_existing():
    path = os.path.join(HERE, "games.csv")
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    return [(r["date"], r["home"], r["away"],
             int(r["home_score"]) if r["home_score"] else None,
             int(r["away_score"]) if r["away_score"] else None)
            for r in rows]


def validate_and_merge(existing, fetched_finished, fetched_upcoming,
                       start_index, today=None):
    """検証して (merged, new_games, problems, warnings) を返す。

    fetched_finished は公式の試合結果リストの start_index 以降。
    problems が空でなければ merged は None。
    """
    today = today or date.today().isoformat()
    problems = []
    warnings = []

    # 既存スケジュール自体の検証
    if len(existing) != 780:
        problems.append(f"既存試合数が780でない: {len(existing)}")
    teams_seen = Counter()
    for _, h, a, _, _ in existing:
        teams_seen[h] += 1
        teams_seen[a] += 1
    if set(teams_seen) != TEAMS:
        problems.append(f"既存のチーム集合が想定と違う: "
                        f"{sorted(set(teams_seen) ^ TEAMS)}")
    bad_counts = {t: c for t, c in teams_seen.items() if c != 60}
    if bad_counts:
        problems.append(f"試合数が60でないチーム: {bad_counts}")

    existing_by_key = {}
    for i, g in enumerate(existing):
        existing_by_key.setdefault(g[:3], []).append(i)
    played = [g for g in existing if g[3] is not None]

    merged = list(existing)
    new_games = []
    matched_existing = 0
    for pos, f in enumerate(fetched_finished):
        d, h, a, hs, as_ = f
        if h not in TEAMS or a not in TEAMS:
            warnings.append(f"レギュラー外とみなし除外（未知チーム）: {f}")
            continue
        if d is None:
            # 先頭の日付不明分は、既存実施済みの同じ位置の試合と対応付ける
            seq = start_index + pos
            if seq < len(played):
                d = played[seq][0]
                f = (d, h, a, hs, as_)
            else:
                problems.append(f"日付が特定できない試合: {f}")
                continue
        if d > REGULAR_END:
            warnings.append(f"レギュラー外とみなし除外（期間外）: {f}")
            continue
        queue = existing_by_key.get((d, h, a))
        if not queue:
            problems.append(f"既存にない対戦カード（日程変更？）: {f}")
            continue
        i = queue.pop(0)
        g = existing[i]
        if hs is None:
            problems.append(f"試合結果リストにスコアがない: {f}")
        elif g[3] is not None:
            matched_existing += 1
            if (hs, as_) != (g[3], g[4]):
                problems.append(f"既存スコアと不一致: 既存{g} 取得{f}")
        else:
            if d > today:
                problems.append(f"未来日の試合にスコアがある: {f}")
            if hs == as_:
                problems.append(f"同点スコア（あり得ない）: {f}")
            if not (0 <= hs <= 200 and 0 <= as_ <= 200):
                problems.append(f"スコアが範囲外: {f}")
            merged[i] = (d, h, a, hs, as_)
            new_games.append((d, h, a, hs, as_))

    # 照合範囲の既存試合が公式側で欠けていないか
    expected_overlap = max(0, len(played) - start_index)
    if matched_existing < expected_overlap:
        warnings.append(
            f"照合範囲の既存{expected_overlap}試合中"
            f"{matched_existing}試合しか公式側で確認できなかった"
            "（公式の反映遅延、または既存の手動投入分）")

    # 直近の日程（未実施）が既存と一致するか
    for f in fetched_upcoming:
        d, h, a, hs, as_ = f
        if h not in TEAMS or a not in TEAMS:
            warnings.append(f"日程リストのレギュラー外を除外: {f}")
            continue
        if d is None or d > REGULAR_END:
            if d is not None:
                warnings.append(f"日程リストの期間外を除外: {f}")
            continue
        queue = existing_by_key.get((d, h, a))
        if not queue:
            problems.append(f"日程リストに既存と違うカード（日程変更？）: {f}")
            continue
        g = existing[queue[0]]
        if g[3] is not None:
            warnings.append(f"日程リストに実施済み試合が残っている"
                            f"（公式の反映遅延？）: {g}")

    if problems:
        return None, new_games, problems, warnings
    return merged, new_games, problems, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true",
                    help="取得・検証・差分表示のみ（書き込まない）")
    ap.add_argument("--full", action="store_true",
                    help="試合結果を全件取得して既存全試合と照合する")
    args = ap.parse_args()

    existing = load_existing()
    played_existing = sum(1 for g in existing if g[3] is not None)
    print(f"既存games.csv: {len(existing)}試合"
          f"（スコア入り{played_existing}試合）")

    start_index = 0 if args.full else max(0, played_existing - OVERLAP)
    print(f"B.LEAGUE公式サイトから試合結果を取得中"
          f"（index={start_index}以降）...")
    try:
        fetched_finished = fetch_list(fb=2, start_index=start_index)
        time.sleep(REQUEST_INTERVAL)
        upcoming_page = fetch_page(fb=1, index=0)
        fetched_upcoming = parse_topics(upcoming_page.get("topics", []))
    except Exception as e:
        print(f"取得失敗: {e}", file=sys.stderr)
        return 1
    print(f"取得完了: 試合結果{len(fetched_finished)}試合、"
          f"直近日程{len(fetched_upcoming)}試合")

    merged, new_games, problems, warnings = validate_and_merge(
        existing, fetched_finished, fetched_upcoming, start_index)
    for w in warnings:
        print(f"警告: {w}")
    if problems:
        print("\n検証で問題が見つかりました。games.csvは変更しません:")
        for p in problems[:20]:
            print(f"  - {p}")
        return 1
    print("検証OK（既存スコア改変なし・直近日程一致）")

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
