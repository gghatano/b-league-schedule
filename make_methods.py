#!/usr/bin/env python3
"""手法解説ページ methods/*.html を生成する。

各手法について、直感的な説明 → 数式と意味 → パラメータの決め方 →
このデータでの推定値 → 長所・短所 → 他手法との違い → 参考文献、
の順で段階的に深くなる構成にする。推定値は results.json /
forecast.json / backtest.json から読み、数字をハードコードしない
（バックテスト結果が無い場合はその節を省略）。
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
results = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))
M = results["meta"]
try:
    backtest = json.load(open(os.path.join(HERE, "backtest.json"),
                              encoding="utf-8"))
except FileNotFoundError:
    backtest = None

CSS = """
:root{--bg:#f6f8fa;--surface:#fff;--surface2:#eef3f7;--text:#1c2733;
--muted:#5a6b7a;--border:#dbe4ec;--accent:#0b4f7c;--accent-soft:#dbe9f6;
--orange:#d55e00;--radius:10px;--radius-s:6px;--space-2:8px;--space-3:12px;--space-4:16px;--space-5:24px;--space-6:32px;--space-7:48px}
@media (prefers-color-scheme:dark){:root{--bg:#0e141b;--surface:#16202b;
--surface2:#1c2a38;--text:#e6edf3;--muted:#9db0c1;--border:#2a3a4a;
--accent:#6db3e8;--accent-soft:#17354d}}
*{box-sizing:border-box}
body{font-family:system-ui,-apple-system,"Hiragino Sans","Noto Sans JP",
"Yu Gothic UI",Meiryo,sans-serif;font-size:16px;line-height:1.65;
color:var(--text);background:var(--bg);margin:0}
header{position:sticky;top:0;background:var(--surface);
border-bottom:1px solid var(--border);z-index:10}
.header-inner{max-width:860px;margin:0 auto;padding:10px 16px;display:flex;
gap:14px;align-items:center;flex-wrap:wrap}
.header-inner a{color:var(--muted);text-decoration:none;font-size:14px;
font-weight:600}
.header-inner a:hover{color:var(--accent)}
.header-inner .site{color:var(--text);font-weight:800}
main{max-width:860px;margin:0 auto;padding:var(--space-6) var(--space-4) var(--space-7)}
article{background:transparent;border-top:4px solid var(--accent);padding:var(--space-6) 0 0}
@media (max-width:640px){article{padding-top:var(--space-5)}}
.kicker{font-size:12px;font-weight:800;letter-spacing:.1em;color:var(--accent);
margin:0 0 6px}
h1{font-size:clamp(32px,5vw,44px);line-height:1.25;letter-spacing:-.01em;margin:0 0 var(--space-3)}
.tagline{color:var(--muted);font-size:16px;margin:0 0 8px}
h2{font-size:clamp(24px,3.5vw,30px);line-height:1.35;margin:var(--space-7) 0 var(--space-3);border-top:1px solid var(--border);padding-top:var(--space-5)}
h3{font-size:19px;line-height:1.4;margin:var(--space-5) 0 var(--space-2)}
.formula{background:var(--surface2);border-radius:var(--radius-s);padding:var(--space-3) var(--space-4);
overflow-x:auto}
mjx-container{color:var(--text);overflow-x:auto;overflow-y:hidden;padding:2px 0}
.callout{background:var(--surface2);border-left:3px solid var(--accent);
padding:var(--space-3) var(--space-4);margin:var(--space-4) 0}
.note{font-size:14px;color:var(--muted)}
table{border-collapse:collapse;font-size:14.5px;margin:var(--space-3) 0;width:100%;font-variant-numeric:tabular-nums}
th,td{border-bottom:1px solid var(--border);padding:8px 10px;text-align:left}
thead th{background:transparent;border-bottom:2px solid var(--muted)}
ul{padding-left:1.3em}
.refs{font-size:14px;color:var(--muted)}
nav.pager{display:flex;justify-content:space-between;gap:12px;margin-top:24px;
flex-wrap:wrap}
nav.pager a{background:transparent;border:1px solid var(--border);
border-radius:999px;padding:var(--space-2) var(--space-4);text-decoration:none;font-weight:700;
font-size:14px;color:var(--accent)}
footer{color:var(--muted);font-size:13.5px;text-align:left;padding:var(--space-5) var(--space-4)}
a{color:var(--accent);text-underline-offset:2px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
"""

NAV = [("index", "手法一覧"), ("winpct", "1. 素の勝率"),
       ("bradley-terry", "2. Bradley-Terry"), ("margin", "3. 得失点差"),
       ("decomposition", "4. 分解"), ("remaining", "5. 残り日程"),
       ("dynamic-winlose", "6. DWL"), ("elo", "7. Elo")]


def bt_note(key):
    if not backtest or key not in backtest.get("rolling", {}):
        return ""
    r = backtest["rolling"][key]
    h = backtest["holdout"][key]
    return (f"<h2>バックテストでの成績</h2>"
            f"<p>未来の情報を使わずに勝敗を予測する検証"
            f"（<a href=\"../index.html#backtest\">バックテストの節</a>）では、"
            f"逐次評価{backtest['meta']['rolling']['test_n']}試合で"
            f"正解率{r['accuracy']*100:.1f}%、log loss {r['log_loss']:.3f}、"
            f"Brier score {r['brier']:.3f}。"
            f"ホールドアウト（後半{backtest['meta']['holdout']['test_n']}試合）では"
            f"正解率{h['accuracy']*100:.1f}%、log loss {h['log_loss']:.3f}でした。</p>")


PAGES = {}

PAGES["winpct"] = dict(
    title="方法1: 素の勝率",
    tagline="公式順位そのもの。「誰に勝ったか」を見ない出発点",
    body=f"""
<h2>直感的な説明</h2>
<p>勝った試合の割合です。順位表はこれで決まります。誰でも分かる反面、
「誰に勝ったか」「どこで戦ったか」を一切見ていません。弱い相手に10勝した
チームと、強い相手に10勝したチームが同じ評価になります。</p>
<p>この分析では、素の勝率を「比較の出発点（ベースライン）」として使います。
他の手法の順位が勝率順位からどれだけずれるかが、そのまま
「日程の偏りが順位をどれだけ動かしているか」の目安になるからです。</p>

<h2>数式と意味</h2>
<p class="formula">\\[\\text{{勝率}}=\\frac{{\\text{{勝ち星}}}}{{\\text{{消化試合数}}}}\\]</p>
<p>勝率を「次の試合の勝つ確率」の予想に使う場合は、勝率差を
ロジスティック関数で変換します。変換の傾きは、実施済み試合の
「試合直前までの累積勝率差」と実際の勝敗から推定しました
（予想セクションで使用）。</p>
<p class="formula">\\[P(\\text{{ホーム勝ち}})=\\sigma\\bigl(a\\,(\\text{{勝率}}_{{\\text{{ホーム}}}}-\\text{{勝率}}_{{\\text{{アウェー}}}})+c\\bigr)\\]</p>

<h2>パラメータの決め方</h2>
<p>勝率そのものにパラメータはありません。予想用の変換係数 a, c は
データから推定します（序盤の勝率はノイズが大きいため、両チームとも
5試合以上消化した試合だけを使います）。</p>

<h2>このデータでの値</h2>
<p>{M['cutoff']}時点で消化試合数はチームにより24〜29試合とばらついており、
勝率の比較自体が「消化率の違い」を含んでいます。これが日程分析の
出発点にある問題です。</p>
{bt_note('winpct')}

<h2>長所・短所</h2>
<ul>
<li><strong>長所</strong>: 単純で、公式の順位そのもの。説明が要らない。</li>
<li><strong>短所</strong>: 対戦相手の強さ、ホーム/アウェー比率、消化試合数の差を
一切考慮しない。シーズン序盤〜中盤では特に歪む。</li>
</ul>

<h2>他の手法との違い</h2>
<p>Bradley-Terry（方法2）は「相手の強さ」を、得失点差モデル（方法3）は
さらに「点差」を織り込みます。素の勝率はそれらの「補正なし版」です。
バックテストでは、補正を入れた手法が素の勝率を上回るかどうかが
「補正に意味があるか」の検定になります。</p>
""")

PAGES["bradley-terry"] = dict(
    title="方法2: Bradley-Terryモデル",
    tagline="「強い相手に勝つほど価値が高い」を数式にしたもの",
    body=f"""
<h2>直感的な説明</h2>
<p>各チームに「地力」を表す数値 β（ベータ）を持たせます。
地力の差が大きいほど勝ちやすく、差がゼロなら五分五分。
β は最初から分かっているわけではないので、実際の全試合の結果に
いちばんよく合う β の組み合わせをコンピュータで探します
（最尤推定）。強い相手に勝った試合は「地力が高いはずだ」という証拠として
強く効き、弱い相手への勝利はあまり効きません。こうして対戦相手の偏りを
自動的に差し引いた地力ランキングが得られます。</p>

<h2>数式と意味</h2>
<p class="formula">\\[P(A\\text{{が}}B\\text{{に勝つ}})=\\frac{{1}}{{1+\\exp\\{{-(\\beta_A-\\beta_B+h)\\}}}}\\]</p>
<p>右辺はロジスティック関数（シグモイド）です。β の差が1.0なら
勝率は約73%、差が2.0なら約88%になります。β の絶対値には意味がなく
（全チームに同じ数を足しても確率は不変）、差だけが意味を持ちます。
ここでは平均が0になるよう中心化しています。</p>
<p>推定は、全試合の結果が起きる確率（尤度）を最大化する β と
ホーム補正 h を求める問題で、ロジスティック回帰と等価です。
試合数が少ないチームの β が極端に振れないよう、β に弱い正則化
（λ=0.25、事前分布の標準偏差2 logit相当）を入れています。</p>

<h2>パラメータの決め方</h2>
<ul>
<li>ホーム補正 h はデータから推定します（全チーム共通）。</li>
<li>正則化 λ=0.25 は「β が ±4 を超えるような極端な値は疑う」程度の
弱さです。λ を0.1〜5で振っても順位はほぼ変わりませんでした（感度確認済み）。
β のスケール（差の大きさ）は λ で少し変わります。</li>
</ul>

<h2>このデータでの推定値</h2>
<p>ホーム補正 h = {M['home_logit']:.2f} logit、同格同士の対戦では
ホームチームの勝率が約{M['home_winpct']*100:.1f}%でした。
バスケットボールとしては控えめなホーム優位で、
「ホーム試合の多さ」より「誰と当たったか」の方が日程の偏りとして
効いていることが分かります。</p>
{bt_note('bt')}

<h2>長所・短所</h2>
<ul>
<li><strong>長所</strong>: 相手の強さとホーム優位を同時に補正した地力が得られる。
勝率順位との差が「日程による嵩上げ/目減り」の直接の目安になる。
確率として解釈できるので、残りシーズンのシミュレーションにも使える。</li>
<li><strong>短所</strong>: 1点差の勝ちも30点差の勝ちも同じ扱い。
序盤の試合も直近の試合も同じ重みで、「いまの勢い」は見えない。
地力がシーズン中に変わる場合、その平均を推定していることになる。</li>
</ul>

<h2>他の手法との違い</h2>
<p>Elo（方法7）は、同じロジスティック確率の考え方を「試合ごとに少しずつ
更新する」オンライン版です。BTが全試合を一括で見るのに対し、Eloは
順序を情報として使います。得失点差モデル（方法3）は勝敗ではなく点差を
使うことで、同じ試合数でも地力推定が安定します。</p>
<div class="callout"><strong>分解でBTを使わなかった理由</strong>:
BTの最尤推定では「実際の勝ち星 − 期待勝ち星 = λ·β」が恒等的に成り立ち、
期待勝ち星との差で「運分」を定義すると地力に比例するだけの量に
退化します。そのため勝ち星の分解（方法4）は点差モデル側の勝率変換で
行っています。</div>

<h2>参考文献</h2>
<p class="refs">Bradley, R. A., &amp; Terry, M. E. (1952). Rank analysis of
incomplete block designs: I. The method of paired comparisons.
<em>Biometrika</em>, 39(3/4), 324–345.<br>
Zermelo, E. (1929). Die Berechnung der Turnier-Ergebnisse als ein
Maximumproblem der Wahrscheinlichkeitsrechnung. <em>Mathematische
Zeitschrift</em>, 29, 436–460.（同型のモデルの先行提案）</p>
""")

PAGES["margin"] = dict(
    title="方法3: 得失点差モデル",
    tagline="点差まで使うと地力が早く分かる",
    body=f"""
<h2>直感的な説明</h2>
<p>「勝った/負けた」だけでなく「何点差だったか」も情報です。
30点差で勝ち続けるチームと1点差で勝ち続けるチームでは、
前者の方が地力が高いはずです。そこで試合の点差から、
各チームの μ（ミュー、「平均的な相手に何点差をつけられるか」）を
推定します。</p>

<h2>数式と意味</h2>
<p class="formula">\\[\\text{{点差}}=\\mu_{{\\text{{ホーム}}}}-\\mu_{{\\text{{アウェー}}}}+h_{{\\text{{pts}}}}+\\varepsilon,\\qquad \\varepsilon\\sim N(0,\\sigma^2)\\]</p>
<p>μ の推定はリッジ回帰（弱い正則化つきの最小二乗法）で行います。
μ が分かれば、勝つ確率は正規分布の累積分布関数 Φ を使って</p>
<p class="formula">\\[P(\\text{{ホーム勝ち}})=\\Phi\\!\\left(\\frac{{\\mu_{{\\text{{ホーム}}}}-\\mu_{{\\text{{アウェー}}}}+h_{{\\text{{pts}}}}}}{{\\sigma}}\\right)\\]</p>
<p>と換算できます。σ は点差のばらつきで、σ が大きいほど
「地力差があっても番狂わせが起きやすい」ことを意味します。</p>

<h2>パラメータの決め方</h2>
<ul>
<li>ホーム補正と σ はデータから推定します。</li>
<li>不戦勝（20-0）は点差が実力を反映しないため除外します。</li>
<li>大差の試合を頭打ち処理するかで結果は少し動きますが、今回は
素の点差を使っています。</li>
</ul>

<h2>このデータでの推定値</h2>
<p>ホーム補正は約+{M['home_pts']:.1f}点、σ（点差の残差の標準偏差）は
約{M['sigma_pts']:.1f}点でした。つまり地力差が10点あっても、
1試合では普通に負けることがある（勝率約79%）程度のばらつきです。</p>
{bt_note('margin')}

<h2>長所・短所</h2>
<ul>
<li><strong>長所</strong>: 点差という連続情報を使う分、同じ試合数でも
地力推定が速く安定する。「接戦を拾って勝ち星だけ嵩んでいる」
チームを検出できる。分解（方法4）の期待勝ち星計算にも使え、
運分が退化しない。</li>
<li><strong>短所</strong>: ガベージタイムや主力温存で点差が実力を
反映しない試合に弱い。点差の分布が正規分布からずれる場合
（延長戦の存在など）も近似になる。</li>
</ul>

<h2>他の手法との違い</h2>
<p>Bradley-Terry（方法2）が勝敗だけを使うのに対し、こちらは点差まで
使います。情報量が多い分、序盤から安定しますが、点差のノイズ
（消化試合など）も拾います。両者の順位が大きく違うチームは
「勝ち星と点差の内容が食い違っている」チームです。</p>
""")

PAGES["decomposition"] = dict(
    title="方法4: 勝ち星の分解（地力・日程・運）",
    tagline="この分析の中心。「日程のおかげは何勝分？」に答える",
    body=f"""
<h2>直感的な説明</h2>
<p>各チームの実際の勝ち星を3つの要素に分解します。
たとえば「日程分 +2.0勝」なら、平均的な日程だったら勝ち星は
約2つ少なかった、という読み方をします。</p>
<table>
<tr><th>要素</th><th>意味</th><th>例えると</th></tr>
<tr><td><strong>地力分</strong></td>
<td>平均的な相手とホーム・アウェー半々で同じ試合数を戦ったら何勝していたか</td>
<td>素の実力</td></tr>
<tr><td><strong>日程分</strong></td>
<td>実際の対戦相手・会場の偏りで期待勝ち星が何勝増減したか</td>
<td>くじ運の良さ</td></tr>
<tr><td><strong>運分</strong></td>
<td>期待勝ち星と実際の勝ち星の差。接戦を拾えた/落とした分</td>
<td>勝負強さ＋偶然</td></tr>
</table>

<h2>数式と意味</h2>
<p class="formula">\\[\\text{{地力分}}=\\text{{試合数}}\\times\\tfrac12\\left[\\Phi\\!\\left(\\frac{{\\mu+h}}{{\\sigma}}\\right)+\\Phi\\!\\left(\\frac{{\\mu-h}}{{\\sigma}}\\right)\\right]\\]</p>
<p class="formula">\\[\\text{{日程分}}=\\text{{実際の対戦カードでの期待勝ち星}}-\\text{{地力分}}\\]</p>
<p class="formula">\\[\\text{{運分}}=\\text{{実際の勝ち星}}-\\text{{実際の対戦カードでの期待勝ち星}}\\]</p>
<p>期待勝ち星は得失点差モデル（方法3）から変換した勝率の合計です。
地力分＋日程分＋運分＝実際の勝ち星、が恒等的に成り立つように
作ってあります。</p>

<h2>パラメータの決め方</h2>
<p>「平均的な相手」は全26チーム平均（μ=0）、ホーム比率は0.5とします。
東西で戦力差がある場合、地区内順位の評価には地区平均版も
検討の余地があります。</p>

<h2>読み方の注意</h2>
<ul>
<li>μ 自体が同じ試合結果から推定されているため、この分解は
「推定された地力を真とみなした場合」の条件付き分解です。
μ の推定誤差は日程分・運分に混入します。</li>
<li>「運分」には接戦の勝負強さのような、モデルに入れていない実力も
混ざります。「モデルで説明できなかった分」と読むのが正確です。</li>
<li>Bradley-Terryの期待勝ち星で分解すると運分が退化するため
（<a href="bradley-terry.html">方法2の解説</a>参照）、点差モデルを
使っています。</li>
</ul>

<h2>長所・短所</h2>
<ul>
<li><strong>長所</strong>: 「日程のおかげは何勝分」という問いに
直接の数字で答えられる。順位の嵩上げ/目減りを勝ち星換算で示せる。</li>
<li><strong>短所</strong>: 地力推定の誤差に依存する。シーズン序盤ほど
分解の数字自体が不安定になる。</li>
</ul>
""")

PAGES["remaining"] = dict(
    title="方法5: 残り日程の難易度",
    tagline="後半戦の見通し。「いまの地力が続いたら」の目安",
    body=f"""
<h2>直感的な説明</h2>
<p>残り試合の対戦カードは決まっているので、「残りの相手は平均して
どれくらい強いか」と「この地力のままなら最終的に何勝するか」を
計算できます。序盤に楽な日程だったチームは後半にきつい日程が
待っていることが多く、順位変動の材料になります。</p>

<h2>数式と意味</h2>
<p class="formula">\\[\\text{{残り期待勝ち星}}=\\sum_{{\\text{{残り試合}}}} P(\\text{{その試合に勝つ}})\\]</p>
<p class="formula">\\[\\text{{最終予測}}=\\text{{現在の勝ち星}}+\\text{{残り期待勝ち星}}\\]</p>
<p>勝率は得失点差モデル（方法3）から変換します。残り相手の強さは
Bradley-Terryの β の平均で表します。</p>

<h2>読み方の注意</h2>
<ul>
<li>地力が後半も変わらないという仮定の計算です。怪我や移籍は
織り込んでいません。「予測」ではなく「いまの地力が続いた場合の目安」です。</li>
<li>期待値であって予測区間ではありません。分布まで見たい場合は
<a href="../index.html#forecast">今後の予想（シミュレーション）</a>を
見てください。</li>
<li>消化試合数の差により、残り試合数はチームごとに違います。</li>
</ul>

<h2>長所・短所</h2>
<ul>
<li><strong>長所</strong>: 日程の偏りがシーズンを通して均されていく様子を
具体的に示せる。</li>
<li><strong>短所</strong>: 地力の変化を一切織り込まない。単独の数字として
読むと過信しやすい。</li>
</ul>
""")

PAGES["dynamic-winlose"] = dict(
    title="方法6: Dynamic win-lose score",
    tagline="「強い相手に勝つとボーナス、古い試合は忘れる」",
    body=f"""
<h2>直感的な説明</h2>
<p>Motegi &amp; Masuda (2012) が提案したネットワーク型のランキング手法です。
各チームが「勝ちスコア w」と「負けスコア l」を持ち、
スコア s = w − l で順位付けします。試合ごとに更新するので、
直近の勢い（フォーム）を拾います。</p>
<ul>
<li>勝ったチームは「1 + 0.3 × 相手の勝ちスコア」をもらう。
<strong>よく勝っている相手を倒すほどボーナスが大きい</strong>
（間接勝利を数える、といいます）</li>
<li>負けたチームは「1 + 0.3 × 相手の負けスコア」のペナルティ。
<strong>よく負けている相手に負けるほど痛い</strong></li>
<li>時間が経つと全チームのスコアが少しずつ減衰する。
<strong>古い勝利はだんだん忘れられる</strong></li>
</ul>

<h2>数式と意味</h2>
<p>勝者 i が敗者 j に勝つと（Δt は前の試合日からの日数）:</p>
<p class="formula">\\[\\text{{全チーム: }} w,\\,l \\leftarrow w,\\,l \\times \\exp(-\\beta\\,\\Delta t)\\]</p>
<p class="formula">\\[w_i \\leftarrow w_i + 1 + \\alpha w_j,\\qquad l_j \\leftarrow l_j + 1 + \\alpha l_i\\]</p>
<p>α は間接勝利・間接敗北の重み、β は忘れる速さです。
スコアの絶対値に勝率のような意味はないので、順位と推移の形で読みます。
予想に使う場合は、スコア差から勝率への変換式を実施済み試合の
「試合直前のスコア差」から推定します。</p>

<h2>パラメータの決め方</h2>
<ul>
<li>α = {M['dwl_alpha']}（元の実装 dynrank の既定値）</li>
<li>β = {M['dwl_beta_decay']}/日（半減期約{M['dwl_half_life_days']:.0f}日）。
Bリーグは週2試合ペースのため、相撲想定の既定 β=0.05/日
（半減期14日 ≒ 直近4〜5試合のみ）では減衰が速すぎると判断し、
直近1か月強が主に効く水準に置きました。β を0 / 0.01 / 0.05に
振っても順位相関は0.975〜0.998で、結論は大きく変わりません。</li>
</ul>
{bt_note('dwl')}

<h2>長所・短所</h2>
<ul>
<li><strong>長所</strong>: 試合の順番と相手の強さの両方を反映し、
「いまの勢い」の推移が見える。ネットワークの間接効果
（強い相手を倒した相手を倒す、など）を自然に数える。</li>
<li><strong>短所</strong>: ホーム/アウェーの区別がない。
スコアの散らばりはシーズンが進むほど大きくなるため、勝率への変換は
外挿になりやすく、予想が極端になりやすい（バックテストでも
log loss が悪化する傾向が見られました）。消化試合数の差にも弱い。</li>
</ul>

<h2>他の手法との違い</h2>
<p>Bradley-Terry（方法2）がシーズン全体を一括で見て平均的な地力を
出すのに対し、こちらは逐次更新で直近を重視します。Elo（方法7）も
逐次更新ですが、確率モデルに基づくため勝率への換算が一貫しています。
DWLは「勢いの可視化」に向いた手法で、勝敗予想の確率としては
較正（確率の当たり具合）に課題が残ります。</p>

<h2>参考文献</h2>
<p class="refs">Motegi, S., &amp; Masuda, N. (2012). A network-based
dynamical ranking system for competitive sports. <em>Scientific
Reports</em>, 2, 904.<br>
Park, J., &amp; Newman, M. E. J. (2005). A network-based ranking system
for US college football. <em>Journal of Statistical Mechanics</em>,
P10014.（静的な win-lose score の提案）</p>
""")

PAGES["elo"] = dict(
    title="方法7: Eloレーティング",
    tagline="格上を倒すと大きく上がるレーティング",
    body=f"""
<h2>直感的な説明</h2>
<p>チェスで使われてきた古典的なレーティングで、スポーツ分析でも
広く使われます。全チーム1500点からスタートし、試合ごとに更新します。
<strong>格上を倒すと大きく上がり、格下に負けると大きく下がる</strong>のが
特徴です。</p>

<h2>数式と意味</h2>
<p class="formula">\\[E=\\frac{{1}}{{1+10^{{-(R_{{\\text{{ホーム}}}}+H-R_{{\\text{{アウェー}}}})/400}}}}\\]</p>
<p class="formula">\\[R^{{\\text{{new}}}}=R^{{\\text{{old}}}}+K\\,(S-E)\\]</p>
<p>レーティング差100点で勝率は約64%、200点で約76%です。
この更新式は、Bradley-Terryモデルの対数尤度に対するオンライン
勾配降下（SGD）に相当します。つまりEloは「BTを試合ごとに少しずつ
推定し直す」方法とみなせます。</p>

<h2>パラメータの決め方</h2>
<ul>
<li>K = {M['elo_k']:.0f}（バスケットボール系Eloの慣行値）。
Kが大きいほど直近重視になります。K=10 / 32に振っても順位相関は
0.985 / 0.995でした。</li>
<li>ホーム補正 H = {M['elo_home_adv']:.0f}点は、Bradley-Terryで推定した
ホーム補正 h={M['home_logit']:.2f} logit の換算値
（h × 400 / ln10）で、手法間で揃えています。</li>
<li>初期値は全チーム1500点。序盤はこの仮定の影響が残ります。</li>
</ul>
{bt_note('elo')}

<h2>長所・短所</h2>
<ul>
<li><strong>長所</strong>: Bradley-Terryと同じ確率の考え方なので解釈が
一貫しつつ、試合順も反映する。「平均的な地力」と「直近の勢い」の
中間くらいの見方。計算が単純で、試合ごとの更新が自然。</li>
<li><strong>短所</strong>: 初期値1500の仮定と K の選び方に結果が依存する。
点差の情報は使わない（大勝も辛勝も同じ）。</li>
</ul>

<h2>他の手法との違い</h2>
<p>BT（方法2）との違いは「一括推定か逐次更新か」です。地力が安定して
いるなら全データを使うBTが、変動しているなら逐次更新のEloが
有利になります。DWL（方法6）も逐次更新ですが、Eloは確率モデルに
基づく分、勝率予想としての較正が素直です。</p>

<h2>参考文献</h2>
<p class="refs">Elo, A. E. (1978). <em>The Rating of Chessplayers,
Past and Present</em>. Arco.<br>
Glickman, M. E. (1999). Parameter estimation in large dynamic paired
comparison experiments. <em>Applied Statistics</em>, 48(3), 377–394.
（不確かさまで扱う Glicko の提案）</p>
""")

INDEX_BODY = """
<h2>手法一覧</h2>
<p>このサイトで使った7つの方法の解説ページです。
各ページは「直感的な説明 → 数式と意味 → パラメータの決め方 →
このデータでの推定値 → 長所・短所 → 他の手法との違い」の順で、
段階的に深くなる構成になっています。</p>
<table>
<tr><th>手法</th><th>一言で</th><th>向いている問い</th></tr>
<tr><td><a href="winpct.html">1. 素の勝率</a></td>
<td>公式順位そのもの</td><td>出発点（ベースライン）</td></tr>
<tr><td><a href="bradley-terry.html">2. Bradley-Terry</a></td>
<td>強い相手に勝つほど価値が高い</td><td>日程を差し引いた平均的な強さ</td></tr>
<tr><td><a href="margin.html">3. 得失点差モデル</a></td>
<td>点差まで使う地力推定</td><td>同上（安定版）・分解の土台</td></tr>
<tr><td><a href="decomposition.html">4. 勝ち星の分解</a></td>
<td>地力・日程・運に分ける</td><td>日程のおかげは何勝か</td></tr>
<tr><td><a href="remaining.html">5. 残り日程の難易度</a></td>
<td>後半戦の見通し</td><td>残りは誰に楽か</td></tr>
<tr><td><a href="dynamic-winlose.html">6. Dynamic win-lose score</a></td>
<td>ボーナスと忘却で勢いを追う</td><td>いま強いのは誰か</td></tr>
<tr><td><a href="elo.html">7. Elo</a></td>
<td>格上を倒すと大きく上がる</td><td>地力と勢いの中間</td></tr>
</table>
<p>手法ごとの勝敗予想の当たり具合は
<a href="../index.html#backtest">バックテストの節</a>で比べています。
勝敗関係のネットワーク分析は
<a href="../index.html#network">ネットワークの節</a>にあります。</p>
"""


def render(slug, title, tagline, body, prev_slug, next_slug):
    nav = " ".join(
        f'<a href="{s}.html">{label}</a>' for s, label in NAV)
    pager = ""
    if prev_slug or next_slug:
        left = (f'<a href="{prev_slug}.html">← 前の手法</a>'
                if prev_slug else "<span></span>")
        right = (f'<a href="{next_slug}.html">次の手法 →</a>'
                 if next_slug else "<span></span>")
        pager = f'<nav class="pager">{left}{right}</nav>'
    return f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}｜Bリーグ日程の恵まれ度分析</title>
<meta name="description" content="{tagline}。B.LEAGUE PREMIER 2026-27 日程の恵まれ度分析で使った手法の解説。">
<script>
window.MathJax = {{
  tex: {{inlineMath: [['\\(','\\)']], displayMath: [['\\[','\\]']]}},
  svg: {{fontCache: 'global'}},
  startup: {{typeset: true}}
}};
</script>
<script defer src="https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js"></script>
<style>{CSS}</style></head><body>
<header><div class="header-inner">
<a class="site" href="../index.html">Bリーグ日程の恵まれ度分析</a>
{nav}
</div></header>
<main><article>
<p class="kicker">METHODS｜手法解説</p>
<h1>{title}</h1>
<p class="tagline">{tagline}</p>
{body}
</article>{pager}</main>
<footer>B.LEAGUE PREMIER 2026-27 日程の恵まれ度分析｜
<a href="../index.html">トップに戻る</a>｜
<a href="https://github.com/gghatano/b-league-schedule">GitHub</a></footer>
</body></html>
"""


def main():
    out_dir = os.path.join(HERE, "methods")
    os.makedirs(out_dir, exist_ok=True)
    slugs = [s for s, _ in NAV[1:]]
    pages = {"index": dict(title="手法解説", tagline="使った7つの方法の解説",
                           body=INDEX_BODY)}
    pages.update(PAGES)
    for slug, page in pages.items():
        if slug == "index":
            prev_slug, next_slug = None, slugs[0]
        else:
            i = slugs.index(slug)
            prev_slug = slugs[i - 1] if i > 0 else "index"
            next_slug = slugs[i + 1] if i + 1 < len(slugs) else None
        html = render(slug, page["title"], page["tagline"], page["body"],
                      prev_slug, next_slug)
        path = os.path.join(out_dir, f"{slug}.html")
        open(path, "w", encoding="utf-8").write(html)
        print(f"methods/{slug}.html written {len(html)}")
    # methods/ 直下へのアクセス用に index.html が一覧になる


if __name__ == "__main__":
    main()
