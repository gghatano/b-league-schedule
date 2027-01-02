#!/usr/bin/env python3
"""results.json から可視化サイト (index.html) を生成する。

レポート形式ではなく、固定ヘッダー＋サイド目次（scrollspy）＋カード型の
セクション構成を持つWebサイトとして生成する。外部依存はChart.js CDNのみ。
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))
forecast = json.load(open(os.path.join(HERE, "forecast.json"), encoding="utf-8"))
backtest = json.load(open(os.path.join(HERE, "backtest.json"), encoding="utf-8"))
network = json.load(open(os.path.join(HERE, "network.json"), encoding="utf-8"))
past = json.load(open(os.path.join(HERE, "past_seasons.json"), encoding="utf-8"))

# 冒頭の時点表示はデータ (results.json meta) から自動生成する
_meta = data["meta"]
_y, _m, _d = (int(x) for x in _meta["cutoff"].split("-"))
ASOF_SHORT = f"{_m}月{_d}日"
ASOF_FULL = f"{_y}年{_m}月{_d}日"
PLAYED = _meta["played"]
REMAINING = _meta["remaining"]
TOTAL_GAMES = PLAYED + REMAINING

TEAM_SLUG = {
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


def team_link(short):
    """チーム個別ページへのリンク（make_teams.py が生成）。"""
    return f'<a href="teams/{TEAM_SLUG[short]}.html">{short}</a>'


def network_svg(net, size=720):
    """勝敗ネットワークのノード配置図（SVG、サーバ側生成）。

    ノード: 色=地区（東=青、西=橙）、大きさ=prestige。
    辺: 太さ・濃さ=対戦回数。座標は network.py の力学配置。
    """
    nodes = {nd["short"]: nd for nd in net["nodes"]}
    half = size / 2
    scale = half - 46
    parts = [f'<svg viewBox="0 0 {size} {size}" role="img" '
             f'aria-label="勝敗ネットワーク図。ノードはチーム、'
             f'色は地区、大きさはprestige、線の太さは対戦回数" '
             f'style="width:100%;height:auto;display:block">']
    for e in net["edges"]:
        a, b = nodes[e["a"]], nodes[e["b"]]
        x1, y1 = half + a["x"] * scale, half + a["y"] * scale
        x2, y2 = half + b["x"] * scale, half + b["y"] * scale
        w = 0.5 + 0.7 * e["meetings"]
        op = 0.08 + 0.09 * e["meetings"]
        parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" '
                     f'y2="{y2:.1f}" stroke="#8296a8" stroke-width="{w:.1f}" '
                     f'opacity="{op:.2f}"/>')
    pmax = max(nd["prestige"] for nd in net["nodes"])
    for nd in net["nodes"]:
        x, y = half + nd["x"] * scale, half + nd["y"] * scale
        r = 7 + 15 * (nd["prestige"] / pmax)
        color = "#0072B2" if nd["conf"] == "東" else "#D55E00"
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{color}" '
            f'fill-opacity="0.75" stroke="var(--surface)" stroke-width="1.5">'
            f'<title>{nd["short"]}（{nd["conf"]}）prestige順位'
            f'{nd["prestige_rank"]}位</title></circle>')
        parts.append(
            f'<text x="{x:.1f}" y="{y - r - 3:.1f}" text-anchor="middle" '
            f'font-size="12" font-weight="700" fill="var(--text)">'
            f'{nd["short"]}</text>')
    parts.append("</svg>")
    return "".join(parts)

html = """<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bリーグの順位表は本当に「強い順」なのか？ 日程の恵まれ度分析 2026-27</title>
<meta name="description" content="B.LEAGUE PREMIER 2026-27、2026年12月30日時点351試合。順位が日程の楽さで嵩上げされていないかを、Bradley-Terry・得失点差・分解・Dynamic win-lose score・Eloの7手法で確かめる。">
<meta property="og:title" content="Bリーグの順位表は本当に「強い順」なのか？">
<meta property="og:description" content="日程の楽さで順位が嵩上げされていないかを7つの方法で確かめる。2026年12月30日時点、351試合。">
<meta property="og:type" content="article">
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<script>
window.MathJax = {
  tex: {inlineMath: [['\\(','\\)']], displayMath: [['\\[','\\]']]},
  svg: {fontCache: 'global'},
  startup: {typeset: true}
};
document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('details').forEach(function (d) {
    d.addEventListener('toggle', function () {
      if (d.open && window.MathJax && MathJax.typesetPromise) {
        MathJax.typesetClear([d]);
        MathJax.typesetPromise([d]).catch(function (e) { console.warn(e); });
      }
    });
  });
});
</script>
<script defer src="https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js"></script>
<style>
:root{
  --bg:#f6f8fa; --surface:#ffffff; --surface2:#eef3f7;
  --text:#1c2733; --muted:#5a6b7a; --border:#dbe4ec;
  --accent:#0b4f7c; --accent-soft:#dbe9f6;
  --orange:#d55e00; --orange-soft:#fde8d7;
  --blue:#0072b2; --blue-soft:#dbe9f6;
  --purple:#8a5a9e; --purple-soft:#efe3f4;
  --grayblue:#8296a8; --green-soft:#dcefe0; --green-text:#1e5c2e;
  --header-h:57px; --radius:10px; --radius-s:6px;
  --space-1:4px; --space-2:8px; --space-3:12px; --space-4:16px;
  --space-5:24px; --space-6:32px; --space-7:48px;
  --shadow:none;
}
@media (prefers-color-scheme: dark){
  :root{
    --bg:#0e141b; --surface:#16202b; --surface2:#1c2a38;
    --text:#e6edf3; --muted:#9db0c1; --border:#2a3a4a;
    --accent:#6db3e8; --accent-soft:#17354d;
    --orange-soft:#4a2c12; --blue-soft:#17354d; --purple-soft:#352243;
    --green-soft:#173d24; --green-text:#8fd6a4;
    --shadow:none;
  }
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{font-family:system-ui,-apple-system,"Hiragino Sans","Noto Sans JP","Yu Gothic UI",Meiryo,sans-serif;
  font-size:16px;line-height:1.65;color:var(--text);background:var(--bg);margin:0}
a{color:var(--accent);text-underline-offset:2px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
section[id],article[id]{scroll-margin-top:calc(var(--header-h) + 56px)}
@media (min-width:1024px){section[id],article[id]{scroll-margin-top:calc(var(--header-h) + 16px)}}

/* ===== 固定ヘッダー ===== */
header{position:fixed;inset:0 0 auto 0;z-index:100;background:var(--surface);
  border-bottom:1px solid var(--border)}
.header-inner{max-width:1180px;margin:0 auto;padding:0 16px;min-height:var(--header-h);
  display:flex;align-items:center;gap:16px}
.site-title{font-weight:800;font-size:15px;line-height:1.3;color:var(--text);text-decoration:none;white-space:nowrap}
.site-title small{display:block;font-size:11px;font-weight:600;color:var(--muted)}
nav.topnav{display:flex;gap:4px;margin-left:auto;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}
nav.topnav::-webkit-scrollbar{display:none}
nav.topnav a{flex:0 0 auto;text-decoration:none;color:var(--muted);font-size:14px;font-weight:600;
  padding:6px 12px;border-radius:999px;white-space:nowrap}
nav.topnav a:hover{background:var(--surface2);color:var(--text)}
nav.topnav a.active{background:var(--accent-soft);color:var(--accent)}
.gh-link{flex:0 0 auto;font-size:13px;font-weight:600;text-decoration:none;color:var(--muted);
  border:1px solid var(--border);border-radius:999px;padding:5px 12px;white-space:nowrap}
.gh-link:hover{color:var(--text);background:var(--surface2)}
@media (max-width:640px){.gh-link{display:none}.site-title small{display:none}}

/* ===== レイアウト ===== */
.layout{max-width:1180px;margin:0 auto;padding:calc(var(--header-h) + var(--space-5)) var(--space-4) var(--space-7);
  display:grid;grid-template-columns:1fr;gap:var(--space-6)}
@media (min-width:1024px){.layout{grid-template-columns:220px minmax(0,1fr)}}
aside{display:none}
@media (min-width:1024px){
  aside{display:block}
  .toc{position:sticky;top:calc(var(--header-h) + 24px);background:var(--surface);
    border:0;border-left:1px solid var(--border);border-radius:0;padding:var(--space-2) 0 var(--space-2) var(--space-4)}
  .toc h2{font-size:12px;letter-spacing:.08em;color:var(--muted);margin:0 0 10px;text-transform:uppercase}
  .toc ol{list-style:none;margin:0;padding:0}
  .toc li{margin:2px 0}
  .toc a{display:block;text-decoration:none;color:var(--muted);font-size:14px;font-weight:600;
    padding:6px 10px;border-radius:8px;border-left:3px solid transparent}
  .toc a.sub{font-size:13px;font-weight:500;padding-left:22px}
  .toc a:hover{background:var(--surface2);color:var(--text)}
  .toc a.active{background:var(--accent-soft);color:var(--accent);border-left-color:var(--accent)}
}
main{min-width:0}

/* ===== ヒーロー ===== */
.hero{background:var(--surface);border-top:4px solid var(--accent);
  padding:var(--space-6) 0 var(--space-5);margin-bottom:var(--space-5)}
.hero .kicker{font-size:12px;font-weight:800;letter-spacing:.1em;color:var(--accent);margin:0 0 8px}
.hero h1{font-size:clamp(32px,5vw,44px);line-height:1.25;letter-spacing:-.01em;margin:0 0 var(--space-3)}
.hero .subtitle{font-size:16px;color:var(--muted);margin:0 0 var(--space-4)}
.hero .dateline{display:inline-block;font-size:13px;font-weight:700;color:var(--accent);
  background:var(--accent-soft);border-radius:999px;padding:3px 14px;margin:0}
.hero .lead{font-size:16.5px;margin:var(--space-4) 0 0;max-width:46em}
.hero .lead a{font-weight:700;text-decoration:none}
.hero .lead a:hover{text-decoration:underline}
@media (max-width:640px){
  .layout{padding-top:calc(var(--header-h) + 12px)}
  .hero{padding:var(--space-5) 0 var(--space-4);margin-bottom:var(--space-4)}
  .hero h1{font-size:30px;line-height:1.3;margin-bottom:var(--space-2)}
  .hero .subtitle{font-size:14.5px;margin-bottom:12px}
  .hero .lead{font-size:15px;line-height:1.65;margin-top:var(--space-3)}
  section.block{margin-bottom:var(--space-5)}
  .sec-head{margin-bottom:12px}
  .lead-line{font-size:15.5px;margin-bottom:12px}
}
/* 読み方ガイドは折りたたみ (表への到達を優先) */
details.guide-details{margin:0 0 16px}
details.guide-details summary{cursor:pointer;font-size:14px;font-weight:700;color:var(--accent);
  list-style:none;padding:6px 0}
details.guide-details summary::-webkit-details-marker{display:none}
details.guide-details summary::before{content:"▸ "}
details.guide-details[open] summary::before{content:"▾ "}
details.guide-details .guide{margin:4px 0 0}

/* ===== セクション共通 ===== */
section.block{background:var(--surface);border-top:1px solid var(--border);
  padding:var(--space-6) 0;margin-bottom:var(--space-6)}
@media (max-width:640px){section.block{padding:var(--space-5) 0}}
.sec-head{margin-bottom:var(--space-5)}
.sec-head .sec-kicker{font-size:12px;font-weight:800;letter-spacing:.1em;color:var(--accent);margin:0 0 4px}
.sec-head h2{font-size:clamp(26px,3.5vw,32px);line-height:1.3;letter-spacing:-.01em;margin:0}
.sec-head .method{font-size:13px;color:var(--muted);margin:6px 0 0}
.guide{font-size:15px;background:var(--surface2);border-left:3px solid var(--grayblue);
  padding:var(--space-3) var(--space-4);margin:0 0 var(--space-5);max-width:48em}
.note{font-size:13.5px;color:var(--muted);line-height:1.65}
.result-card{background:var(--surface);border-top:1px solid var(--border);
  padding:var(--space-6) 0;margin-bottom:var(--space-6)}
@media (max-width:640px){.result-card{padding:var(--space-5) 0}}

/* ===== 結論カード ===== */
.concl-grid{display:grid;grid-template-columns:1fr;gap:var(--space-5) var(--space-6)}
@media (min-width:720px){.concl-grid{grid-template-columns:1fr 1fr}
  .concl-card.wide{grid-column:1 / -1}}
.concl-card{border-top:3px solid var(--grayblue);padding:var(--space-4) 0 0;
  background:transparent;position:relative}
.concl-card.real{border-top-color:#2e9e57}
.concl-card.up{border-top-color:var(--orange)}
.concl-card.tough{border-top-color:var(--blue)}
.concl-card.luck{border-top-color:var(--purple)}
.concl-card h3{margin:0 0 var(--space-1);font-size:20px;line-height:1.35}
.concl-card .record{color:var(--muted);font-size:14px;font-weight:600}
.tag{display:inline-block;font-size:12px;font-weight:800;border-radius:999px;padding:2px 10px;margin-left:8px;vertical-align:2px}
.tag.real{background:var(--green-soft);color:var(--green-text)}
.tag.up{background:var(--orange-soft);color:var(--orange)}
.tag.tough{background:var(--blue-soft);color:var(--blue)}
.tag.luck{background:var(--purple-soft);color:var(--purple)}
.concl-card .keynum{font-size:15px;font-weight:800;color:var(--accent);margin:10px 0 6px;
  font-variant-numeric:tabular-nums}
.concl-card p{margin:0 0 10px;font-size:15px}
.concl-card .evidence{font-size:13.5px;font-weight:700;text-decoration:none}
.concl-card .evidence:hover{text-decoration:underline}

/* ===== 問いカード ===== */
.q-grid{display:grid;grid-template-columns:1fr;gap:var(--space-4);margin:var(--space-5) 0}
@media (min-width:720px){.q-grid{grid-template-columns:1fr 1fr}}
.q-card{background:var(--surface2);border-radius:var(--radius-s);padding:var(--space-4) var(--space-5)}
.q-card .q-num{font-size:12px;font-weight:800;color:var(--accent);letter-spacing:.08em}
.q-card p{margin:4px 0 0;font-weight:700;font-size:15.5px;line-height:1.6}
.bias-list{margin:0;padding-left:1.3em}
.bias-list li{margin-bottom:6px}

/* ===== 手法アコーディオン ===== */
.method-list{display:grid;gap:0;border-top:1px solid var(--border)}
details.method-card{border-bottom:1px solid var(--border);background:transparent}
details.method-card summary{cursor:pointer;list-style:none;padding:var(--space-4) var(--space-2);display:flex;
  align-items:baseline;gap:12px;flex-wrap:wrap}
details.method-card summary::-webkit-details-marker{display:none}
details.method-card summary:hover{background:var(--surface2)}
.method-num{flex:0 0 auto;font-size:12px;font-weight:800;color:#fff;background:var(--accent);
  border-radius:999px;padding:2px 10px}
.method-name{font-weight:800;font-size:16.5px}
.method-tagline{color:var(--muted);font-size:14px}
.method-toggle{margin-left:auto;color:var(--muted);font-size:13px;font-weight:700}
details.method-card[open] .method-toggle::after{content:"閉じる ▲"}
details.method-card:not([open]) .method-toggle::after{content:"解説を開く ▼"}
.method-body{padding:var(--space-2) var(--space-2) var(--space-5);font-size:15px;max-width:52em}
.method-body .formula{background:var(--surface2);border-radius:var(--radius-s);padding:var(--space-3) var(--space-4);
  font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:14px;overflow-x:auto;white-space:nowrap}
.method-body ul{padding-left:1.3em}
.know-grid{display:grid;grid-template-columns:1fr;gap:12px;margin-top:14px}
@media (min-width:720px){.know-grid{grid-template-columns:1fr 1fr}}
.know{background:var(--surface2);border-radius:var(--radius-s);padding:var(--space-3) var(--space-4);font-size:14.5px}
.know strong{display:block;margin-bottom:2px}
.know p{margin:0}
table.mini{border-collapse:collapse;font-size:14.5px;margin:var(--space-3) 0;width:100%;font-variant-numeric:tabular-nums}
table.mini th,table.mini td{border-bottom:1px solid var(--border);padding:8px 10px;text-align:left}
table.mini thead th{background:transparent;border-bottom:2px solid var(--grayblue);text-align:left}

/* ===== 表・グラフ ===== */
.table-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch;border-top:2px solid var(--grayblue);border-bottom:1px solid var(--border)}
table.data{border-collapse:separate;border-spacing:0;font-size:14px;font-variant-numeric:tabular-nums;width:100%}
table.data caption{text-align:left;font-size:13px;font-weight:700;color:var(--text);padding:var(--space-3) 0}
table.data th,table.data td{border:0;border-bottom:1px solid var(--border);padding:8px 10px;text-align:right;white-space:nowrap}
table.data thead th{background:transparent;border-bottom:2px solid var(--grayblue)}
table.data th:first-child,table.data td.team{position:sticky;left:0;background:var(--surface);z-index:1;text-align:left;font-weight:700}
table.data thead th:first-child{background:var(--surface);z-index:2}
table.data td.up{background:var(--blue-soft)}table.data td.down{background:var(--orange-soft)}
details.full-table{margin-top:16px}
details.full-table summary{cursor:pointer;font-weight:700;color:var(--accent);padding:6px 0}
.chart{position:relative;width:100%}
.chart.bar{height:680px}.chart.bar2{height:820px}.chart.line{height:420px}
.chart + .chart{margin-top:var(--space-6)}
.method-switch{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 16px}
.method-switch button{font:inherit;font-size:14px;font-weight:700;cursor:pointer;
  color:var(--muted);background:var(--surface2);border:1px solid var(--border);
  border-radius:999px;padding:6px 14px}
.method-switch button:hover{color:var(--text)}
.method-switch button.active{background:var(--accent-soft);color:var(--accent);border-color:var(--accent)}

/* ===== 冒頭: 順位補正・CS ===== */
mjx-container{color:var(--text);overflow-x:auto;overflow-y:hidden;padding:2px 0}
.lead-line{font-size:18px;font-weight:700;line-height:1.6;margin:0 0 var(--space-5);max-width:48em}
table.data td.rankdiff{font-weight:800}
table.data tr.cs-now td{background:var(--green-soft)}
table.data tr.cs-now td.team{box-shadow:inset 4px 0 0 #2e9e57}
table.data tr.cs-line td{border-bottom:3px solid var(--accent)}
.cs-badge{display:inline-block;font-size:11px;font-weight:800;border-radius:999px;
  padding:1px 8px;margin-left:6px;vertical-align:1px;white-space:nowrap}
.cs-badge.east{background:var(--blue-soft);color:var(--blue)}
.cs-badge.west{background:var(--orange-soft);color:var(--orange)}
.cs-badge.wild{background:var(--purple-soft);color:var(--purple)}
table.data td.team a{color:inherit;text-decoration:none}
table.data td.team a:hover{color:var(--accent);text-decoration:underline}
.prob-bar{display:inline-block;vertical-align:middle;width:110px;height:10px;border-radius:5px;
  background:var(--surface2);overflow:hidden;margin-right:8px}
.prob-bar i{display:block;height:100%;background:var(--accent)}
.refs{margin:0;padding-left:1.4em;font-size:14.5px}
.refs li{margin-bottom:8px}
footer{color:var(--muted);font-size:13.5px;text-align:left;padding:var(--space-5) 0 0;line-height:1.7;border-top:1px solid var(--border)}
</style></head><body>

<header>
  <div class="header-inner">
    <a class="site-title" href="#top">Bリーグ日程の恵まれ度分析<small>B.LEAGUE PREMIER 2026-27</small></a>
    <nav class="topnav" aria-label="セクションナビゲーション">
      <a href="#cs-prob" data-spy="cs-prob">CS進出確率</a>
      <a href="#adjusted" data-spy="adjusted">順位の補正</a>
      <a href="teams/index.html">チーム別</a>
      <a href="#conclusion" data-spy="conclusion">結論</a>
      <a href="#why" data-spy="why">なぜ調べたか</a>
      <a href="#methods" data-spy="methods">7つの方法</a>
      <a href="#results" data-spy="results">結果</a>
      <a href="#forecast" data-spy="forecast">今後の予想</a>
      <a href="#backtest" data-spy="backtest">バックテスト</a>
      <a href="#network" data-spy="network">ネットワーク</a>
      <a href="#past" data-spy="past">過去シーズン</a>
      <a href="#limits" data-spy="limits">限界と補足</a>
      <a href="#references" data-spy="references">参考文献</a>
    </nav>
    <a class="gh-link" href="https://github.com/gghatano/b-league-schedule">GitHub</a>
  </div>
</header>

<div class="layout" id="top">
<aside>
  <nav class="toc" aria-label="目次">
    <h2>目次</h2>
    <ol>
      <li><a href="#cs-prob" data-spy="cs-prob">CS進出確率ランキング</a></li>
      <li><a href="#adjusted" data-spy="adjusted">今の順位と推定順位</a></li>
      <li><a href="teams/index.html">チーム別ページ（相手別内訳）</a></li>
      <li><a href="#conclusion" data-spy="conclusion">結論を先に</a></li>
      <li><a href="#why" data-spy="why">なぜ調べたか</a></li>
      <li><a href="#methods" data-spy="methods">使った7つの方法</a></li>
      <li><a href="#results" data-spy="results">結果</a></li>
      <li><a href="#sec1" data-spy="sec1" class="sub">1. 順位表と地力の違い</a></li>
      <li><a href="#sec2" data-spy="sec2" class="sub">2. 日程のおかげは何勝分？</a></li>
      <li><a href="#sec3" data-spy="sec3" class="sub">3. 本当に強いのはどこ？</a></li>
      <li><a href="#sec4" data-spy="sec4" class="sub">4. 残り日程が楽なのは？</a></li>
      <li><a href="#sec5" data-spy="sec5" class="sub">5. いま勢いがあるのは？</a></li>
      <li><a href="#forecast" data-spy="forecast">今後の予想</a></li>
      <li><a href="#backtest" data-spy="backtest">どの手法が一番当たるか</a></li>
      <li><a href="#network" data-spy="network">勝敗ネットワーク</a></li>
      <li><a href="#past" data-spy="past">過去シーズンでも</a></li>
      <li><a href="#limits" data-spy="limits">限界と注意</a></li>
      <li><a href="#references" data-spy="references">参考文献</a></li>
      <li><a href="methods/index.html">手法解説ページ</a></li>
    </ol>
  </nav>
</aside>

<main>
<div class="hero">
  <p class="kicker">B.LEAGUE PREMIER 2026-27｜日程の恵まれ度分析</p>
  <h1>__ASOF_SHORT__時点でのCS進出チーム予想</h1>
  <p class="subtitle">Bリーグの順位表は、本当に「強い順」なのか？日程の楽さで嵩上げされていないかを、7つの方法で確かめる</p>
  <p class="dateline">__ASOF_FULL__時点｜__PLAYED__／__TOTAL_GAMES__試合消化・残り__REMAINING__試合</p>
  <p class="lead">対戦相手の強さとホーム／アウェーの偏りという「日程の優劣」を加味して地力を推定し、残り試合をシミュレーションしたCS進出確率ランキングです。表のチーム名を押すと、そのチームの日程の内訳（どの相手との対戦が楽／きつかったか）を相手ごとに確認できます。背景と方法は<a href="#why">なぜ調べたか</a>・<a href="#methods">7つの方法</a>へ。</p>
</div>


<section class="block" id="cs-prob">
  <div class="sec-head">
    <p class="sec-kicker">CHAMPIONSHIP PROBABILITY</p>
    <h2>__ASOF_SHORT__時点でのCS進出確率ランキング</h2>
    <p class="method">残り__REMAINING__試合を10,000回シミュレーション（得失点差モデル。他手法の比較は<a href="#forecast">今後の予想</a>）</p>
  </div>
  <details class="guide-details">
    <summary>読み方（CSの枠とバッジの意味）</summary>
    <p class="guide">CS進出は各地区上位3チーム＋ワイルドカード2チームの計8枠です。バッジは<strong>現在の順位</strong>でのCS圏内（<span class="cs-badge east">東3位以内</span><span class="cs-badge west">西3位以内</span><span class="cs-badge wild">ワイルドカード</span>）を示し、太い線の上が<strong>進出確率の上位8チーム</strong>です。バッジがあるのに線の下にいるチーム（京都）は、現在の圏内から落ちる見込みが高いチームです。</p>
  </details>
  <div class="table-wrap"><table class="data" id="cs-tbl">__CS_TABLE__</table></div>
  <p class="note">確率は「いま推定した地力が残りシーズンも続く」前提のシミュレーション結果です。怪我・移籍・勢いの変化は含みません。同率は等確率で処理する近似です。</p>
</section>

<section class="block" id="adjusted">
  <div class="sec-head">
    <p class="sec-kicker">ADJUSTED STANDINGS</p>
    <h2>今の順位と、日程を補正した推定順位</h2>
  </div>
  <p class="guide"><strong>読み方：</strong>「現在の順位」は勝率による全体順位、「推定順位」は日程の優劣を差し引いた地力の順位です。推定には、バックテストで最も勝敗予想が当たった得失点差モデル（<a href="#backtest">検証はこちら</a>）を使っています。順位差が▲（青）なら「きつい日程なのに勝っている＝実力は順位以上」、▼（橙）なら「楽な日程で順位が嵩上げされている可能性」です。緑の行は、現在の順位でチャンピオンシップ（CS）圏内に入っているチームです。</p>
  <div class="table-wrap"><table class="data" id="adj-tbl">__ADJ_TABLE__</table></div>
  <p class="note">日程分は「平均的な日程だった場合と比べて、実際の日程で何勝得したか」（方法4の分解）。詳しい根拠は<a href="#sec1">結果1</a>と<a href="#sec2">結果2</a>にあります。</p>
</section>

<section class="block" id="conclusion">
  <div class="sec-head">
    <p class="sec-kicker">CONCLUSION</p>
    <h2>結論を先に</h2>
  </div>
  <div class="concl-grid">
    <article class="concl-card real">
      <h3>名古屋D <span class="record">22勝3敗</span><span class="tag real">本物</span></h3>
      <p class="keynum">勝率1位 → 地力1位／日程分 −0.34勝</p>
      <p>相手の強さや会場の偏りを差し引いても地力1位で、日程の助けはほぼありません。</p>
      <a class="evidence" href="#sec1">根拠を見る →</a>
    </article>
    <article class="concl-card up">
      <h3>京都 <span class="record">17勝10敗</span><span class="tag up">嵩上げあり</span></h3>
      <p class="keynum">勝率7位 → 地力12位／日程分 +1.99勝</p>
      <p>楽な対戦相手で約2勝分得をしています。残り日程は逆にきついので、後半に順位が下がる可能性があります。</p>
      <a class="evidence" href="#sec2">根拠を見る →</a>
    </article>
    <article class="concl-card tough">
      <h3>仙台 <span class="record">21勝5敗</span>／東京SR <span class="record">20勝7敗</span><span class="tag tough">逆風の中で強い</span></h3>
      <p class="keynum">地力 仙台2位・東京SR3位／日程の逆風 約−1.4勝・−1.6勝</p>
      <p>特に東京SRは12月の勢いも含めると「いま最も強い」候補です。</p>
      <a class="evidence" href="#sec5">根拠を見る →</a>
    </article>
    <article class="concl-card luck">
      <h3>富山 <span class="record">16勝12敗</span><span class="tag luck">接戦を拾っている</span></h3>
      <p class="keynum">得失点差 −61／運分 +3.72勝（突出）</p>
      <p>得失点差がマイナスなのに勝ち越しています。ただし日程も楽だった（+2.14勝）ため、後半は苦しくなる見込みです。</p>
      <a class="evidence" href="#sec2">根拠を見る →</a>
    </article>
    <article class="concl-card up wide">
      <h3>広島 <span class="record">22勝5敗</span><span class="tag up">少し割り引きを</span></h3>
      <p class="keynum">勝率2位 → 地力6位／日程と運で約+2.2勝</p>
      <p>勝ち星の多さほど地力は抜けていません。順位を読むときは少し割り引いて見るのがよさそうです。</p>
      <a class="evidence" href="#sec1">根拠を見る →</a>
    </article>
  </div>
</section>

<section class="block" id="why">
  <div class="sec-head">
    <p class="sec-kicker">MOTIVATION</p>
    <h2>なぜ調べたか</h2>
  </div>
  <p>シーズンの途中では、各チームの対戦相手がそろっていません。強い相手ばかりと当たってきたチームは実力より順位が低く見え、弱い相手ばかりと当たってきたチームは高く見えます。ホーム試合の多さや消化試合数の違いも効きます。このサイトでは、__ASOF_FULL__時点の__PLAYED__試合を使って、「日程の影響を差し引いた地力の順位」「勝ち星のうち何勝分が日程のおかげか」「残り日程は誰に楽か」「いま勢いがあるのは誰か」を、統計の手法を変えながら確かめます。</p>
  <p>順位表を見るとき、私たちはつい「上位のチームは強い」と読みます。でも、シーズンの途中では各チームの対戦相手がそろっていません。</p>
  <ul class="bias-list">
    <li>強いチームばかりと当たってきたチームは、実力より順位が低く見える</li>
    <li>弱いチームばかりと当たってきたチームは、実力より順位が高く見える</li>
    <li>ホーム試合が多いチームは有利、アウェーが多いチームは不利</li>
    <li>消化した試合数もチームごとに違う（この時点で24〜29試合）</li>
  </ul>
  <p>60試合を戦い切れば対戦相手はほぼ均等になりますが、シーズン中盤の順位は日程の偏りを強く受けます。そこで、次の4つの問いを複数の統計手法で確かめました。手法ごとに「見ているもの」が違うので、比べること自体にも意味があります。</p>
  <div class="q-grid">
    <div class="q-card"><span class="q-num">問い 1</span><p>日程の影響を差し引いた「地力」の順位はどうなるか</p></div>
    <div class="q-card"><span class="q-num">問い 2</span><p>各チームの勝ち星のうち、何勝分が「日程の楽さ」のおかげか</p></div>
    <div class="q-card"><span class="q-num">問い 3</span><p>残りの日程は誰に楽で、誰にきついか</p></div>
    <div class="q-card"><span class="q-num">問い 4</span><p>シーズンを通した平均の強さではなく、「いま」強いのは誰か</p></div>
  </div>
  <p class="note" id="meta"></p>
</section>
"""

html += """
<section class="block" id="methods">
  <div class="sec-head">
    <p class="sec-kicker">METHODS</p>
    <h2>使った7つの方法</h2>
    <p class="method">各カードを開くと、直感的な説明と「分かること／分からないこと」が読めます。結果だけ見たい人は<a href="#results">結果へ進む</a>。各手法の詳しい解説は<a href="methods/index.html">手法解説ページ</a>にあります。</p>
  </div>
  <div class="method-list">

    <details class="method-card">
      <summary><span class="method-num">方法 1</span><span class="method-name">素の勝率</span><span class="method-tagline">公式順位そのもの</span><span class="method-toggle"></span></summary>
      <div class="method-body">
        <p>勝った試合の割合です。誰でも分かる反面、「誰に勝ったか」を一切見ていません。弱い相手に10勝したチームと、強い相手に10勝したチームが同じ評価になります。これが比較の出発点（ベースライン）です。</p>
      <p class="note"><a href="methods/winpct.html">▶ 素の勝率の詳しい解説ページ</a></p>
      </div>
    </details>

    <details class="method-card">
      <summary><span class="method-num">方法 2</span><span class="method-name">Bradley-Terry</span><span class="method-tagline">「強い相手に勝つほど価値が高い」を数式にしたもの</span><span class="method-toggle"></span></summary>
      <div class="method-body">
        <p>各チームに「地力」を表す数値 β（ベータ）を持たせて、勝つ確率を次のように置きます。意味はシンプルで、<strong>地力の差が大きいほど勝ちやすく、差がゼロなら五分五分</strong>。ホームチームには少しだけ上乗せ（ホーム補正）があります。</p>
        <p class="formula">\\[P(A\\text{が}B\\text{に勝つ})=\\frac{1}{1+\\exp\\{-(\\beta_A-\\beta_B+h)\\}}\\]</p>
        <p>β は最初から分かっているわけではないので、実際の全351試合の結果にいちばんよく合う β の組み合わせをコンピュータで探します（最尤推定といいます）。強い相手に勝った試合は「地力が高いはずだ」という証拠として強く効き、弱い相手への勝利はあまり効きません。こうして、対戦相手の偏りを自動的に差し引いた地力ランキングが得られます。</p>
        <div class="know-grid">
          <div class="know"><strong>分かること</strong><p>日程を補正した平均的な強さ。勝率順位との差が「日程による嵩上げ／目減り」の目安になります。</p></div>
          <div class="know"><strong>分からないこと</strong><p>1点差の勝ちも30点差の勝ちも同じ扱いです。序盤の試合も直近の試合も同じ重みなので、「いまの勢い」は見えません。</p></div>
        </div>
      <p class="note"><a href="methods/bradley-terry.html">▶ Bradley-Terryの詳しい解説ページ</a></p>
      </div>
    </details>

    <details class="method-card">
      <summary><span class="method-num">方法 3</span><span class="method-name">得失点差モデル</span><span class="method-tagline">点差まで使うと地力が早く分かる</span><span class="method-toggle"></span></summary>
      <div class="method-body">
        <p>「勝った／負けた」だけでなく「何点差だったか」も情報です。30点差で勝ち続けるチームと、1点差で勝ち続けるチームでは、前者の方が地力が高いはずです。そこで試合の点差を次のように置いて、μ（ミュー、「平均的な相手に何点差をつけられるか」）を推定します。μ が分かれば勝つ確率にも換算できます。</p>
        <p class="formula">\\[\\text{点差}=\\mu_{\\text{ホーム}}-\\mu_{\\text{アウェー}}+h_{\\text{pts}}+\\varepsilon,\\qquad \\varepsilon\\sim N(0,\\sigma^2)\\]</p>
        <div class="know-grid">
          <div class="know"><strong>分かること</strong><p>勝敗だけより情報量が多いので、少ない試合数でも地力が安定して推定できます。「接戦を拾って勝ち星だけ嵩んでいる」チームも見つけられます。</p></div>
          <div class="know"><strong>分からないこと</strong><p>試合終盤の消化試合（ガベージタイム）や主力温存で点差が実力を反映しない試合には弱いです。</p></div>
        </div>
      <p class="note"><a href="methods/margin.html">▶ 得失点差モデルの詳しい解説ページ</a></p>
      </div>
    </details>

    <details class="method-card">
      <summary><span class="method-num">方法 4</span><span class="method-name">勝ち星の分解</span><span class="method-tagline">地力・日程・運に分ける（この分析の中心）</span><span class="method-toggle"></span></summary>
      <div class="method-body">
        <p>各チームの実際の勝ち星を、3つの要素に分解します。地力分 ＋ 日程分 ＋ 運分 ＝ 実際の勝ち星、になるように作ってあります。たとえば京都は「日程分 +1.99勝」なので、平均的な日程だったら勝ち星は約2つ少なかった、という読み方をします。</p>
        <table class="mini">
          <tr><th>要素</th><th>意味</th><th>例えると</th></tr>
          <tr><td><strong>地力分</strong></td><td>平均的な相手と、ホーム・アウェー半々で同じ試合数を戦ったら何勝していたか</td><td>「素の実力」</td></tr>
          <tr><td><strong>日程分</strong></td><td>実際の対戦相手・会場の偏りで、期待勝ち星が何勝増減したか</td><td>「くじ運の良さ」</td></tr>
          <tr><td><strong>運分</strong></td><td>期待勝ち星と実際の勝ち星の差。接戦を拾えた／落とした分</td><td>「勝負強さ＋偶然」</td></tr>
        </table>
        <p class="note">注意：「運分」は本当に運だけではありません。接戦での戦術や勝負強さのような、モデルに入れていない実力もここに混ざります。「モデルで説明できなかった分」と読むのが正確です。</p>
      <p class="note"><a href="methods/decomposition.html">▶ 勝ち星の分解の詳しい解説ページ</a></p>
      </div>
    </details>

    <details class="method-card">
      <summary><span class="method-num">方法 5</span><span class="method-name">残り日程の難易度</span><span class="method-tagline">後半戦の見通し</span><span class="method-toggle"></span></summary>
      <div class="method-body">
        <p>残り429試合の対戦カードは決まっているので、「残りの相手は平均してどれくらい強いか」と「この地力のままなら最終的に何勝するか」を計算できます。序盤に楽な日程だったチームは、後半にきつい日程が待っていることが多く、順位の変動を予測する材料になります。</p>
        <p class="note">注意：地力が後半も変わらないという仮定の計算です。怪我や移籍は織り込んでいません。「予測」ではなく「いまの地力が続いた場合の目安」です。</p>
      <p class="note"><a href="methods/remaining.html">▶ 残り日程の難易度の詳しい解説ページ</a></p>
      </div>
    </details>

    <details class="method-card">
      <summary><span class="method-num">方法 6</span><span class="method-name">Dynamic win-lose score</span><span class="method-tagline">「強い相手に勝つとボーナス、古い試合は忘れる」</span><span class="method-toggle"></span></summary>
      <div class="method-body">
        <p>Motegi &amp; Masuda (2012) が提案した、ネットワーク型のランキング手法です。各チームが「勝ちスコア」と「負けスコア」を持ち、試合ごとに更新します。</p>
        <ul>
          <li>勝ったチームは「1 ＋ 0.3 × 相手の勝ちスコア」をもらう。<strong>よく勝っている相手を倒すほどボーナスが大きい</strong>（間接勝利を数える、といいます）</li>
          <li>負けたチームは「1 ＋ 0.3 × 相手の負けスコア」のペナルティ。<strong>よく負けている相手に負けるほど痛い</strong></li>
          <li>時間が経つと全チームのスコアが少しずつ減衰する（半減期は約35日に設定）。<strong>古い勝利はだんだん忘れられる</strong></li>
        </ul>
        <p>Bradley-Terry が「シーズン全体を一括で見て平均的な地力を出す」のに対し、こちらは試合の順番に沿って更新するので、<strong>直近の勢い（フォーム）を拾います</strong>。スコアの推移グラフ自体が見どころです。</p>
        <p class="note">注意：ホーム／アウェーの区別がありません。スコアの絶対値に勝率のような意味はないので、順位と推移の形で読みます。</p>
      <p class="note"><a href="methods/dynamic-winlose.html">▶ Dynamic win-lose scoreの詳しい解説ページ</a></p>
      </div>
    </details>

    <details class="method-card">
      <summary><span class="method-num">方法 7</span><span class="method-name">Elo</span><span class="method-tagline">格上を倒すと大きく上がるレーティング</span><span class="method-toggle"></span></summary>
      <div class="method-body">
        <p>チェスで使われてきた古典的なレーティングで、スポーツ分析でも広く使われます。全チーム1500点からスタートし、試合ごとに次の式で更新します。予想勝率はレーティング差から計算します。<strong>格上を倒すと大きく上がり、格下に負けると大きく下がる</strong>のが特徴です。ホームチームには43点の上乗せをして予想します（この値は方法2の推定から換算し、手法間で揃えました）。</p>
        <p class="formula">\\[R^{\\text{new}}=R^{\\text{old}}+K\\,(S-E),\\qquad K=20\\]</p>
        <div class="know-grid">
          <div class="know"><strong>分かること</strong><p>Bradley-Terry と同じ確率の考え方なので解釈が一貫しつつ、試合順も少し反映します。「平均的な地力」と「直近の勢い」の中間くらいの見方です。</p></div>
          <div class="know"><strong>分からないこと</strong><p>序盤は全チーム1500点スタートの仮定の影響が残ります。更新の大きさ（K=20）の選び方で直近重視の度合いが変わります。</p></div>
        </div>
      <p class="note"><a href="methods/elo.html">▶ Eloの詳しい解説ページ</a></p>
      </div>
    </details>
  </div>

  <h3 style="margin:28px 0 6px">手法の使い分けまとめ</h3>
  <table class="mini">
    <tr><th>知りたいこと</th><th>向いている手法</th></tr>
    <tr><td>公式の順位</td><td>1. 素の勝率</td></tr>
    <tr><td>日程を差し引いた平均的な強さ</td><td>2. Bradley-Terry / 3. 得失点差モデル</td></tr>
    <tr><td>勝ち星のうち日程のおかげは何勝か</td><td>4. 分解</td></tr>
    <tr><td>後半戦の見通し</td><td>5. 残り日程</td></tr>
    <tr><td>いまの勢い・調子の推移</td><td>6. Dynamic win-lose score / 7. Elo</td></tr>
  </table>
</section>

<div id="results">
  <div class="sec-head" style="margin:8px 4px 18px">
    <p class="sec-kicker">RESULTS</p>
    <h2 style="font-size:clamp(22px,3vw,28px);margin:0">結果</h2>
  </div>
  <p class="note" id="chartwarn" style="display:none;color:var(--orange);font-weight:bold">グラフを読み込めませんでした。通信環境を確認するか、表をご覧ください。</p>

  <article class="result-card" id="sec1">
    <div class="sec-head">
      <p class="sec-kicker">結果 1</p>
      <h2>順位表と地力はどれだけ違う？</h2>
      <p class="method">方法1 素の勝率 ／ 方法2 Bradley-Terry（強い相手に勝つほど価値が高い、として地力を推定）</p>
    </div>
    <p class="guide"><strong>読み方：</strong>「勝率順位」が公式の順位、「地力順位」が対戦相手の強さとホーム／アウェーの偏りを差し引いた順位です。順位差が▲（青）なら「きつい日程なのに勝っている」、▼（橙）なら「楽な日程で順位が嵩上げされている可能性」です。</p>
    <div class="table-wrap"><table class="data" id="tbl"></table></div>
    <details class="full-table"><summary>全指標の表を見る（点差モデル・勢い・残り日程まで含む19列）</summary>
    <p class="note">mu順位は点差まで使った地力、DWL順位・Elo順位は直近の勢いを重視する順位（結果5）です。</p>
    <div class="table-wrap"><table class="data" id="tblfull"></table></div>
    </details>
  </article>

  <article class="result-card" id="sec2">
    <div class="sec-head">
      <p class="sec-kicker">結果 2</p>
      <h2>日程のおかげは何勝分？</h2>
      <p class="method">方法4 勝ち星の分解（地力分＋日程分＋運分 ＝ 実際の勝ち星）</p>
    </div>
    <p class="guide"><strong>読み方：</strong>まず上のグラフで「日程分」だけを見てください。右に伸びるほど日程に恵まれ（橙）、左に伸びるほど日程がきつかった（青）チームです。下の分解グラフでは、灰青の「地力分」は平均的な相手・ホーム半々で戦ったら何勝していたか、「運分」（紫）は接戦を拾えた／落とした分です。0より左の棒は勝ち星を減らした分で、右側の合計から左側を引くと実際の勝ち星（チーム名の横の数字）になります。なお「運分」には接戦の勝負強さのような実力も混ざります。</p>
    <div class="chart bar"><canvas id="sched" role="img" aria-label="チームごとの日程分（勝ち星換算）の棒グラフ"></canvas></div>
    <div class="chart bar"><canvas id="decomp" role="img" aria-label="勝ち星を地力分・日程分・運分に分解した積み上げ棒グラフ"></canvas></div>
    <p class="note">期待勝ち星は点差モデル（方法3）から変換した勝率で計算。分解グラフは勝率順に並べた。</p>
  </article>

  <article class="result-card" id="sec3">
    <div class="sec-head">
      <p class="sec-kicker">結果 3</p>
      <h2>本当に強いのはどこ？</h2>
      <p class="method">方法2 Bradley-Terry ／ 方法3 得失点差モデル（点差まで使う地力）</p>
    </div>
    <p class="guide"><strong>読み方：</strong>2つの方法で推定した「地力」のランキングです。棒が右に長いほど強く、0が平均です。2つの棒の長さが大きく違うチームは「勝ち星の割に点差が伴っていない（またはその逆）」ことを示します。たとえば富山は勝率の割に点差ベースの地力が低く、接戦を拾って勝ってきたことが分かります。</p>
    <div class="chart bar2"><canvas id="beta" role="img" aria-label="勝敗ベースと点差ベースの地力ランキング棒グラフ"></canvas></div>
  </article>

  <article class="result-card" id="sec4">
    <div class="sec-head">
      <p class="sec-kicker">結果 4</p>
      <h2>残り日程が楽なのは？</h2>
      <p class="method">方法5 残り日程の難易度と最終勝ち星の目安</p>
    </div>
    <p class="guide"><strong>読み方：</strong>残りの対戦相手が平均してどれくらい強いかを示します。左（橙）に伸びるほど残り日程が楽で、右（青）に伸びるほどきつい日程です。序盤に楽な日程だったチーム（富山・京都・川崎・横浜BC）は後半にきつい日程が待っていて、日程の偏りはシーズンを通せば均されていきます。最終勝ち星の目安は結果1の表の「最終予測」列にあります（いまの地力が続いた場合の計算で、怪我や移籍は含みません）。</p>
    <div class="chart bar"><canvas id="remain" role="img" aria-label="残り日程の難易度の棒グラフ"></canvas></div>
  </article>

  <article class="result-card" id="sec5">
    <div class="sec-head">
      <p class="sec-kicker">結果 5</p>
      <h2>いま勢いがあるのは？</h2>
      <p class="method">方法6 Dynamic win-lose score ／ 方法7 Elo（直近の勢いを追う動的スコア）</p>
    </div>
    <p class="guide"><strong>読み方：</strong>ここまでは「シーズンを通した平均の強さ」でしたが、この節は「いまの勢い」を見ます。Dynamic win-lose scoreは「よく勝っている相手を倒すとボーナスが大きく、古い勝利は少しずつ忘れられる」スコア、Eloは「格上を倒すと大きく上がり、格下に負けると大きく下がる」レーティングです。同じチームは2つのグラフで同じ色にしてあります。右端で上にいるチームが直近で勢いのあるチームです。東京SRがDynamic win-lose scoreで1位なのは、12月に上位・中位を倒し続けたためです。</p>
    <p class="note" id="dynnote"></p>
    <div class="chart line"><canvas id="dwl" role="img" aria-label="Dynamic win-lose scoreの推移グラフ"></canvas></div>
    <div class="chart line"><canvas id="elo" role="img" aria-label="Eloレーティングの推移グラフ"></canvas></div>
  </article>
</div>

<section class="block" id="forecast">
  <div class="sec-head">
    <p class="sec-kicker">FORECAST</p>
    <h2>今後の予想：残り429試合を5つの方法でシミュレーション</h2>
    <p class="method">方法2 Bradley-Terry ／ 方法3 得失点差モデル ／ 方法7 Elo ／ 方法6 Dynamic win-lose score ／ 方法1 素の勝率（参考）</p>
  </div>
  <p>ここまでは「これまでの順位をどう読むか」でした。今度は逆に、<strong>残りの試合がどうなるか</strong>を予想します。やり方はシンプルで、各手法が見積もった「この試合はホームが何%で勝つか」を使って、残り429試合すべてをサイコロのように振り、シーズンを最後まで進める——これを10,000回繰り返します（モンテカルロ・シミュレーションといいます）。10,000回のうち何回そのチームがプレーオフに進んだかが、そのまま「進出確率」になります。</p>
  <p>プレーオフ進出枠は、各地区上位3チーム（計6）と、残り20チームのうち上位2チーム（ワイルドカード）の計8チームです（B.LEAGUEリーグ戦試合実施要項 第9条）。同率で並んだ場合は、公式には当該チーム間の対戦成績などで決まりますが、ここでは簡易に「同率なら等確率で上位になる」として計算しています。</p>
  <p class="guide"><strong>読み方：</strong>下のボタンで手法を切り替えると、最終勝ち星の見込みが変わります。棒は「10,000回のうち真ん中の90%が収まる範囲」、点は平均です。手法で大きく違うチームは、それだけ「見方によって評価が割れる」チームです。たとえば東京SRは、直近の勢いを重視するDynamic win-lose scoreでは最終49.7勝と東地区優勝も狙える位置ですが、シーズン平均寄りのEloでは41.6勝まで下がります。逆に京都は、楽な日程で稼いだ勝率をそのまま使う素の勝率では34.9勝・進出確率38%ですが、日程を補正するBradley-Terry／得失点差モデルでは32〜33勝・進出確率3.5〜4.7%まで下がります。</p>
  <div class="method-switch" id="fc-switch" role="group" aria-label="予想手法の切り替え"></div>
  <div class="chart bar2"><canvas id="fc-wins" role="img" aria-label="手法別の最終勝ち星の見込みと90%区間"></canvas></div>
  <p class="note" id="fc-note"></p>
  <h3 style="margin:28px 0 6px">プレーオフ進出確率（手法別）</h3>
  <p class="guide"><strong>読み方：</strong>上位6チーム（名古屋D・仙台・東京SR・群馬・広島・A東京）はどの手法でもほぼ確実です。争いは残り2枠で、三河・琉球・三遠・北海道あたりが中心です。12月30日に琉球が三河との直接対決（延長84-81）を制し、富山が三遠を破ったことで、得失点差モデルでは琉球が確率上位8チームに入り、三遠がその下に落ちました。ただしDynamic win-lose scoreだけは、12月に勢いのあった北海道・長崎を高く、逆に三遠・三河を低く見ています。「勢いが続くかどうか」で予想が割れる、ということです。</p>
  <div class="chart bar"><canvas id="fc-po" role="img" aria-label="手法別のプレーオフ進出確率"></canvas></div>
  <details class="full-table"><summary>全チーム×全手法の予想表を見る</summary>
  <p class="note">最終勝ち星の期待値（平均）と、地区優勝確率／プレーオフ進出確率です。</p>
  <div class="table-wrap"><table class="data" id="fc-tbl"></table></div>
  </details>
  <p class="note">注意：この予想は「いま推定した地力・勢いが残りシーズンもそのまま続く」前提です。怪我、移籍、戦術の変化、勢いの反動は入っていません。確率が高い＝必ずそうなる、ではなく、「いまの材料ではそのくらい」という読み方をしてください。</p>
</section>

<section class="block" id="backtest">
  <div class="sec-head">
    <p class="sec-kicker">BACKTEST</p>
    <h2>どの手法が一番当たるか（バックテスト）</h2>
    <p class="method">未来の情報を使わずに、過去の試合で勝敗予想の当たり具合を検証</p>
  </div>
  <p>手法が7つもあると、「結局どれが一番当たるの？」が気になります。そこで、実施済み試合を使って<strong>バックテスト</strong>をしました。やり方は2通りです。</p>
  <ul>
    <li><strong>ホールドアウト</strong>: 試合を時系列順に並べ、前半8割で各手法を学習し、後半2割の勝敗を予測します。全手法とも学習期間の推定値で固定します。</li>
    <li><strong>逐次評価</strong>: 最初の約100試合を初期学習として、それ以降の各試合を「直前までの情報だけ」で予測します。静的手法（Bradley-Terry・得失点差）は20試合ごとに再推定し、動的手法（Elo・Dynamic win-lose・素の勝率）は試合ごとに更新します。</li>
  </ul>
  <p>同一日の試合はその日の開始時点の情報で予測し、同日内の結果は使いません（未来情報の混入＝リークの防止）。評価指標は<strong>正解率</strong>（勝つと予想した側が実際に勝った割合）に加え、確率の質を見る<strong>log loss</strong>と<strong>Brier score</strong>（どちらも小さいほど良い）を使います。「70%で勝つ」と言って本当に7割勝つか、という確率の正直さも評価するためです。</p>
  <p class="guide"><strong>読み方：</strong>下の表とグラフで手法を比べます。結論を先に言うと、<strong>得失点差モデルが両方の評価で最も良く</strong>、Bradley-Terryが僅差で続きます。点差という追加情報が効いている形です。Eloと素の勝率はその次で、Dynamic win-lose scoreは正解率こそ悪くないものの、確率が極端になりすぎてlog lossでは最下位（コインフリップより悪い）でした。「勢いの可視化」には向いても、「勝率の数字」としては較正に課題がある、という結果です。</p>
  <div class="table-wrap"><table class="data" id="bt-tbl"></table></div>
  <p class="note" id="bt-note"></p>
  <div class="chart line"><canvas id="bt-chart" role="img" aria-label="手法別のバックテスト成績（正解率とlog loss）"></canvas></div>
  <p class="note">注意：ホールドアウトの評価は71試合しかなく、正解率の標準誤差は±6ポイント程度あります。手法間の数ポイントの差は誤差の範囲で、順位を断定できるものではありません。逐次評価（244試合）の方が安定した比較になりますが、それでも「得失点差モデルとBradley-Terryが上位グループ」という大枠の読み方が適切です。</p>
</section>

<section class="block" id="network">
  <div class="sec-head">
    <p class="sec-kicker">NETWORK</p>
    <h2>勝敗をネットワークで見る</h2>
    <p class="method">チーム＝ノード、試合結果＝エッジ（敗者→勝者）。中心性・コミュニティ・三つ巴</p>
  </div>
  <p>チームを点（ノード）、試合結果を線（エッジ）としてつなぐと、リーグ全体が1つのネットワークになります。ここでは勝敗エッジを「敗者→勝者」の向きとし（負けた相手が勝者に「投票」するイメージ）、対戦カードのネットワークは向きなし・重み＝対戦回数とします。</p>
  <p class="guide"><strong>読み方：</strong>下の図で、丸の色は地区（青＝東、橙＝西）、大きさはprestige（強い相手を倒すほど大きくなる中心性。PageRankと同じ考え方）、線の太さは対戦回数です。近くに描かれているチーム同士は対戦が多い関係にあります。</p>
  __NETWORK_SVG__
  <p class="note" id="net-note"></p>
  <div class="table-wrap"><table class="data" id="net-tbl"></table></div>
  <p class="note">正直な結論として、ネットワークで見ても新しい構造はあまり出てきませんでした。中心性は地力の順位とほぼ同じ情報を返し、コミュニティは地区構造を弱く反映する程度、三つ巴の頻度も「地力の全順序＋偶然」で説明できる範囲でした。つまりこのリーグでは、相性のような循環構造よりも、地力の序列と日程の偏りの方が支配的だ、ということです。それ自体が、Bradley-Terryのような「1次元の地力」で順位を語る分析の前提を支える結果でもあります。</p>
</section>


<section class="block" id="past">
  <div class="sec-head">
    <p class="sec-kicker">PAST SEASONS</p>
    <h2>昨年・一昨年でも同じ分析をしてみる</h2>
    <p class="method">2025-26（780試合）／2024-25（719試合）。出典は公式 bleague.jp の日程・結果ページで、公式最終順位表と全チームの勝敗・得失点差が完全一致することを検証済み</p>
  </div>
  <p>今季と同じ得失点差モデルで、過去2シーズンの<strong>最終順位と推定順位の違い</strong>、そして日程分を計算しました。シーズンを戦い切れば日程の偏りは消えるはず——と思いきや、<strong>2025-26は最終順位でも日程分が平均0.86勝、最大2.22勝残っていました</strong>。2025-26は「追加対戦相手」を任意に選ぶ方式（自地区4クラブ・他地区1クラブと追加の2回戦）だったため、対戦相手の当たり外れが最後まで順位に残る構造です。2024-25（3地区制）は平均0.71勝・最大1.31勝で、やや小さめでした。</p>
  <p class="guide"><strong>読み方：</strong>今季の冒頭の表と同じ形式です。「最終順位」は勝率順、「推定順位」は日程を差し引いた地力順。たとえば2025-26の宇都宮は東地区1位（全体2位）でしたが推定7位で、日程分は−1.72勝（きつい日程の中で勝っていた側）です。逆に越谷は日程分+1.63勝の追い風がありました。</p>
  __PAST_TABLES__
  <p class="note">チーム構成はシーズンで違います（2024-25は24チーム3地区、2025-26は26チーム2地区、2026-27 PREMIERはライセンス審査で入れ替えあり）。シーズンをまたいだ地力の直接比較はしていません。2024-25は中止・不成立の1試合（滋賀vs三遠）があるため719試合です。</p>
</section>

<section class="block" id="limits">
  <div class="sec-head">
    <p class="sec-kicker">LIMITS</p>
    <h2>限界と注意</h2>
  </div>
  <ul>
    <li>まだシーズン中盤（消化率4割強）で、地力の推定には誤差があります。順位が数個入れ替わる程度の不確かさはあるので、数字は目安として読んでください。</li>
    <li>チームの地力は怪我・移籍・戦術の浸透でシーズン中に変わります。結果1〜4は「平均の強さ」、結果5は「直近の勢い」を見ているので、両者の差はその変化の表れでもあります。</li>
    <li>データのカットオフは2026年12月30日です。12月30日の7試合は、当時の出典ページ（DAZN）の表が未反映だったため、公式サイト・報道の結果から手動で投入しました。その後、出典をB.LEAGUE公式サイトへ切り替え、実施済み全試合の一致を照合済みです。</li>
    <li>手法の詳しい解説と数式、データと再現方法は <a href="https://github.com/gghatano/b-league-schedule">リポジトリのREADME</a> にあります。</li>
  </ul>
</section>


<section class="block" id="references">
  <div class="sec-head">
    <p class="sec-kicker">REFERENCES</p>
    <h2>参考文献</h2>
  </div>
  <ol class="refs">
    <li>Bradley, R. A. &amp; Terry, M. E. (1952). Rank analysis of incomplete block designs: I. The method of paired comparisons. <em>Biometrika</em>, 39(3/4), 324–345.</li>
    <li>Elo, A. E. (1978). <em>The Rating of Chessplayers, Past and Present</em>. Arco.</li>
    <li>Motegi, S. &amp; Masuda, N. (2012). A network-based dynamical ranking system for competitive sports. <em>Scientific Reports</em>, 2, 904. <a href="https://doi.org/10.1038/srep00904">doi:10.1038/srep00904</a></li>
    <li>Park, J. &amp; Newman, M. E. J. (2005). A network-based ranking system for US college football. <em>Journal of Statistical Mechanics</em>, 2005(10), P10014.</li>
    <li>Page, L., Brin, S., Motwani, R. &amp; Winograd, T. (1999). The PageRank citation ranking: Bringing order to the web. Stanford InfoLab Technical Report.</li>
    <li>Blondel, V. D., Guillaume, J.-L., Lambiotte, R. &amp; Lefebvre, E. (2008). Fast unfolding of communities in large networks. <em>Journal of Statistical Mechanics</em>, 2008(10), P10008.（Louvain法）</li>
    <li>B.LEAGUE「リーグ戦試合実施要項」第9条（チャンピオンシップ進出枠：各地区上位3クラブ＋ワイルドカード2クラブ）。</li>
    <li>データ出典: B.LEAGUE公式サイト「日程・結果」（2027年1月1日にDAZNまとめページから切り替え、実施済み351試合全件の一致を照合済み）。</li>
  </ol>
  <p class="note">各手法の解説ページ（<a href="methods/index.html">methods/</a>）にも、手法ごとの参考文献を載せています。</p>
</section>

<footer>
  B.LEAGUE PREMIER 2026-27 日程の恵まれ度分析｜2026年12月30日時点・351試合<br>
  <a href="https://github.com/gghatano/b-league-schedule">github.com/gghatano/b-league-schedule</a>
</footer>
</main>
</div>
"""

html += """
<script>
const D = __DATA__;
const T = D.teams, M = D.meta;

/* ===== scrollspy: 現在位置のハイライト ===== */
(function(){
  const links = document.querySelectorAll('[data-spy]');
  const byId = {};
  links.forEach(a=>{ (byId[a.dataset.spy] ||= []).push(a); });
  const targets = Object.keys(byId).map(id=>document.getElementById(id)).filter(Boolean);
  let current = null;
  function setActive(id){
    if (id === current) return;
    current = id;
    links.forEach(a=>a.classList.toggle('active', a.dataset.spy === id));
    // 結果の子セクションにいる間はヘッダーの「結果」も点灯
    if (/^sec[1-5]$/.test(id||'')){
      document.querySelectorAll('nav.topnav a[data-spy="results"]')
        .forEach(a=>a.classList.add('active'));
    }
  }
  const io = new IntersectionObserver(entries=>{
    // 画面上部1/3に入っているセクションのうち、最も下にあるものを現在位置とする
    let best = null;
    for (const e of entries){
      if (e.isIntersecting) best = e.target.id;
    }
    if (best) setActive(best);
  }, {rootMargin:'-20% 0px -65% 0px', threshold:0});
  targets.forEach(t=>io.observe(t));
})();

document.getElementById('meta').textContent =
 `対象は2026-09-22〜${M.cutoff} の ${M.played}試合（残り${M.remaining}試合は2026-12-30〜2027-05-02）。
  参考までに、同格同士の対戦ではホームチームの勝率が約${(M.home_winpct*100).toFixed(1)}%、
  点差換算で約+${M.home_pts.toFixed(1)}点の有利さでした。バスケットボールとしては控えめなホーム優位で、
  日程の偏りとしては「ホームの多さ」より「誰と当たったか」の方が効いています。`;

const byWin = [...T].sort((a,b)=>a.winpct_rank-b.winpct_rank);
function diffCell(r){
  const d = r.winpct_rank - r.beta_rank;
  const cls = d>0?'up':(d<0?'down':'');
  const mark = d>0?'▲ +':(d<0?'▼ ':'');
  return `<td class="${cls}">${mark}${d}</td>`;
}
let rows = `<caption>公式順位と、日程を差し引いた地力順位の比較（全体26チーム）</caption>
<thead><tr><th scope="col">チーム</th><th scope="col">勝-敗</th><th scope="col">勝率順位</th>
<th scope="col">地力順位</th><th scope="col">順位差</th>
<th scope="col">日程分(勝)</th><th scope="col">運分(勝)</th><th scope="col">最終予測(勝)</th></tr></thead><tbody>`;
for (const r of byWin){
  rows += `<tr><td class="team">${r.short}</td><td>${r.wins}-${r.losses}</td>
  <td>${r.winpct_rank}</td><td>${r.beta_rank}</td>${diffCell(r)}
  <td>${r.sched_wins>=0?'+':''}${r.sched_wins.toFixed(2)}</td>
  <td>${r.luck_wins>=0?'+':''}${r.luck_wins.toFixed(2)}</td>
  <td>${r.proj_final_wins.toFixed(1)}</td></tr>`;
}
document.getElementById('tbl').innerHTML = rows + '</tbody>';

let full = `<caption>全指標（全体26チーム）</caption>
<thead><tr><th scope="col">チーム</th><th scope="col">地区</th><th scope="col">勝-敗</th><th scope="col">勝率</th><th scope="col">勝率順位</th>
<th scope="col">β(BT)</th><th scope="col">BT順位</th><th scope="col">順位差</th><th scope="col">mu(点)</th><th scope="col">mu順位</th>
<th scope="col">DWL</th><th scope="col">DWL順位</th><th scope="col">Elo</th><th scope="col">Elo順位</th>
<th scope="col">日程分(勝)</th><th scope="col">運分(勝)</th><th scope="col">残り試合</th><th scope="col">残り相手β平均</th><th scope="col">最終予測(勝)</th></tr></thead><tbody>`;
for (const r of byWin){
  full += `<tr><td class="team">${r.short}</td><td>${r.conf}</td><td>${r.wins}-${r.losses}</td>
  <td>${r.winpct.toFixed(3)}</td><td>${r.winpct_rank}</td><td>${r.beta.toFixed(2)}</td>
  <td>${r.beta_rank}</td>${diffCell(r)}<td>${r.mu.toFixed(1)}</td>
  <td>${r.mu_rank}</td><td>${r.dwl.toFixed(1)}</td><td>${r.dwl_rank}</td>
  <td>${r.elo.toFixed(0)}</td><td>${r.elo_rank}</td>
  <td>${r.sched_wins>=0?'+':''}${r.sched_wins.toFixed(2)}</td>
  <td>${r.luck_wins>=0?'+':''}${r.luck_wins.toFixed(2)}</td><td>${r.rem_games}</td>
  <td>${r.rem_opp_beta_avg.toFixed(2)}</td><td>${r.proj_final_wins.toFixed(1)}</td></tr>`;
}
document.getElementById('tblfull').innerHTML = full + '</tbody>';

/* ===== バックテスト ===== */
const BT = __BACKTEST__;
(function(){
  const order = ['margin','bt','elo','winpct','dwl','home','coin'];
  let t = `<caption>手法別の勝敗予想の成績（ホールドアウト＝前半8割で学習し後半2割を予測／逐次評価＝直前までの情報で1試合ずつ予測）</caption>
<thead><tr><th scope="col">手法</th><th scope="col">ホールドアウト正解率</th><th scope="col">log loss</th><th scope="col">Brier</th>
<th scope="col">逐次評価正解率</th><th scope="col">log loss</th><th scope="col">Brier</th></tr></thead><tbody>`;
  for (const k of order){
    const h = BT.holdout[k], r = BT.rolling[k];
    t += `<tr><td class="team">${h.label}</td>
    <td>${(h.accuracy*100).toFixed(1)}%</td><td>${h.log_loss.toFixed(3)}</td><td>${h.brier.toFixed(3)}</td>
    <td>${(r.accuracy*100).toFixed(1)}%</td><td>${r.log_loss.toFixed(3)}</td><td>${r.brier.toFixed(3)}</td></tr>`;
  }
  document.getElementById('bt-tbl').innerHTML = t + '</tbody>';
  const hm = BT.meta.holdout, rm = BT.meta.rolling;
  document.getElementById('bt-note').textContent =
   `ホールドアウト: 学習${hm.train_n}試合（〜${hm.train_until}）、評価${hm.test_n}試合（${hm.test_from}〜${hm.test_until}）。` +
   `逐次評価: 初期学習${rm.initial_train_n}試合、評価${rm.test_n}試合。` +
   `動的手法を評価期間中も更新した場合（ホールドアウト）: ` +
   Object.values(BT.holdout_dynamic).map(r=>`${r.label} 正解率${(r.accuracy*100).toFixed(1)}%・log loss ${r.log_loss.toFixed(3)}`).join('、') + '。';
})();

/* ===== ネットワーク ===== */
const NET = __NETWORK__;
(function(){
  const c = NET.centrality, com = NET.community, cy = NET.cycles, mt = NET.meetings;
  document.getElementById('net-note').textContent =
   `prestige（中心性）と地力βの順位相関は ρ=${c.prestige_vs_beta.toFixed(2)}、勝率とは ρ=${c.prestige_vs_winpct.toFixed(2)} で、` +
   `中心性は地力順位とほぼ同じ情報を返します。媒介中心性（ネットワークの橋渡し役）は地力とほぼ無相関（ρ=${c.betweenness_vs_beta.toFixed(2)}）で、` +
   `対戦カードの偏り（誰と多く当たったか）を反映する指標になっています。` +
   `対戦回数のコミュニティ検出では${com.n_communities}つの塊が見つかりましたが、モジュラリティ Q=${com.modularity.toFixed(2)} と弱く、` +
   `地区分割との一致度（ARI）も ${com.ari_vs_conf.toFixed(2)} にとどまります。地区内平均${mt.intra_mean.toFixed(2)}回・地区間平均${mt.inter_mean.toFixed(2)}回と` +
   `対戦自体は地区内に偏っていますが、まだ未対戦の組み合わせが${mt.unmet}組（全${cy.total_pairs}組中）あり、構造はまだらです。` +
   `三つ巴（AがBに勝ち越し、BがCに勝ち越し、CがAに勝ち越す循環）は、勝ち越しが決まった${cy.decisive}組中${cy.cyclic}組（${(cy.cyclic_rate*100).toFixed(1)}%）。` +
   `地力βだけで結果を生成した場合の循環率は約${(cy.bt_sim_rate_mean*100).toFixed(1)}%で、実測とほぼ同じでした。` +
   `つまり「相性」のような循環構造が特別に強い証拠はなく、偶然の範囲です。`;
  const nodes = [...NET.nodes].sort((a,b)=>a.prestige_rank-b.prestige_rank);
  let t = `<caption>チーム別のネットワーク指標（prestige順）</caption>
<thead><tr><th scope="col">チーム</th><th scope="col">地区</th><th scope="col">prestige順位</th>
<th scope="col">地力β</th><th scope="col">勝った相手</th><th scope="col">負けた相手</th>
<th scope="col">媒介中心性</th><th scope="col">コミュニティ</th></tr></thead><tbody>`;
  for (const nd of nodes){
    t += `<tr><td class="team">${nd.short}</td><td>${nd.conf}</td><td>${nd.prestige_rank}</td>
    <td>${nd.beta.toFixed(2)}</td><td>${nd.beat_n}</td><td>${nd.lost_n}</td>
    <td>${nd.betweenness.toFixed(1)}</td><td>C${nd.community}</td></tr>`;
  }
  document.getElementById('net-tbl').innerHTML = t + '</tbody>';
})();

if (!window.Chart){
  document.getElementById('chartwarn').style.display = 'block';
} else {
const dark = window.matchMedia('(prefers-color-scheme: dark)').matches;
Chart.defaults.color = dark ? '#9db0c1' : '#5a6b7a';
Chart.defaults.borderColor = dark ? 'rgba(157,176,193,.12)' : 'rgba(90,107,122,.10)';
Chart.defaults.font.family = 'system-ui,-apple-system,"Hiragino Sans","Noto Sans JP",sans-serif';
const zeroGrid = {color:c=>c.tick.value===0?(dark?'#9db0c1':'#555'):(dark?'rgba(157,176,193,.10)':'rgba(90,107,122,.08)')} ;
const barOpts = (xTitle)=>({indexAxis:'y', responsive:true, maintainAspectRatio:false,
  interaction:{mode:'index',axis:'y',intersect:false},
  scales:{x:{title:{display:true,text:xTitle},grid:zeroGrid},
          y:{ticks:{autoSkip:false}}}});

const bySched = [...T].sort((a,b)=>b.sched_wins-a.sched_wins);
new Chart(document.getElementById('sched'), {type:'bar', data:{
  labels: bySched.map(r=>r.short),
  datasets:[{label:'日程分（勝ち星換算）', data:bySched.map(r=>r.sched_wins),
    backgroundColor: bySched.map(r=>r.sched_wins>=0?'#D55E00':'#0072B2')}]
  }, options:{...barOpts('← 日程がきつかった　0　日程に恵まれた →'),
    plugins:{legend:{display:false},
      title:{display:true,text:'日程分だけを取り出したもの（大きい順）'}}}});

new Chart(document.getElementById('decomp'), {type:'bar', data:{
  labels: byWin.map(r=>`${r.short} ${r.wins}勝`),
  datasets:[
    {label:'地力分', data:byWin.map(r=>r.base_wins), backgroundColor:'#8296A8'},
    {label:'日程分', data:byWin.map(r=>r.sched_wins), backgroundColor:'#D55E00'},
    {label:'運分', data:byWin.map(r=>r.luck_wins), backgroundColor:'#8A5A9E'},
  ]}, options:{indexAxis:'y', responsive:true, maintainAspectRatio:false,
  interaction:{mode:'index',axis:'y',intersect:false},
  plugins:{title:{display:true,text:'勝ち星の分解（勝率順）'}},
  scales:{x:{stacked:true,title:{display:true,text:'勝ち星'},grid:zeroGrid},
          y:{stacked:true,ticks:{autoSkip:false}}}}});

const byBeta = [...T].sort((a,b)=>b.beta-a.beta);
new Chart(document.getElementById('beta'), {type:'bar', data:{
  labels: byBeta.map(r=>r.short),
  datasets:[
    {label:'勝敗から見た地力（β）', data:byBeta.map(r=>r.beta), backgroundColor:'#4e79a7'},
    {label:'点差から見た地力（mu÷10）', data:byBeta.map(r=>r.mu/10), backgroundColor:'#9db8d2'},
  ]}, options:barOpts('← 弱い　平均=0　強い →')});

const byRem = [...T].sort((a,b)=>b.rem_opp_beta_avg-a.rem_opp_beta_avg);
new Chart(document.getElementById('remain'), {type:'bar', data:{
  labels: byRem.map(r=>r.short),
  datasets:[
    {label:'残り相手の平均的な強さ（β）', data:byRem.map(r=>r.rem_opp_beta_avg),
     backgroundColor: byRem.map(r=>r.rem_opp_beta_avg<0?'#D55E00':'#0072B2')},
  ]}, options:{...barOpts('← 残りが楽　残り相手の平均的な強さ（β）　残りがきつい →'),
    plugins:{legend:{display:false}}}});

document.getElementById('dynnote').textContent =
 `設定の詳細: Dynamic win-lose score（Motegi & Masuda 2012）は、強い相手への勝利ボーナスの重み α=${M.dwl_alpha}、` +
 `古い試合を忘れる速さは半減期約${M.dwl_half_life_days.toFixed(0)}日。` +
 `Eloは1試合で最大${M.elo_k}点動き、ホーム補正は${M.elo_home_adv.toFixed(0)}点です。` +
 `グラフは最終スコア上位8チームの推移（試合日ごとのスナップショット）。` +
 `結論に出てくる4チームを色付きの太線、他を灰色の細線で描いています。`;

const TEAM_COLOR = {'仙台':'#0072B2','東京SR':'#D55E00','名古屋D':'#009E73','広島':'#CC79A7'};
function lineChart(id, series, rankKey, label){
  const top = [...T].sort((a,b)=>a[rankKey]-b[rankKey]).slice(0,8);
  new Chart(document.getElementById(id), {type:'line', data:{
    labels: series.dates,
    datasets: top.map(r=>{
      const c = TEAM_COLOR[r.short];
      return {label:r.short, data:series.scores[r.short],
        borderColor:c||(dark?'#5a6b7a':'#B8C0C8'), backgroundColor:c||(dark?'#5a6b7a':'#B8C0C8'),
        borderWidth:c?3:1.5, pointRadius:0, tension:0.2};
    })
  }, options:{responsive:true, maintainAspectRatio:false,
    interaction:{mode:'index',intersect:false},
    scales:{x:{ticks:{maxTicksLimit:12}}, y:{title:{display:true,text:label}}}}});
}
lineChart('dwl', D.dwl_series, 'dwl_rank', 'Dynamic win-lose score');
lineChart('elo', D.elo_series, 'elo_rank', 'Eloレーティング');

/* ===== バックテストのグラフ ===== */
(function(){
  const order = ['margin','bt','elo','winpct','dwl','home','coin'];
  const labels = order.map(k=>BT.rolling[k].label);
  new Chart(document.getElementById('bt-chart'), {type:'bar', data:{
    labels,
    datasets:[
      {label:'逐次評価 正解率（%）', data:order.map(k=>BT.rolling[k].accuracy*100),
       backgroundColor:'#4e79a7', yAxisID:'y'},
      {label:'ホールドアウト 正解率（%）', data:order.map(k=>BT.holdout[k].accuracy*100),
       backgroundColor:'#9db8d2', yAxisID:'y'},
      {type:'line', label:'逐次評価 log loss（小さいほど良い）',
       data:order.map(k=>BT.rolling[k].log_loss),
       borderColor:'#D55E00', backgroundColor:'#D55E00', yAxisID:'y1', tension:0.2},
    ]}, options:{responsive:true, maintainAspectRatio:false,
    plugins:{title:{display:true,text:'手法別の勝敗予想の成績'}},
    scales:{y:{min:40,max:85,title:{display:true,text:'正解率（%）'}},
            y1:{position:'right',min:0.4,max:0.8,grid:{drawOnChartArea:false},
                title:{display:true,text:'log loss'}}}}});
})();

/* ===== 今後の予想 ===== */
const F = __FORECAST__;
const METHOD_COLOR = {bt:'#4e79a7', margin:'#59a14f', elo:'#f28e2b', dwl:'#D55E00', winpct:'#9c9c9c'};
const fcTeams = F.teams;
let fcChart = null;
function drawForecast(key){
  const label = F.methods.find(m=>m.key===key).label;
  const sorted = [...fcTeams].sort((a,b)=>b.by_method[key].exp_final-a.by_method[key].exp_final);
  if (fcChart) fcChart.destroy();
  fcChart = new Chart(document.getElementById('fc-wins'), {type:'bar', data:{
    labels: sorted.map(r=>`${r.short}（${r.conf}・現在${r.wins_now}勝）`),
    datasets:[
      {label:'最終勝ち星の90%区間', data:sorted.map(r=>[r.by_method[key].p05, r.by_method[key].p95]),
       backgroundColor:METHOD_COLOR[key]+'55', borderColor:METHOD_COLOR[key], borderWidth:1,
       borderSkipped:false},
      {type:'scatter', label:'平均（期待値）',
       data:sorted.map((r,i)=>({x:r.by_method[key].exp_final, y:i})),
       backgroundColor:METHOD_COLOR[key], pointRadius:4},
    ]}, options:{indexAxis:'y', responsive:true, maintainAspectRatio:false,
    plugins:{title:{display:true,text:`最終勝ち星の見込み：${label}（残り${F.meta.remaining}試合を${F.meta.n_sim.toLocaleString()}回シミュレーション）`},
      tooltip:{callbacks:{label:c=>{
        const r = sorted[c.dataIndex], v = r.by_method[key];
        return ` 平均${v.exp_final.toFixed(1)}勝 [${v.p05.toFixed(0)}–${v.p95.toFixed(0)}] 地区優勝${(v.champ_prob*100).toFixed(1)}% PO進出${(v.playoff_prob*100).toFixed(1)}%`;
      }}}},
    scales:{x:{title:{display:true,text:'最終勝ち星'},grid:zeroGrid},
            y:{ticks:{autoSkip:false}}}}});
  const top = sorted.slice(0,3).map(r=>`${r.short} ${r.by_method[key].exp_final.toFixed(1)}勝`).join('、');
  const champ = [...fcTeams].sort((a,b)=>b.by_method[key].champ_prob-a.by_method[key].champ_prob)
    .slice(0,4).map(r=>`${r.short}（${r.conf}）${(r.by_method[key].champ_prob*100).toFixed(1)}%`).join('、');
  document.getElementById('fc-note').textContent =
    `${label}での最終勝ち星トップ3は ${top}。地区優勝確率の上位は ${champ} です。`;
}
const sw = document.getElementById('fc-switch');
F.methods.forEach((m,i)=>{
  const b = document.createElement('button');
  b.textContent = m.label;
  b.dataset.key = m.key;
  if (i===0) b.classList.add('active');
  b.addEventListener('click', ()=>{
    sw.querySelectorAll('button').forEach(x=>x.classList.toggle('active', x===b));
    drawForecast(m.key);
  });
  sw.appendChild(b);
});
drawForecast(F.methods[0].key);

/* プレーオフ進出確率: いずれかの手法で5%以上のチーム */
const poTeams = fcTeams.filter(r=>F.methods.some(m=>r.by_method[m.key].playoff_prob>=0.05))
  .sort((a,b)=>Math.max(...F.methods.map(m=>b.by_method[m.key].playoff_prob))
               -Math.max(...F.methods.map(m=>a.by_method[m.key].playoff_prob)));
new Chart(document.getElementById('fc-po'), {type:'bar', data:{
  labels: poTeams.map(r=>`${r.short}（${r.conf}）`),
  datasets: F.methods.map(m=>({label:m.label,
    data:poTeams.map(r=>r.by_method[m.key].playoff_prob*100),
    backgroundColor:METHOD_COLOR[m.key]}))
  }, options:{indexAxis:'y', responsive:true, maintainAspectRatio:false,
  plugins:{title:{display:true,text:'プレーオフ進出確率（%）'}},
  scales:{x:{min:0,max:100,title:{display:true,text:'進出確率（%）'}},
          y:{ticks:{autoSkip:false}}}}});

/* 全チーム×全手法の表 */
let fcTbl = `<caption>最終勝ち星の期待値と地区優勝／プレーオフ進出確率（手法別）</caption>
<thead><tr><th scope="col">チーム</th><th scope="col">地区</th><th scope="col">現在</th>` +
  F.methods.map(m=>`<th scope="col">${m.label}<br>期待勝ち星</th><th scope="col">地区優勝%</th><th scope="col">PO進出%</th>`).join('') +
  `</tr></thead><tbody>`;
for (const r of [...fcTeams].sort((a,b)=>b.by_method.bt.exp_final-a.by_method.bt.exp_final)){
  fcTbl += `<tr><td class="team">${r.short}</td><td>${r.conf}</td><td>${r.wins_now}勝</td>` +
    F.methods.map(m=>{const v=r.by_method[m.key];
      return `<td>${v.exp_final.toFixed(1)}</td><td>${(v.champ_prob*100).toFixed(1)}</td><td>${(v.playoff_prob*100).toFixed(1)}</td>`;}).join('') +
    `</tr>`;
}
document.getElementById('fc-tbl').innerHTML = fcTbl + '</tbody>';
}
</script></body></html>
"""

def cs_frame(teams):
    """現在の勝率によるCS圏内: 東上位3・西上位3・ワイルドカード2。"""
    frame = {}
    for conf, kind in (("東", "east"), ("西", "west")):
        ranked = sorted((t for t in teams if t["conf"] == conf),
                        key=lambda t: -t["winpct"])
        for t in ranked[:3]:
            frame[t["short"]] = (kind, f"{conf}3位以内")
    rest = sorted((t for t in teams if t["short"] not in frame),
                  key=lambda t: -t["winpct"])
    for t in rest[:2]:
        frame[t["short"]] = ("wild", "ワイルドカード")
    return frame


def adj_table():
    teams = data["teams"]
    frame = cs_frame(teams)
    rows = ['<caption>現在の順位（勝率）と推定順位（得失点差モデルによる地力）の比較。推定順位順</caption>'
            '<thead><tr><th scope="col">チーム</th><th scope="col">地区</th>'
            '<th scope="col">現在の順位</th><th scope="col">勝敗</th>'
            '<th scope="col">推定順位</th><th scope="col">順位差</th>'
            '<th scope="col">日程分（勝）</th></tr></thead><tbody>']
    for t in sorted(teams, key=lambda x: x["mu_rank"]):
        diff = t["winpct_rank"] - t["mu_rank"]
        if diff > 0:
            d = f'<td class="rankdiff up">▲{diff}</td>'
        elif diff < 0:
            d = f'<td class="rankdiff down">▼{-diff}</td>'
        else:
            d = '<td class="rankdiff">±0</td>'
        badge = ""
        cls = ""
        if t["short"] in frame:
            kind, label = frame[t["short"]]
            badge = f'<span class="cs-badge {kind}">{label}</span>'
            cls = ' class="cs-now"'
        rows.append(
            f'<tr{cls}><td class="team">{team_link(t["short"])}{badge}</td><td>{t["conf"]}</td>'
            f'<td>{t["winpct_rank"]}位</td><td>{t["wins"]}勝{t["losses"]}敗</td>'
            f'<td><strong>{t["mu_rank"]}位</strong></td>{d}'
            f'<td>{t["sched_wins"]:+.2f}</td></tr>')
    rows.append('</tbody>')
    return "".join(rows)


def cs_table():
    teams = data["teams"]
    frame = cs_frame(teams)
    fc = {t["short"]: t["by_method"]["margin"] for t in forecast["teams"]}
    ranked = sorted(teams, key=lambda t: -fc[t["short"]]["playoff_prob"])
    rows = ['<caption>CS進出確率ランキング（得失点差モデル、10,000回シミュレーション）。'
            '緑の行は現在の順位でのCS圏内、太線の上が確率上位8チーム</caption>'
            '<thead><tr><th scope="col">チーム</th><th scope="col">地区</th>'
            '<th scope="col">現在の順位</th><th scope="col">推定順位</th>'
            '<th scope="col">CS進出確率</th><th scope="col">地区優勝確率</th>'
            '<th scope="col">最終勝ち星（期待値）</th></tr></thead><tbody>']
    for i, t in enumerate(ranked):
        v = fc[t["short"]]
        badge = ""
        classes = []
        if t["short"] in frame:
            kind, label = frame[t["short"]]
            badge = f'<span class="cs-badge {kind}">{label}</span>'
            classes.append("cs-now")
        if i == 7:
            classes.append("cs-line")
        cls = f' class="{" ".join(classes)}"' if classes else ""
        pct = v["playoff_prob"] * 100
        rows.append(
            f'<tr{cls}><td class="team">{team_link(t["short"])}{badge}</td><td>{t["conf"]}</td>'
            f'<td>{t["winpct_rank"]}位</td><td>{t["mu_rank"]}位</td>'
            f'<td><span class="prob-bar"><i style="width:{pct:.1f}%"></i></span>{pct:.1f}%</td>'
            f'<td>{v["champ_prob"]*100:.1f}%</td><td>{v["exp_final"]:.1f}勝</td></tr>')
    rows.append('</tbody>')
    return "".join(rows)


def past_tables():
    out = []
    for season in past["seasons"]:
        teams = season["full"]["teams"]
        rows = [f'<h3 style="margin:24px 0 8px">{season["label"]}シーズン'
                f'（{season["note"]}、{season["games"]}試合）</h3>'
                '<div class="table-wrap"><table class="data">'
                f'<caption>{season["label"]} 最終順位（勝率）と推定順位（得失点差モデル）の比較。推定順位順</caption>'
                '<thead><tr><th scope="col">チーム</th>'
                '<th scope="col">最終順位</th><th scope="col">勝敗</th>'
                '<th scope="col">推定順位</th><th scope="col">順位差</th>'
                '<th scope="col">日程分（勝）</th><th scope="col">運分（勝）</th>'
                '</tr></thead><tbody>']
        for t in sorted(teams, key=lambda x: x["mu_rank"]):
            diff = t["winpct_rank"] - t["mu_rank"]
            if diff > 0:
                d = f'<td class="rankdiff up">▲{diff}</td>'
            elif diff < 0:
                d = f'<td class="rankdiff down">▼{-diff}</td>'
            else:
                d = '<td class="rankdiff">±0</td>'
            rows.append(
                f'<tr><td class="team">{t["short"]}</td>'
                f'<td>{t["winpct_rank"]}位</td><td>{t["wins"]}勝{t["losses"]}敗</td>'
                f'<td><strong>{t["mu_rank"]}位</strong></td>{d}'
                f'<td>{t["sched_wins"]:+.2f}</td><td>{t["luck_wins"]:+.2f}</td></tr>')
        rows.append('</tbody></table></div>')
        out.append("".join(rows))
    return "".join(out)


html = html.replace("__ASOF_SHORT__", ASOF_SHORT)
html = html.replace("__ASOF_FULL__", ASOF_FULL)
html = html.replace("__PLAYED__", str(PLAYED))
html = html.replace("__REMAINING__", str(REMAINING))
html = html.replace("__TOTAL_GAMES__", str(TOTAL_GAMES))
html = html.replace("__PAST_TABLES__", past_tables())
html = html.replace("__ADJ_TABLE__", adj_table())
html = html.replace("__CS_TABLE__", cs_table())
html = html.replace("__NETWORK_SVG__", network_svg(network))
html = html.replace("__DATA__", json.dumps(data, ensure_ascii=False))
html = html.replace("__FORECAST__", json.dumps(forecast, ensure_ascii=False))
html = html.replace("__BACKTEST__", json.dumps(backtest, ensure_ascii=False))
html = html.replace("__NETWORK__", json.dumps(network, ensure_ascii=False))
open(os.path.join(HERE, "index.html"), "w", encoding="utf-8").write(html)
print("index.html written", len(html))
