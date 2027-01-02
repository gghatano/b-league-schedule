#!/usr/bin/env python3
"""チーム個別ページ (teams/*.html) とチーム一覧 (teams/index.html) を生成する。

各チームについて「日程の何が、どう恵まれていた／きつかったのか」を、
対戦相手ごとの寄与（勝ち星換算）に分解して見せる。

定義（analyze.py の分解と一致する）:
  地力 mu: 得失点差モデルによる地力。「平均的な相手（mu=0）に
           中立会場で何点差をつけられるか」の推定値。
  1試合の勝率: Phi((mu_自 - mu_相手 ± ホーム補正) / sigma)
  地力分: 平均相手・ホーム比率0.5で同じ試合数を戦った場合の期待勝ち星
  日程分: 実際の対戦カードでの期待勝ち星 - 地力分
  運分:   実際の勝ち星 - 実際の対戦カードでの期待勝ち星

相手ごとの寄与:
  その相手との各試合について
    寄与 = 勝率(実際の相手・会場) - 勝率(平均相手・ホーム比率0.5換算)
  を合計したもの。全相手分を足すと日程分に一致する。
  さらに寄与を2つに分ける:
    相手分 = 勝率(実際の相手・中立会場) - 勝率(平均相手・ホーム比率0.5換算)
    会場分 = 勝率(実際の相手・実際の会場) - 勝率(実際の相手・中立会場)
  相手分が正なら「相手が平均より弱かった分」、会場分が正なら
  「ホーム試合の多さで得した分」を表す。

残り日程についても同じ寄与を計算する（残り日程分）。
正なら残りが平均より楽、負ならきつい。

入力: games.csv / results.json / forecast.json
出力: teams/index.html, teams/<slug>.html（26チーム）
外部依存なし（標準ライブラリのみ）。
"""
import csv
import html
import json
import math
import os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "teams")

SLUG = {
    "仙台": "sendai", "群馬": "gunma", "A東京": "alvark-tokyo",
    "東京SR": "tokyo-sr", "富山": "toyama", "北海道": "hokkaido",
    "千葉J": "chiba-j", "茨城": "ibaraki", "宇都宮": "utsunomiya",
    "川崎": "kawasaki", "横浜BC": "yokohama-bc", "秋田": "akita",
    "A千葉": "altiri-chiba", "名古屋D": "nagoya-d", "広島": "hiroshima",
    "京都": "kyoto", "三遠": "sanen", "三河": "mikawa",
    "琉球": "ryukyu", "長崎": "nagasaki", "島根": "shimane",
    "滋賀": "shiga", "信州": "shinshu", "神戸": "kobe",
    "大阪": "osaka", "佐賀": "saga",
}


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def esc(s):
    return html.escape(str(s), quote=True)


def signed(v, digits=2):
    return f"{v:+.{digits}f}"


data = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))
forecast = json.load(open(os.path.join(HERE, "forecast.json"), encoding="utf-8"))
meta = data["meta"]
H_PTS = meta["home_pts"]
SIGMA = meta["sigma_pts"]
_y, _m, _d = (int(x) for x in meta["cutoff"].split("-"))
ASOF_SHORT = f"{_m}月{_d}日"
ASOF_FULL = f"{_y}年{_m}月{_d}日"

teams = {t["team"]: t for t in data["teams"]}
fc = {t["short"]: t["by_method"]["margin"] for t in forecast["teams"]}
games = list(csv.DictReader(open(os.path.join(HERE, "games.csv"), encoding="utf-8")))


def base_rate(mu):
    """平均相手・ホーム比率0.5換算の1試合あたり勝率。"""
    return 0.5 * (phi((mu + H_PTS) / SIGMA) + phi((mu - H_PTS) / SIGMA))


def winp(mu_i, mu_j, home):
    return phi((mu_i - mu_j + (H_PTS if home else -H_PTS)) / SIGMA)


