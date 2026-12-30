#!/usr/bin/env python3
"""results.json から可視化HTML (index.html) を生成する。"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))

html = """<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bリーグの順位表は本当に「強い順」なのか？ 日程の恵まれ度分析 2026-27</title>
<meta name="description" content="B.LEAGUE PREMIER 2026-27、2026年12月27日時点344試合。順位が日程の楽さで嵩上げされていないかを、Bradley-Terry・得失点差・分解・Dynamic win-lose score・Eloの7手法で確かめる。">
<meta property="og:title" content="Bリーグの順位表は本当に「強い順」なのか？">
<meta property="og:description" content="日程の楽さで順位が嵩上げされていないかを7つの方法で確かめる。2026年12月27日時点、344試合。">
<meta property="og:type" content="article">
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
body{font-family:system-ui,-apple-system,"Hiragino Sans","Noto Sans JP","Yu Gothic UI",Meiryo,sans-serif;
  font-size:16px;line-height:1.8;color:#222;max-width:960px;margin:0 auto;padding:32px 20px 80px}
h1{font-size:clamp(24px,5vw,34px);line-height:1.35;margin-bottom:4px}
.subtitle{font-size:16px;color:#555;margin-top:0}
.dateline{font-size:13px;color:#555;font-weight:bold}
h2{font-size:clamp(20px,3.5vw,24px);line-height:1.45;margin:64px 0 12px}
h2 .method{font-size:13px;color:#666;font-weight:normal;display:block}
.lead{font-size:17px}
.lead,.guide,.note,.summary,.toc{max-width:720px;box-sizing:border-box}
.summary{background:#f4f7fa;border:1px solid #d5e0ea;border-radius:8px;padding:12px 20px}
.summary h2{margin-top:8px}
.summary li{margin-bottom:10px}
.tag{display:inline-block;font-size:12px;font-weight:bold;border-radius:4px;padding:0 8px;margin-left:6px;vertical-align:2px}
.tag.real{background:#dcefe0;color:#1e5c2e}.tag.up{background:#fde8d7;color:#8a4b00}
.tag.tough{background:#dbe9f6;color:#0b4f7c}.tag.luck{background:#efe3f4;color:#5e3570}
.toc{background:#fafafa;border:1px solid #e3e7eb;border-radius:8px;padding:10px 20px}
.toc ol{margin:6px 0;padding-left:22px}
.guide{font-size:15px;color:#333;background:#fafafa;border-left:3px solid #8296A8;padding:8px 14px}
.note{font-size:13px;color:#555;line-height:1.7}
.table-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch}
table{border-collapse:separate;border-spacing:0;font-size:14px;font-variant-numeric:tabular-nums}
caption{text-align:left;font-size:13px;color:#555;padding:4px 0}
th,td{border:0;border-bottom:1px solid #e3e7eb;padding:8px 10px;text-align:right;white-space:nowrap}
th{background:#f0f0f0}
th:first-child,td.team{position:sticky;left:0;background:#fff;z-index:1;text-align:left;font-weight:bold}
th:first-child{background:#f0f0f0;z-index:2}
td.up{background:#dbe9f6}td.down{background:#fde8d7}
details{margin:16px 0}
summary{cursor:pointer;font-weight:bold;color:#0b4f7c}
.chart{position:relative;width:100%}
.chart.bar{height:680px}.chart.bar2{height:820px}.chart.line{height:420px}
</style></head><body>
<h1>Bリーグの順位表は、本当に「強い順」なのか？</h1>
<p class="subtitle">日程の楽さで嵩上げされていないかを、7つの方法で確かめる（B.LEAGUE PREMIER 2026-27）</p>
<p class="dateline">2026年12月27日時点｜344／780試合</p>

<p class="lead">シーズンの途中では、各チームの対戦相手がそろっていません。強い相手ばかりと当たってきたチームは実力より順位が低く見え、弱い相手ばかりと当たってきたチームは高く見えます。ホーム試合の多さや消化試合数の違いも効きます。このレポートでは、2026年12月27日時点の344試合を使って、「日程の影響を差し引いた地力の順位」「勝ち星のうち何勝分が日程のおかげか」「残り日程は誰に楽か」「いま勢いがあるのは誰か」を、統計の手法を変えながら確かめます。</p>

<div class="summary">
<h2>結論を先に</h2>
<ul>
<li><strong>名古屋D（21勝3敗）</strong><span class="tag real">本物</span><br>
勝率1位 → 地力1位／日程分 −0.29勝。相手の強さや会場の偏りを差し引いても地力1位で、日程の助けはほぼありません。<a href="#sec1">根拠を見る</a></li>
<li><strong>京都（16勝10敗）</strong><span class="tag up">嵩上げあり</span><br>
勝率7位 → 地力13位／日程分 +2.01勝。楽な対戦相手で約2勝分得をしています。残り日程は逆にきついので、後半に順位が下がる可能性があります。<a href="#sec2">根拠を見る</a></li>
<li><strong>仙台（21勝5敗）と東京SR（20勝7敗）</strong><span class="tag tough">逆風の中で強い</span><br>
地力では仙台2位、東京SR3位。日程の逆風はそれぞれ約−1.3勝、−1.6勝です。特に東京SRは12月の勢いも含めると「いま最も強い」候補です。<a href="#sec5">根拠を見る</a></li>
<li><strong>富山（15勝12敗）</strong><span class="tag luck">接戦を拾っている</span><br>
得失点差−72なのに勝ち越していて、「運分」が+3.49勝と突出。ただし日程も楽だった（+2.26勝）ため、後半は苦しくなる見込みです。<a href="#sec2">根拠を見る</a></li>
<li><strong>広島（22勝5敗）</strong><span class="tag up">少し割り引きを</span><br>
勝率2位 → 地力6位。日程と運で約+2.1勝分押し上げられています。<a href="#sec1">根拠を見る</a></li>
</ul>
</div>

<nav class="toc"><strong>このレポートの流れ</strong>
<ol>
<li><a href="#sec1">順位表と地力はどれだけ違う？</a>（方法1・2：素の勝率／Bradley-Terry）</li>
<li><a href="#sec2">日程のおかげは何勝分？</a>（方法4：地力・日程・運の分解）</li>
<li><a href="#sec3">本当に強いのはどこ？</a>（方法2・3：勝敗と点差、2つの地力）</li>
<li><a href="#sec4">残り日程が楽なのは？</a>（方法5：残り日程の難易度）</li>
<li><a href="#sec5">いま勢いがあるのは？</a>（方法6・7：Dynamic win-lose score／Elo）</li>
</ol></nav>

<p class="note" id="meta"></p>
<p class="note" id="chartwarn" style="display:none;color:#8a4b00;font-weight:bold">グラフを読み込めませんでした。通信環境を確認するか、下の表をご覧ください。</p>

<h2 id="sec1">1. 順位表と地力はどれだけ違う？
<span class="method">方法1 素の勝率 ／ 方法2 Bradley-Terry（強い相手に勝つほど価値が高い、として地力を推定）</span></h2>
<p class="guide"><strong>読み方：</strong>「勝率順位」が公式の順位、「地力順位」が対戦相手の強さとホーム／アウェーの偏りを差し引いた順位です。順位差が▲（青）なら「きつい日程なのに勝っている」、▼（橙）なら「楽な日程で順位が嵩上げされている可能性」です。</p>
<div class="table-wrap"><table id="tbl"></table></div>
<details><summary>全指標の表を見る（点差モデル・勢い・残り日程まで含む19列）</summary>
<p class="note">mu順位は点差まで使った地力、DWL順位・Elo順位は直近の勢いを重視する順位（第5節）です。</p>
<div class="table-wrap"><table id="tblfull"></table></div>
</details>

<h2 id="sec2">2. 日程のおかげは何勝分？
<span class="method">方法4 勝ち星の分解（地力分＋日程分＋運分 ＝ 実際の勝ち星）</span></h2>
<p class="guide"><strong>読み方：</strong>まず上のグラフで「日程分」だけを見てください。右に伸びるほど日程に恵まれ（橙）、左に伸びるほど日程がきつかった（青）チームです。下の分解グラフでは、灰青の「地力分」は平均的な相手・ホーム半々で戦ったら何勝していたか、「運分」（紫）は接戦を拾えた／落とした分です。0より左の棒は勝ち星を減らした分で、右側の合計から左側を引くと実際の勝ち星（チーム名の横の数字）になります。なお「運分」には接戦の勝負強さのような実力も混ざります。</p>
<div class="chart bar"><canvas id="sched" role="img" aria-label="チームごとの日程分（勝ち星換算）の棒グラフ"></canvas></div>
<div class="chart bar"><canvas id="decomp" role="img" aria-label="勝ち星を地力分・日程分・運分に分解した積み上げ棒グラフ"></canvas></div>
<p class="note">期待勝ち星は点差モデル（方法3）から変換した勝率で計算。分解グラフは勝率順に並べた。</p>

<h2 id="sec3">3. 本当に強いのはどこ？
<span class="method">方法2 Bradley-Terry ／ 方法3 得失点差モデル（点差まで使う地力）</span></h2>
<p class="guide"><strong>読み方：</strong>2つの方法で推定した「地力」のランキングです。棒が右に長いほど強く、0が平均です。2つの棒の長さが大きく違うチームは「勝ち星の割に点差が伴っていない（またはその逆）」ことを示します。たとえば富山は勝率の割に点差ベースの地力が低く、接戦を拾って勝ってきたことが分かります。</p>
<div class="chart bar2"><canvas id="beta" role="img" aria-label="勝敗ベースと点差ベースの地力ランキング棒グラフ"></canvas></div>

<h2 id="sec4">4. 残り日程が楽なのは？
<span class="method">方法5 残り日程の難易度と最終勝ち星の目安</span></h2>
<p class="guide"><strong>読み方：</strong>残りの対戦相手が平均してどれくらい強いかを示します。左（橙）に伸びるほど残り日程が楽で、右（青）に伸びるほどきつい日程です。序盤に楽な日程だったチーム（富山・京都・川崎・横浜BC）は後半にきつい日程が待っていて、日程の偏りはシーズンを通せば均されていきます。最終勝ち星の目安は第1節の表の「最終予測」列にあります（いまの地力が続いた場合の計算で、怪我や移籍は含みません）。</p>
<div class="chart bar"><canvas id="remain" role="img" aria-label="残り日程の難易度の棒グラフ"></canvas></div>

<h2 id="sec5">5. いま勢いがあるのは？
<span class="method">方法6 Dynamic win-lose score ／ 方法7 Elo（直近の勢いを追う動的スコア）</span></h2>
<p class="guide"><strong>読み方：</strong>ここまでは「シーズンを通した平均の強さ」でしたが、この節は「いまの勢い」を見ます。Dynamic win-lose scoreは「よく勝っている相手を倒すとボーナスが大きく、古い勝利は少しずつ忘れられる」スコア、Eloは「格上を倒すと大きく上がり、格下に負けると大きく下がる」レーティングです。同じチームは2つのグラフで同じ色にしてあります。右端で上にいるチームが直近で勢いのあるチームです。東京SRがDynamic win-lose scoreで1位なのは、12月に上位・中位を倒し続けたためです。</p>
<p class="note" id="dynnote"></p>
<div class="chart line"><canvas id="dwl" role="img" aria-label="Dynamic win-lose scoreの推移グラフ"></canvas></div>
<div class="chart line"><canvas id="elo" role="img" aria-label="Eloレーティングの推移グラフ"></canvas></div>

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

if (!window.Chart){
  document.getElementById('chartwarn').style.display = 'block';
} else {
const zeroGrid = {color:c=>c.tick.value===0?'#555':'#e8ebee'};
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
        borderColor:c||'#B8C0C8', backgroundColor:c||'#B8C0C8',
        borderWidth:c?3:1.5, pointRadius:0, tension:0.2};
    })
  }, options:{responsive:true, maintainAspectRatio:false,
    interaction:{mode:'index',intersect:false},
    scales:{x:{ticks:{maxTicksLimit:12}}, y:{title:{display:true,text:label}}}}});
}
lineChart('dwl', D.dwl_series, 'dwl_rank', 'Dynamic win-lose score');
lineChart('elo', D.elo_series, 'elo_rank', 'Eloレーティング');
}
</script></body></html>
"""
html = html.replace("__DATA__", json.dumps(data, ensure_ascii=False))
open(os.path.join(HERE, "index.html"), "w", encoding="utf-8").write(html)
print("index.html written", len(html))
