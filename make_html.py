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
body{font-family:sans-serif;margin:24px;color:#222;max-width:1100px;line-height:1.7}
h1{font-size:22px;line-height:1.4} h2{font-size:16px;margin-top:36px}
table{border-collapse:collapse;font-size:13px}
th,td{border:1px solid #ccc;padding:3px 7px;text-align:right}
th{background:#f0f0f0} td.team{text-align:left;font-weight:bold}
.up{background:#dcefe0}.down{background:#f6dddd}
.note{font-size:12px;color:#555;line-height:1.6}
.lead{font-size:15px}
.summary{background:#f4f7fa;border:1px solid #d5e0ea;border-radius:8px;padding:12px 20px}
.summary h2{margin-top:8px}
.guide{font-size:13px;color:#333;background:#fafafa;border-left:3px solid #7aa7c7;padding:6px 12px}
canvas{max-height:560px}
</style></head><body>
<h1>Bリーグの順位表は、本当に「強い順」なのか？<br>
<small>― 日程の楽さで嵩上げされていないかを、7つの方法で確かめる（B.LEAGUE PREMIER 2026-27）</small></h1>

<p class="lead">シーズンの途中では、各チームの対戦相手がそろっていません。強い相手ばかりと当たってきたチームは実力より順位が低く見え、弱い相手ばかりと当たってきたチームは高く見えます。ホーム試合の多さや消化試合数の違いも効きます。このレポートでは、2026年12月27日時点の344試合を使って、「日程の影響を差し引いた地力の順位」「勝ち星のうち何勝分が日程のおかげか」「残り日程は誰に楽か」「いま勢いがあるのは誰か」を、統計の手法を変えながら確かめます。</p>

<div class="summary">
<h2>結論を先に</h2>
<ul>
<li><strong>首位・名古屋D（21勝3敗）は本物です。</strong>相手の強さや会場の偏りを差し引いても地力1位で、日程の助けはほぼありません（日程分 −0.29勝）。</li>
<li><strong>京都（16勝10敗、勝率7位）は順位が嵩上げされています。</strong>楽な対戦相手で約+2.0勝分得をしていて、地力では12〜13位相当。残り日程は逆にきついので、後半に順位が下がる可能性があります。</li>
<li><strong>仙台（21勝5敗）と東京SR（20勝7敗）は、きつい日程の中で勝っています。</strong>地力では仙台2位、東京SR3位。特に東京SRは12月の勢いも含めると「いま最も強い」候補です。</li>
<li><strong>富山（15勝12敗）は接戦の拾い方が突出しています。</strong>得失点差は−72なのに勝ち越していて、「運分」が+3.5勝。ただし日程も楽だったため、後半は苦しくなる見込みです。</li>
<li><strong>広島（22勝5敗、勝率2位）は少し割り引いて見た方がよさそうです。</strong>地力は6位相当で、日程と運で約+2.1勝分押し上げられています。</li>
</ul>
</div>

<p class="note" id="meta"></p>

<h2>1. 手法ごとの順位比較（全体26チーム）</h2>
<p class="guide"><strong>読み方：</strong>「勝率順位」が公式の順位、「BT順位」が対戦相手の強さとホーム／アウェーの偏りを差し引いた地力の順位です（Bradley-Terryという手法。「強い相手に勝つほど価値が高い」ように地力を推定します）。順位差が緑（プラス）なら「きつい日程なのに勝っている」、赤（マイナス）なら「楽な日程で順位が嵩上げされている可能性」です。mu順位は点差まで使った地力、DWL順位・Elo順位は直近の勢いを重視する順位（第5節）です。</p>
<table id="tbl"></table>

<h2>2. 勝ち星の分解：地力分＋日程分＋運分 ＝ 実際の勝ち星</h2>
<p class="guide"><strong>読み方：</strong>各チームの勝ち星を3つに分けました。青の「地力分」は平均的な相手・ホーム半々で戦ったら何勝していたか、橙の「日程分」は実際の対戦相手が楽／きつかったことで何勝増減したか、赤の「運分」は接戦を拾えた／落とした分です。橙が右に長いチームほど日程に恵まれ、左に伸びるチームほど日程がきつかったことになります。なお「運分」には接戦の勝負強さのような実力も混ざります。</p>
<p class="note">期待勝ち星は点差モデル（mu）から変換した勝率で計算。勝率順に並べた。</p>
<canvas id="decomp"></canvas>

<h2>3. 地力の推定：BTのβ（勝敗のみ）と点差モデルのmu</h2>
<p class="guide"><strong>読み方：</strong>2つの方法で推定した「地力」のランキングです。β（ベータ）は勝敗だけから、mu（ミュー）は点差から推定しました。棒が右に長いほど強く、2つの棒の長さが大きく違うチームは「勝ち星の割に点差が伴っていない（またはその逆）」ことを示します。たとえば富山は勝率の割にmuが低く、接戦を拾って勝ってきたことが分かります。</p>
<canvas id="beta"></canvas>

<h2>4. 残り日程の難易度と最終勝ち星の期待値</h2>
<p class="guide"><strong>読み方：</strong>残りの対戦相手が平均してどれくらい強いかを示します。緑で左に伸びるほど残り日程が楽、赤で右に伸びるほどきつい日程です。序盤に楽な日程だったチーム（富山・京都・川崎・横浜BC）は後半にきつい日程が待っていて、日程の偏りはシーズンを通せば均されていきます。最終勝ち星の目安は上の表の「最終予測」列にあります（いまの地力が続いた場合の計算で、怪我や移籍は含みません）。</p>
<p class="note">残り相手β平均が低いほど残り日程は楽。最終予測＝現在の勝ち星＋残り期待勝ち星（点差モデル）。</p>
<canvas id="remain"></canvas>

<h2>5. 動的スコアリング：Dynamic win-lose score と Elo の推移</h2>
<p class="guide"><strong>読み方：</strong>ここまでは「シーズンを通した平均の強さ」でしたが、この節は「いまの勢い」を見ます。Dynamic win-lose scoreは「よく勝っている相手を倒すとボーナスが大きく、古い勝利は少しずつ忘れられる」スコア、Eloは「格上を倒すと大きく上がり、格下に負けると大きく下がる」レーティングです。右端で上にいるチームが直近で勢いのあるチームです。東京SRがDynamic win-lose scoreで1位なのは、12月に上位・中位を倒し続けたためです。</p>
<p class="note" id="dynnote"></p>
<canvas id="dwl"></canvas>
<canvas id="elo"></canvas>

<h2>限界と注意</h2>
<ul class="note">
<li>まだシーズン中盤（消化率4割強）で、地力の推定には誤差があります。順位が数個入れ替わる程度の不確かさはあるので、数字は目安として読んでください。</li>
<li>チームの地力は怪我・移籍・戦術の浸透でシーズン中に変わります。第1〜4節は「平均の強さ」、第5節は「直近の勢い」を見ているので、両者の差はその変化の表れでもあります。</li>
<li>データのカットオフは2026年12月27日です（出典ページの表で12月30日の試合が未実施扱いだったため、その分は残り日程に入っています）。</li>
<li>手法の詳しい解説と数式は <a href="https://github.com/gghatano/b-league-schedule">リポジトリのREADME</a> にあります。</li>
</ul>

<script>
const D = __DATA__;
const T = D.teams, M = D.meta;
document.getElementById('meta').textContent =
 `対象は2026-09-22〜${M.cutoff} の ${M.played}試合（残り${M.remaining}試合は2026-12-30〜2027-05-02）。
  参考までに、同格同士の対戦ではホームチームの勝率が約${(M.home_winpct*100).toFixed(1)}%、
  点差換算で約+${M.home_pts.toFixed(1)}点の有利さでした。バスケットボールとしては控えめなホーム優位で、
  日程の偏りとしては「ホームの多さ」より「誰と当たったか」の方が効いています。`;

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
 `設定の詳細: Dynamic win-lose score（Motegi & Masuda 2012）は、強い相手への勝利ボーナスの重み α=${M.dwl_alpha}、` +
 `古い試合を忘れる速さは半減期約${M.dwl_half_life_days.toFixed(0)}日。` +
 `Eloは1試合で最大${M.elo_k}点動き、ホーム補正は${M.elo_home_adv.toFixed(0)}点です。` +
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