def opponent_rows(team_name):
    """実施済み・残りそれぞれについて、相手ごとの集計を返す。"""
    t = teams[team_name]
    br = base_rate(t["mu"])
    played = defaultdict(lambda: dict(g=0, home=0, w=0, diff=0, exp=0.0,
                                       opp_c=0.0, venue_c=0.0))
    remaining = defaultdict(lambda: dict(g=0, home=0, exp=0.0,
                                          opp_c=0.0, venue_c=0.0))
    played_games = []    # (相手mu, 勝ちか) 分布図用
    remaining_games = []  # 相手mu
    for r in games:
        if team_name not in (r["home"], r["away"]):
            continue
        home = r["home"] == team_name
        opp_name = r["away"] if home else r["home"]
        o = teams[opp_name]
        p = winp(t["mu"], o["mu"], home)
        p_neutral = phi((t["mu"] - o["mu"]) / SIGMA)
        if r["home_score"] not in ("", None):
            a = played[opp_name]
            hs, as_ = int(r["home_score"]), int(r["away_score"])
            mine, theirs = (hs, as_) if home else (as_, hs)
            a["g"] += 1
            a["home"] += 1 if home else 0
            a["w"] += 1 if mine > theirs else 0
            a["diff"] += mine - theirs
            a["exp"] += p
            a["opp_c"] += p_neutral - br
            a["venue_c"] += p - p_neutral
            played_games.append((o["mu"], mine > theirs))
        else:
            a = remaining[opp_name]
            a["g"] += 1
            a["home"] += 1 if home else 0
            a["exp"] += p
            a["opp_c"] += p_neutral - br
            a["venue_c"] += p - p_neutral
            remaining_games.append(o["mu"])
    for a in list(played.values()) + list(remaining.values()):
        a["contrib"] = a["opp_c"] + a["venue_c"]
    return played, remaining, played_games, remaining_games


CSS = """
:root{
  --bg:#f6f8fa; --surface:#ffffff; --surface2:#eef3f7;
  --text:#1c2733; --muted:#5a6b7a; --border:#dbe4ec;
  --accent:#0b4f7c; --accent-soft:#dbe9f6;
  --orange:#d55e00; --orange-soft:#fde8d7;
  --blue:#0072b2; --blue-soft:#dbe9f6;
  --grayblue:#8296a8; --green-soft:#dcefe0; --green-text:#1e5c2e;
  --radius-s:6px;
  --space-1:4px; --space-2:8px; --space-3:12px; --space-4:16px;
  --space-5:24px; --space-6:32px; --space-7:48px;
}
@media (prefers-color-scheme: dark){
  :root{
    --bg:#0e141b; --surface:#16202b; --surface2:#1c2a38;
    --text:#e6edf3; --muted:#9db0c1; --border:#2a3a4a;
    --accent:#6db3e8; --accent-soft:#17354d;
    --orange-soft:#4a2c12; --blue-soft:#17354d;
    --green-soft:#173d24; --green-text:#8fd6a4;
  }
}
*{box-sizing:border-box}
body{font-family:system-ui,-apple-system,"Hiragino Sans","Noto Sans JP","Yu Gothic UI",Meiryo,sans-serif;
  font-size:16px;line-height:1.65;color:var(--text);background:var(--bg);margin:0}
a{color:var(--accent);text-underline-offset:2px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
header{border-bottom:1px solid var(--border);background:var(--surface)}
.header-inner{max-width:980px;margin:0 auto;padding:12px 16px;display:flex;
  align-items:baseline;gap:16px;flex-wrap:wrap}
.site-title{font-weight:800;font-size:15px;color:var(--text);text-decoration:none}
nav.topnav{display:flex;gap:4px;margin-left:auto;flex-wrap:wrap}
nav.topnav a{text-decoration:none;color:var(--muted);font-size:14px;font-weight:600;
  padding:6px 12px;border-radius:999px}
nav.topnav a:hover{background:var(--surface2);color:var(--text)}
nav.topnav a.active{background:var(--accent-soft);color:var(--accent)}
main{max-width:980px;margin:0 auto;padding:var(--space-5) var(--space-4) var(--space-7)}
.hero{background:var(--surface);border-top:4px solid var(--accent);
  padding:var(--space-6) 0 var(--space-5);margin-bottom:var(--space-5)}
.hero .kicker{font-size:12px;font-weight:800;letter-spacing:.1em;color:var(--accent);margin:0 0 8px}
.hero h1{font-size:clamp(30px,5vw,42px);line-height:1.25;letter-spacing:-.01em;margin:0 0 var(--space-3)}
.hero .dateline{display:inline-block;font-size:13px;font-weight:700;color:var(--accent);
  background:var(--accent-soft);border-radius:999px;padding:3px 14px;margin:0}
.hero .lead{font-size:16.5px;margin:var(--space-4) 0 0;max-width:46em}
section.block{background:var(--surface);border-top:1px solid var(--border);
  padding:var(--space-6) 0;margin-bottom:var(--space-6)}
.sec-head{margin-bottom:var(--space-5)}
.sec-head .sec-kicker{font-size:12px;font-weight:800;letter-spacing:.1em;color:var(--accent);margin:0 0 4px}
.sec-head h2{font-size:clamp(24px,3.5vw,30px);line-height:1.3;letter-spacing:-.01em;margin:0}
.sec-head .method{font-size:13px;color:var(--muted);margin:6px 0 0}
.guide{font-size:15px;background:var(--surface2);border-left:3px solid var(--grayblue);
  padding:var(--space-3) var(--space-4);margin:0 0 var(--space-5);max-width:48em}
.note{font-size:13.5px;color:var(--muted);line-height:1.65}
.key-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:var(--space-5) var(--space-6)}
@media (min-width:720px){.key-grid{grid-template-columns:repeat(4,1fr)}}
.key{border-top:3px solid var(--grayblue);padding-top:var(--space-3)}
.key.accent{border-top-color:var(--accent)}
.key .label{font-size:13px;font-weight:700;color:var(--muted);margin:0}
.key .value{font-size:28px;font-weight:800;line-height:1.3;margin:2px 0;
  font-variant-numeric:tabular-nums}
.key .sub{font-size:13.5px;color:var(--muted);margin:0}
.table-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch;
  border-top:2px solid var(--grayblue);border-bottom:1px solid var(--border)}
table.data{border-collapse:separate;border-spacing:0;font-size:13.5px;
  font-variant-numeric:tabular-nums;width:100%}
table.data caption{text-align:left;font-size:13px;font-weight:700;color:var(--text);
  padding:var(--space-3) 0}
table.data th,table.data td{border:0;border-bottom:1px solid var(--border);
  padding:8px 6px;text-align:right;white-space:nowrap}
table.data thead th{background:transparent;border-bottom:2px solid var(--grayblue)}
table.data th:first-child,table.data td.team{position:sticky;left:0;
  background:var(--surface);z-index:1;text-align:left;font-weight:700}
table.data thead th:first-child{background:var(--surface);z-index:2}
table.data td.pos{color:var(--orange);font-weight:700}
table.data td.neg{color:var(--blue);font-weight:700}
.contrib-bar{display:inline-block;vertical-align:middle;width:44px;height:9px;
  border-radius:4px;background:var(--surface2);position:relative;margin-right:8px}
.contrib-bar i{position:absolute;top:0;height:100%;border-radius:4px}
.contrib-bar i.pos{background:var(--orange)}
.contrib-bar i.neg{background:var(--blue)}
figure.chart{margin:0 0 var(--space-5)}
figure.chart figcaption{font-size:13px;font-weight:700;margin-bottom:var(--space-2)}
.team-links{list-style:none;margin:0;padding:0;display:grid;
  grid-template-columns:repeat(2,1fr);gap:2px var(--space-5)}
@media (min-width:720px){.team-links{grid-template-columns:repeat(4,1fr)}}
.team-links a{display:block;padding:6px 8px;border-radius:var(--radius-s);
  text-decoration:none;font-weight:600}
.team-links a:hover{background:var(--surface2)}
.team-links a.current{background:var(--accent-soft);color:var(--accent)}
footer{color:var(--muted);font-size:13.5px;padding:var(--space-5) 0 0;
  line-height:1.7;border-top:1px solid var(--border)}
@media (max-width:640px){
  .hero{padding:var(--space-5) 0 var(--space-4)}
  .hero h1{font-size:28px}
  .hero .lead{font-size:15px}
  section.block{padding:var(--space-5) 0;margin-bottom:var(--space-5)}
  .key .value{font-size:24px}
}
"""


