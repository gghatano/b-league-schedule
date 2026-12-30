#!/usr/bin/env python3
"""results.json から可視化HTML (index.html) を生成する。"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))

html = """<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<title>B.LEAGUE PREMIER 2026-27 順位は日程に恵まれているか</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
body{font-family:sans-serif;margin:24px;color:#222;max-width:1100px}
h1{font-size:20px} h2{font-size:16px;margin-top:32px}
table{border-collapse:collapse;font-size:13px}
th,td{border:1px solid #ccc;padding:3px 7px;text-align:right}
th{background:#f0f0f0} td.team{text-align:left;font-weight:bold}
.up{background:#dcefe0}.down{background:#f6dddd}
.note{font-size:12px;color:#555;line-height:1.6}
canvas{max-height:560px}
</style></head><body>
<h1>B.LEAGUE PREMIER 2026-27 — 順位は日程に恵まれているか</h1>
<p class="note" id="meta"></p>

<h2>1. 手法ごとの順位比較（全体26チーム）</h2>
<p class="note">勝率順位に対してBT順位が高い（緑）＝日程がきつかったのに勝っている。
BT順位が低い（赤）＝日程に恵まれて順位が嵩上げされている可能性。</p>
<table id="tbl"></table>

<h2>2. 勝ち星の分解：地力分＋日程分＋運分 ＝ 実際の勝ち星</h2>
<p class="note">地力分＝平均的な相手・ホーム比率0.5で同じ試合数を戦った場合の期待勝ち星。
日程分＝実際の対戦カードでの期待勝ち星−地力分。運分＝実際の勝ち星−期待勝ち星。
期待勝ち星は点差モデル（mu）から変換した勝率で計算。勝率順に並べた。</p>
<canvas id="decomp"></canvas>

<h2>3. 地力の推定：BTのβ（勝敗のみ）と点差モデルのmu</h2>
<canvas id="beta"></canvas>

<h2>4. 残り日程の難易度と最終勝ち星の期待値</h2>
<p class="note">残り相手β平均が低いほど残り日程は楽。最終予測＝現在の勝ち星＋残り期待勝ち星（点差モデル）。</p>
<canvas id="remain"></canvas>

<h2>5. 動的スコアリング：Dynamic win-lose score と Elo の推移</h2>
<p class="note" id="dynnote"></p>
<canvas id="dwl"></canvas>
<canvas id="elo"></canvas>

<script>
const D = __DATA__;
const T = D.teams, M = D.meta;
document.getElementById('meta').textContent =
 `対象: 2026-09-22〜${M.cutoff} の ${M.played}試合（残り${M.remaining}試合は2026-12-30〜2027-05-02）。
  BTホーム補正 h=${M.home_logit.toFixed(3)}（同格対戦のホーム勝率 ${(M.home_winpct*100).toFixed(1)}%）、
  点差モデル: ホーム補正 ${M.home_pts.toFixed(2)}点、残差SD ${M.sigma_pts.toFixed(1)}点。`;

const byWin = [...T].sort((a,b)=>a.winpct_rank-b.winpct_rank);
let rows = `<tr><th>チーム</th><th>地区</th><th>勝-敗</th><th>勝率</th><th>勝率順位</th>
<th>β(BT)</th><th>BT順位</th><th>順位差</th><th>mu(点)</th><th>mu順位</th>
<th>DWL</th><th>DWL順位</th><th>Elo</th><th>Elo順位</th>
<th>日程分(勝)</th><th>運分(勝)</th><th>残り試合</th><th>残り相手β平均</th><th>最終予測(勝)</th></tr>`;
for (const r of byWin){
  const d = r.winpct_rank - r.beta_rank;
  const cls = d>0?'up':(d<0?'down':'');
  rows += `<tr><td class="team">${r.short}</td><td>${r.conf}</td><td>${r.wins}-${r.losses}</td>
  <td>${r.winpct.toFixed(3)}</td><td>${r.winpct_rank}</td><td>${r.beta.toFixed(2)}</td>
  <td>${r.beta_rank}</td><td class="${cls}">${d>0?'+':''}${d}</td><td>${r.mu.toFixed(1)}</td>
  <td>${r.mu_rank}</td><td>${r.dwl.toFixed(1)}</td><td>${r.dwl_rank}</td>
  <td>${r.elo.toFixed(0)}</td><td>${r.elo_rank}</td>
  <td>${r.sched_wins>=0?'+':''}${r.sched_wins.toFixed(2)}</td>
  <td>${r.luck_wins>=0?'+':''}${r.luck_wins.toFixed(2)}</td><td>${r.rem_games}</td>
  <td>${r.rem_opp_beta_avg.toFixed(2)}</td><td>${r.proj_final_wins.toFixed(1)}</td></tr>`;
}
document.getElementById('tbl').innerHTML = rows;

new Chart(document.getElementById('decomp'), {type:'bar', data:{
  labels: byWin.map(r=>r.short),
  datasets:[
    {label:'地力分', data:byWin.map(r=>r.base_wins), backgroundColor:'#7aa7c7'},
    {label:'日程分', data:byWin.map(r=>r.sched_wins), backgroundColor:'#f2b04e'},
    {label:'運分', data:byWin.map(r=>r.luck_wins), backgroundColor:'#c76b7a'},
  ]}, options:{indexAxis:'y', responsive:true,
  scales:{x:{stacked:true,title:{display:true,text:'勝ち星'}},y:{stacked:true}}}});

const byBeta = [...T].sort((a,b)=>b.beta-a.beta);
new Chart(document.getElementById('beta'), {type:'bar', data:{
  labels: byBeta.map(r=>r.short),
  datasets:[
    {label:'β (BT, logit)', data:byBeta.map(r=>r.beta), backgroundColor:'#4e79a7'},
    {label:'mu/10 (点差モデル, 10点=1)', data:byBeta.map(r=>r.mu/10), backgroundColor:'#a7c7e7'},
  ]}, options:{indexAxis:'y', responsive:true}});

const byRem = [...T].sort((a,b)=>a.rem_opp_beta_avg-b.rem_opp_beta_avg);
new Chart(document.getElementById('remain'), {type:'bar', data:{
  labels: byRem.map(r=>r.short),
  datasets:[
    {label:'残り相手β平均（低い=楽）', data:byRem.map(r=>r.rem_opp_beta_avg),
     backgroundColor: byRem.map(r=>r.rem_opp_beta_avg<0?'#7fb069':'#c76b7a')},
  ]}, options:{indexAxis:'y', responsive:true}});

document.getElementById('dynnote').textContent =
 `Dynamic win-lose score（Motegi & Masuda 2012）: α=${M.dwl_alpha}（間接勝利の重み）、` +
 `減衰 β=${M.dwl_beta_decay}/日（半減期約${M.dwl_half_life_days.toFixed(0)}日）。` +
 `Elo: K=${M.elo_k}、ホーム補正${M.elo_home_adv.toFixed(0)}点（BT推定hの換算）。` +
 `どちらも試合ごとにオンライン更新する動的手法で、直近の勢いを拾う。` +
 `グラフは最終スコア上位8チームの推移（試合日ごとのスナップショット）。`;

const COLORS = ['#4e79a7','#f28e2b','#e15759','#76b7b2','#59a14f','#edc948','#b07aa1','#ff9da7'];
function lineChart(id, series, rankKey, label){
  const top = [...T].sort((a,b)=>a[rankKey]-b[rankKey]).slice(0,8);
  new Chart(document.getElementById(id), {type:'line', data:{
    labels: series.dates,
    datasets: top.map((r,i)=>({label:r.short, data:series.scores[r.short],
      borderColor:COLORS[i], backgroundColor:COLORS[i], borderWidth:2,
      pointRadius:0, tension:0.2}))
  }, options:{responsive:true, interaction:{mode:'index',intersect:false},
    scales:{x:{ticks:{maxTicksLimit:12}}, y:{title:{display:true,text:label}}}}});
}
lineChart('dwl', D.dwl_series, 'dwl_rank', 'Dynamic win-lose score');
lineChart('elo', D.elo_series, 'elo_rank', 'Elo rating');
</script></body></html>
"""
html = html.replace("__DATA__", json.dumps(data, ensure_ascii=False))
open(os.path.join(HERE, "index.html"), "w", encoding="utf-8").write(html)
print("index.html written", len(html))