def page(title, description, body, active="teams"):
    nav = [
        ("../index.html", "トップ（CS進出確率）", "top"),
        ("index.html", "チーム別", "teams"),
        ("../methods/index.html", "手法解説", "methods"),
    ]
    links = "".join(
        f'<a href="{href}"{" class=\"active\"" if key == active else ""}>{label}</a>'
        for href, label, key in nav)
    return f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<style>{CSS}</style></head><body>
<header><div class="header-inner">
<a class="site-title" href="../index.html">Bリーグ日程の恵まれ度分析</a>
<nav class="topnav" aria-label="ナビゲーション">{links}</nav>
</div></header>
<main>
{body}
<footer>
<p>地力（mu）は得失点差モデルによる推定で、「平均的な相手に中立会場で何点差をつけられるか」を表します。
相手ごとの寄与は、その相手との試合で「平均的な日程だった場合」と比べて期待勝ち星が何勝増減したかで、
全相手分を合計すると日程分に一致します。相手の地力自体も今季の試合結果から推定しているため、
寄与は「いまの推定を前提にした内訳」として読んでください。
運分には接戦の勝負強さなど、モデルに入れていない実力も混ざります。</p>
<p><a href="../index.html">トップへ戻る</a>｜<a href="index.html">チーム一覧</a>｜
<a href="../methods/decomposition.html">分解の手法解説</a></p>
</footer>
</main></body></html>
"""


def waterfall_svg(t):
    """地力分 → 日程分 → 運分 → 実際の勝ち星 のウォーターフォール図。"""
    base, sched, luck, wins = (t["base_wins"], t["sched_wins"],
                               t["luck_wins"], float(t["wins"]))
    rows = [
        ("地力分", 0.0, base, "var(--grayblue)",
         f"{base:.1f}勝"),
        ("日程分", base, base + sched,
         "var(--orange)" if sched >= 0 else "var(--blue)",
         f"{signed(sched)}勝"),
        ("運分", base + sched, wins,
         "var(--orange)" if luck >= 0 else "var(--blue)",
         f"{signed(luck)}勝"),
    ]
    vmax = max(base, base + sched, wins, 1.0) * 1.18
    width, label_w, row_h = 720, 64, 34
    plot_w = width - label_w - 190
    height = row_h * 3 + 28
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" '
             f'aria-label="勝ち星の分解。地力分{base:.1f}勝、日程分{signed(sched)}勝、'
             f'運分{signed(luck)}勝、合計{wins:.0f}勝" '
             f'style="width:100%;height:auto;display:block">']
    for i, (label, a, b, color, text) in enumerate(rows):
        y = 8 + i * row_h
        x1 = label_w + min(a, b) / vmax * plot_w
        x2 = label_w + max(a, b) / vmax * plot_w
        parts.append(
            f'<text x="{label_w - 10}" y="{y + 16}" text-anchor="end" '
            f'font-size="13" font-weight="700" fill="var(--text)">{label}</text>')
        parts.append(
            f'<rect x="{x1:.1f}" y="{y + 3}" width="{max(x2 - x1, 2):.1f}" '
            f'height="16" rx="3" fill="{color}"/>')
        parts.append(
            f'<text x="{x2 + 10:.1f}" y="{y + 16}" font-size="13" '
            f'font-weight="700" fill="var(--text)">{esc(text)}</text>')
        if i < 2:
            xc = label_w + b / vmax * plot_w
            parts.append(
                f'<line x1="{xc:.1f}" y1="{y + 19}" x2="{xc:.1f}" '
                f'y2="{y + row_h + 3}" stroke="var(--grayblue)" '
                f'stroke-dasharray="3 3"/>')
    xw = label_w + wins / vmax * plot_w
    parts.append(
        f'<line x1="{xw:.1f}" y1="4" x2="{xw:.1f}" y2="{height - 20}" '
        f'stroke="var(--accent)" stroke-width="2"/>'
        f'<text x="{xw:.1f}" y="{height - 4}" text-anchor="middle" '
        f'font-size="13" font-weight="800" fill="var(--accent)">'
        f'実際 {wins:.0f}勝</text>')
    parts.append("</svg>")
    return "".join(parts)


def strip_svg(t, played_games, remaining_games):
    """対戦相手の地力分布。1点=1試合。"""
    mus = [m for m, _ in played_games] + remaining_games + [0.0, t["mu"]]
    lo, hi = min(mus) - 2, max(mus) + 2
    width, height, pad = 720, 150, 36
    plot_w = width - pad * 2

    def x(mu):
        return pad + (mu - lo) / (hi - lo) * plot_w

    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" '
             f'aria-label="対戦相手の地力分布。横軸は相手の地力mu、'
             f'右ほど強い相手。実施済みは勝ちが橙、負けが青、残りは白抜き" '
             f'style="width:100%;height:auto;display:block">']
    # 軸
    parts.append(f'<line x1="{pad}" y1="{height - 34}" x2="{width - pad}" '
                 f'y2="{height - 34}" stroke="var(--grayblue)"/>')
    for mu in range(int(math.ceil(lo / 5.0)) * 5, int(hi) + 1, 5):
        parts.append(
            f'<line x1="{x(mu):.1f}" y1="{height - 38}" x2="{x(mu):.1f}" '
            f'y2="{height - 30}" stroke="var(--grayblue)"/>'
            f'<text x="{x(mu):.1f}" y="{height - 16}" text-anchor="middle" '
            f'font-size="11" fill="var(--muted)">{mu:+d}</text>')
    parts.append(f'<text x="{width - pad}" y="{height - 2}" text-anchor="end" '
                 f'font-size="11" fill="var(--muted)">相手の地力 mu（右ほど強い相手）</text>')
    # 平均 (mu=0) と自チーム
    parts.append(f'<line x1="{x(0):.1f}" y1="18" x2="{x(0):.1f}" '
                 f'y2="{height - 34}" stroke="var(--grayblue)" stroke-dasharray="4 3"/>'
                 f'<text x="{x(0) - 5:.1f}" y="12" text-anchor="end" font-size="11" '
                 f'font-weight="700" fill="var(--muted)">リーグ平均</text>')
    parts.append(f'<line x1="{x(t["mu"]):.1f}" y1="18" x2="{x(t["mu"]):.1f}" '
                 f'y2="{height - 34}" stroke="var(--accent)" stroke-width="2"/>'
                 f'<text x="{x(t["mu"]) + 5:.1f}" y="12" text-anchor="start" font-size="11" '
                 f'font-weight="800" fill="var(--accent)">{esc(t["short"])}の地力</text>')
    # 点: 同じ相手との複数試合が重ならないよう縦に少しずらす
    seen = defaultdict(int)
    for mu, won in sorted(played_games):
        k = seen[round(mu, 3)]
        seen[round(mu, 3)] += 1
        y = 44 + (k % 4) * 15
        color = "var(--orange)" if won else "var(--blue)"
        parts.append(f'<circle cx="{x(mu):.1f}" cy="{y}" r="5" fill="{color}" '
                     f'fill-opacity="0.75"/>')
    seen = defaultdict(int)
    for mu in sorted(remaining_games):
        k = seen[round(mu, 3)]
        seen[round(mu, 3)] += 1
        y = 44 + (k % 4) * 15
        parts.append(f'<circle cx="{x(mu):.1f}" cy="{y}" r="5" fill="none" '
                     f'stroke="var(--muted)" stroke-width="1.6"/>')
    parts.append("</svg>")
    return "".join(parts)


def contrib_cell(v, vmax):
    cls = "pos" if v >= 0 else "neg"
    w = 0 if vmax == 0 else abs(v) / vmax * 50
    left = 50 if v >= 0 else 50 - w
    return (f'<td class="{cls}"><span class="contrib-bar">'
            f'<i class="{cls}" style="left:{left:.1f}%;width:{w:.1f}%"></i></span>'
            f'{signed(v)}</td>')


def ha_text(a):
    return f'{a["home"]}H{a["g"] - a["home"]}A'


def team_link(short):
    return f'<a href="{SLUG[short]}.html">{esc(short)}</a>'


def played_table(played):
    rows = sorted(played.items(), key=lambda kv: -kv[1]["contrib"])
    vmax = max((abs(a["contrib"]) for _, a in rows), default=0)
    out = ['<caption>対戦相手ごとの内訳（日程への寄与が大きい順）</caption>'
           '<thead><tr><th scope="col">相手</th><th scope="col">相手の地力 mu（順位）</th>'
           '<th scope="col">試合</th><th scope="col">会場</th><th scope="col">勝敗</th>'
           '<th scope="col">得失点差</th><th scope="col">期待勝ち星</th>'
           '<th scope="col">日程への寄与（勝）</th><th scope="col">内訳（相手分／会場分）</th>'
           '<th scope="col">運分（勝）</th>'
           '</tr></thead><tbody>']
    for opp_name, a in rows:
        o = teams[opp_name]
        luck = a["w"] - a["exp"]
        out.append(
            f'<tr><td class="team">{team_link(o["short"])}</td>'
            f'<td>{o["mu"]:+.1f}（{o["mu_rank"]}位）</td>'
            f'<td>{a["g"]}</td><td>{ha_text(a)}</td>'
            f'<td>{a["w"]}勝{a["g"] - a["w"]}敗</td>'
            f'<td>{a["diff"]:+d}</td><td>{a["exp"]:.2f}</td>'
            f'{contrib_cell(a["contrib"], vmax)}'
            f'<td>{signed(a["opp_c"])}／{signed(a["venue_c"])}</td>'
            f'<td>{signed(luck)}</td></tr>')
    out.append('</tbody>')
    return "".join(out)


def remaining_table(remaining):
    rows = sorted(remaining.items(), key=lambda kv: kv[1]["contrib"])
    vmax = max((abs(a["contrib"]) for _, a in rows), default=0)
    out = ['<caption>残り対戦相手ごとの内訳（きつい順）</caption>'
           '<thead><tr><th scope="col">相手</th><th scope="col">相手の地力 mu（順位）</th>'
           '<th scope="col">試合</th><th scope="col">会場</th>'
           '<th scope="col">期待勝ち星</th>'
           '<th scope="col">残り日程への寄与（勝）</th><th scope="col">内訳（相手分／会場分）</th>'
           '</tr></thead><tbody>']
    for opp_name, a in rows:
        o = teams[opp_name]
        out.append(
            f'<tr><td class="team">{team_link(o["short"])}</td>'
            f'<td>{o["mu"]:+.1f}（{o["mu_rank"]}位）</td>'
            f'<td>{a["g"]}</td><td>{ha_text(a)}</td>'
            f'<td>{a["exp"]:.2f}</td>'
            f'{contrib_cell(a["contrib"], vmax)}'
            f'<td>{signed(a["opp_c"])}／{signed(a["venue_c"])}</td></tr>')
    out.append('</tbody>')
    return "".join(out)


def top_text(rows, n=3):
    """寄与の大きい相手を「相手（+0.92勝、3試合）」の形で並べる。"""
    return "、".join(
        f'{teams[name]["short"]}（{signed(a["contrib"])}勝・{a["g"]}試合）'
        for name, a in rows[:n])


def team_page(t):
    played, remaining, played_games, remaining_games = opponent_rows(t["team"])
    sched = t["sched_wins"]
    opp_total = sum(a["opp_c"] for a in played.values())
    venue_total = sum(a["venue_c"] for a in played.values())
    rem_sched = sum(a["contrib"] for a in remaining.values())
    rem_opp = sum(a["opp_c"] for a in remaining.values())
    rem_venue = sum(a["venue_c"] for a in remaining.values())
    v = fc[t["short"]]
    cs_pct = v["playoff_prob"] * 100

    if sched >= 0.5:
        sched_word = f'日程に恵まれていて、平均的な日程より{sched:.2f}勝分得をしています'
    elif sched <= -0.5:
        sched_word = f'日程がきつく、平均的な日程より{abs(sched):.2f}勝分損をしています'
    else:
        sched_word = f'日程の影響は小さく、平均的な日程との差は{signed(sched)}勝です'
    if rem_sched >= 0.5:
        rem_word = f'残り日程は平均より楽で、{rem_sched:.2f}勝分の追い風があります'
    elif rem_sched <= -0.5:
        rem_word = f'残り日程は平均よりきつく、{abs(rem_sched):.2f}勝分の逆風があります'
    else:
        rem_word = f'残り日程の厳しさはほぼ平均並みです（{signed(rem_sched)}勝）'

    easy = sorted(played.items(), key=lambda kv: -kv[1]["contrib"])
    tough = sorted(played.items(), key=lambda kv: kv[1]["contrib"])
    rem_tough = sorted(remaining.items(), key=lambda kv: kv[1]["contrib"])
    rem_easy = sorted(remaining.items(), key=lambda kv: -kv[1]["contrib"])

    links = "".join(
        f'<li><a href="{SLUG[o["short"]]}.html"'
        f'{" class=\"current\"" if o["short"] == t["short"] else ""}>'
        f'{esc(o["short"])}</a></li>'
        for o in sorted(data["teams"], key=lambda x: x["mu_rank"]))

    body = f"""
<div class="hero">
  <p class="kicker">チーム別｜{esc(t["conf"])}地区</p>
  <h1>{esc(t["team"])}</h1>
  <p class="dateline">{ASOF_FULL}時点｜{t["wins"]}勝{t["losses"]}敗（勝率{t["winpct"]:.3f}）</p>
  <p class="lead">現在の順位は全体{t["winpct_rank"]}位、日程を補正した推定順位（地力）は{t["mu_rank"]}位です。
  ここまでの日程は{sched_word}。内訳は、相手の強さの分が{signed(opp_total)}勝、
  ホーム／アウェーの偏りの分が{signed(venue_total)}勝です。{rem_word}。
  CS進出確率は{cs_pct:.1f}%です。</p>
</div>

<section class="block">
  <div class="key-grid">
    <div class="key"><p class="label">現在の順位（勝率）</p>
      <p class="value">{t["winpct_rank"]}位</p>
      <p class="sub">{t["wins"]}勝{t["losses"]}敗・得失点差{t["diff"]:+d}</p></div>
    <div class="key accent"><p class="label">推定順位（地力）</p>
      <p class="value">{t["mu_rank"]}位</p>
      <p class="sub">地力 mu {t["mu"]:+.1f}点</p></div>
    <div class="key"><p class="label">日程分</p>
      <p class="value">{signed(sched)}勝</p>
      <p class="sub">相手分{signed(opp_total)}／会場分{signed(venue_total)}</p></div>
    <div class="key"><p class="label">CS進出確率</p>
      <p class="value">{cs_pct:.1f}%</p>
      <p class="sub">最終勝ち星の期待値{v["exp_final"]:.1f}勝</p></div>
  </div>
</section>

<section class="block">
  <div class="sec-head"><p class="sec-kicker">DECOMPOSITION</p>
  <h2>勝ち星の分解：地力・日程・運</h2></div>
  <p class="guide"><strong>読み方：</strong>地力分は「平均的な相手とホーム半々で{t["games"]}試合戦ったら何勝していたか」、
  日程分は「実際の相手・会場の偏りで期待勝ち星が何勝増減したか」、
  運分は「期待と実際の差（接戦を拾えた／落とした分）」です。3つを足すと実際の{t["wins"]}勝になります。</p>
  <figure class="chart"><figcaption>勝ち星の分解（{ASOF_SHORT}時点）</figcaption>
  {waterfall_svg(t)}</figure>
  <p>地力分{t["base_wins"]:.1f}勝に対して、日程分は{signed(sched)}勝、運分は{signed(t["luck_wins"])}勝です。
  {"日程の助けが順位を押し上げている形です。" if sched >= 0.5 else
   "日程が勝ち星を押し下げている形です。" if sched <= -0.5 else
   "日程の影響は小さく、順位はおおむね地力どおりです。"}</p>
</section>

<section class="block">
  <div class="sec-head"><p class="sec-kicker">OPPONENTS SO FAR</p>
  <h2>ここまでの相手：誰との対戦が楽で、誰がきつかったか</h2>
  <p class="method">相手の地力 mu は「平均相手に中立会場で何点差つけられるか」。寄与は勝ち星換算で、合計が日程分{signed(sched)}勝に一致します</p></div>
  <p>日程を楽にしている相手は{top_text(easy)}です。
  逆にきつくしているのは{top_text(tough)}です。
  寄与は「相手が弱い／強い」だけでなく「何回当たったか」で決まるため、
  地力の低い相手と複数回当たっている場合に大きくなります。</p>
  <figure class="chart"><figcaption>対戦相手の地力分布（1点＝1試合。橙＝勝ち、青＝負け、白抜き＝残り試合）</figcaption>
  {strip_svg(t, played_games, remaining_games)}</figure>
  <div class="table-wrap"><table class="data">{played_table(played)}</table></div>
  <p class="note">寄与の基準は「リーグ平均の相手」です。相手が自チームより弱くても平均より強ければ、寄与はマイナスになります。
  内訳の左（相手分）は相手の強さそのものの分、右（会場分）はホーム／アウェーの偏りの分です。
  運分はその相手との実際の勝ち星と期待勝ち星の差で、合計が運分{signed(t["luck_wins"])}勝に一致します。</p>
</section>

<section class="block">
  <div class="sec-head"><p class="sec-kicker">REMAINING SCHEDULE</p>
  <h2>残り日程：あと{t["rem_games"]}試合は楽か、きついか</h2>
  <p class="method">残り日程分{signed(rem_sched)}勝（相手分{signed(rem_opp)}／会場分{signed(rem_venue)}）・期待勝ち星{t["rem_exp_wins"]:.1f}勝</p></div>
  <p>{rem_word}。きつい相手は{top_text(rem_tough)}、
  楽な相手は{top_text(rem_easy)}です。
  いまの地力が続く前提では、最終勝ち星は{t["wins"]}勝＋{t["rem_exp_wins"]:.1f}勝＝約{t["proj_final_wins"]:.1f}勝の見込みです。</p>
  <div class="table-wrap"><table class="data">{remaining_table(remaining)}</table></div>
</section>

<section class="block">
  <div class="sec-head"><p class="sec-kicker">CHAMPIONSHIP PROBABILITY</p>
  <h2>CS進出確率{cs_pct:.1f}%の根拠</h2></div>
  <p>残り{meta["remaining"]}試合を10,000回シミュレーションした結果（得失点差モデル）です。
  最終勝ち星の期待値は{v["exp_final"]:.1f}勝、真ん中の90%は{v["p05"]:.0f}〜{v["p95"]:.0f}勝の範囲に収まります。
  地区優勝確率は{v["champ_prob"] * 100:.1f}%です。</p>
  <p>この確率は、現在の{t["wins"]}勝に加えて「地力{t["mu_rank"]}位相当の強さ」と
  「残り日程の厳しさ（{signed(rem_sched)}勝分）」を織り込んだものです。
  {"残りの追い風が確率を押し上げています。" if rem_sched >= 0.5 else
   "残りの逆風が確率を押し下げています。" if rem_sched <= -0.5 else
   "残り日程は平均並みで、確率は主に地力と現在の勝ち星で決まっています。"}
  怪我・移籍・勢いの変化は含みません。</p>
</section>

<section class="block">
  <div class="sec-head"><p class="sec-kicker">ALL TEAMS</p>
  <h2>他のチームを見る</h2>
  <p class="method">推定順位（地力）順</p></div>
  <ul class="team-links">{links}</ul>
</section>
"""
    return page(
        f'{t["short"]}の日程の恵まれ度｜Bリーグ日程分析 {ASOF_SHORT}時点',
        f'{t["team"]}は{ASOF_FULL}時点で{t["wins"]}勝{t["losses"]}敗、'
        f'現在の順位{t["winpct_rank"]}位・推定順位{t["mu_rank"]}位。'
        f'日程分{signed(sched)}勝の相手別内訳と残り日程、CS進出確率{cs_pct:.1f}%。',
        body)


def index_page():
    rows_data = []
    for t in data["teams"]:
        _, remaining, _, _ = opponent_rows(t["team"])
        rem_sched = sum(a["contrib"] for a in remaining.values())
        rows_data.append((t, rem_sched))
    rows_data.sort(key=lambda x: -x[0]["sched_wins"])
    vmax = max(abs(t["sched_wins"]) for t, _ in rows_data)
    rows = ['<caption>日程分が大きい順（恵まれていた順）</caption>'
            '<thead><tr><th scope="col">チーム</th><th scope="col">地区</th>'
            '<th scope="col">現在の順位</th><th scope="col">勝敗</th>'
            '<th scope="col">推定順位</th><th scope="col">日程分（勝）</th>'
            '<th scope="col">運分（勝）</th><th scope="col">残り日程分（勝）</th>'
            '<th scope="col">CS進出確率</th></tr></thead><tbody>']
    for t, rem_sched in rows_data:
        rows.append(
            f'<tr><td class="team">{team_link(t["short"])}</td><td>{t["conf"]}</td>'
            f'<td>{t["winpct_rank"]}位</td><td>{t["wins"]}勝{t["losses"]}敗</td>'
            f'<td>{t["mu_rank"]}位</td>'
            f'{contrib_cell(t["sched_wins"], vmax)}'
            f'<td>{signed(t["luck_wins"])}</td><td>{signed(rem_sched)}</td>'
            f'<td>{fc[t["short"]]["playoff_prob"] * 100:.1f}%</td></tr>')
    rows.append('</tbody>')
    body = f"""
<div class="hero">
  <p class="kicker">チーム別｜日程の恵まれ度</p>
  <h1>チーム別に見る、日程の恵まれ度</h1>
  <p class="dateline">{ASOF_FULL}時点｜{meta["played"]}／{meta["played"] + meta["remaining"]}試合消化</p>
  <p class="lead">各チームのページで、「どの相手と何回当たったことが、日程を楽に／きつくしているのか」を
  相手ごとの寄与（勝ち星換算）で確認できます。チーム名を押してください。</p>
</div>
<section class="block">
  <div class="sec-head"><p class="sec-kicker">ALL TEAMS</p>
  <h2>日程に恵まれていた順</h2>
  <p class="method">日程分は「平均的な日程だった場合と比べて、実際の日程で何勝得したか」。残り日程分は正なら残りが楽、負ならきつい</p></div>
  <div class="table-wrap"><table class="data">{''.join(rows)}</table></div>
  <p class="note">序盤に楽な日程だったチームは、残りがきつくなることが多くなります。
  日程分と残り日程分の符号が逆になっているチームがその典型です。</p>
</section>
"""
    return page(
        f'チーム別 日程の恵まれ度｜Bリーグ日程分析 {ASOF_SHORT}時点',
        f'B.LEAGUE PREMIER 2026-27、{ASOF_FULL}時点。全26チームの日程分・残り日程分・CS進出確率と、相手別内訳へのリンク。',
        body)


def main():
    os.makedirs(OUT, exist_ok=True)
    # 寄与の合計が日程分に一致することを検証してから書く
    for t in data["teams"]:
        played, _, _, _ = opponent_rows(t["team"])
        total = sum(a["contrib"] for a in played.values())
        assert abs(total - t["sched_wins"]) < 1e-6, (t["short"], total, t["sched_wins"])
        luck = sum(a["w"] - a["exp"] for a in played.values())
        assert abs(luck - t["luck_wins"]) < 1e-6, (t["short"], luck, t["luck_wins"])
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_page())
    for t in data["teams"]:
        path = os.path.join(OUT, SLUG[t["short"]] + ".html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(team_page(t))
    print(f"teams/ written: index + {len(data['teams'])} team pages "
          f"(cutoff {meta['cutoff']})")


if __name__ == "__main__":
    main()
