#!/usr/bin/env python3
"""B.LEAGUE PREMIER 2026-27: 順位は日程に恵まれているか

手法:
  1. 素の勝率
  2. Bradley-Terry (勝敗のみ, ホーム補正, 弱いL2正則化)
  3. BT + 得失点差 (点差を正規モデルで回帰し, 推定点差を勝率に変換)
  4. 日程の恵まれ度の分解 (地力分 / 日程分 / 運分)  ※点差モデルベース
  5. 残り日程の難易度と最終勝ち星の期待値
  6. Dynamic win-lose score (Motegi & Masuda 2012, 指数減衰+オンライン更新)
  7. Elo (ホーム補正つき, BTのオンライン近似)

入力: games.csv (date,home,away,home_score,away_score) スコア空欄=未実施
出力: results.json / results.csv / index.html
"""
import csv
import json
import math
import os
from collections import defaultdict
from datetime import date

import numpy as np
from scipy.optimize import minimize
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))

SHORT = {
    "仙台89ERS": "仙台", "群馬クレインサンダーズ": "群馬", "アルバルク東京": "A東京",
    "サンロッカーズ渋谷": "東京SR", "富山グラウジーズ": "富山", "レバンガ北海道": "北海道",
    "千葉ジェッツ": "千葉J", "茨城ロボッツ": "茨城", "宇都宮ブレックス": "宇都宮",
    "川崎ブレイブサンダース": "川崎", "横浜ビー・コルセアーズ": "横浜BC",
    "秋田ノーザンハピネッツ": "秋田", "アルティーリ千葉": "A千葉",
    "名古屋ダイヤモンドドルフィンズ": "名古屋D", "広島ドラゴンフライズ": "広島",
    "京都ハンナリーズ": "京都", "三遠ネオフェニックス": "三遠", "シーホース三河": "三河",
    "琉球ゴールデンキングス": "琉球", "長崎ヴェルカ": "長崎", "島根スサノオマジック": "島根",
    "滋賀レイクス": "滋賀", "信州ブレイブウォリアーズ": "信州", "神戸ストークス": "神戸",
    "大阪エヴェッサ": "大阪", "佐賀バルーナーズ": "佐賀",
}
EAST = ["仙台89ERS", "群馬クレインサンダーズ", "アルバルク東京", "サンロッカーズ渋谷",
        "富山グラウジーズ", "レバンガ北海道", "千葉ジェッツ", "茨城ロボッツ",
        "宇都宮ブレックス", "川崎ブレイブサンダース", "横浜ビー・コルセアーズ",
        "秋田ノーザンハピネッツ", "アルティーリ千葉"]
# 2026-12-30 終了時点の公式順位表（12/27公式順位表に12/30の7試合を加算し、
# 名古屋D・京都・琉球等の勝敗・得失差を報道・順位表と照合） (検証用: 勝, 敗, 得失差)
OFFICIAL = {
    "仙台89ERS": (21, 5, 280), "群馬クレインサンダーズ": (20, 6, 243),
    "アルバルク東京": (22, 7, 308), "サンロッカーズ渋谷": (20, 7, 278),
    "富山グラウジーズ": (16, 12, -61), "レバンガ北海道": (16, 12, 19),
    "千葉ジェッツ": (15, 14, -37), "茨城ロボッツ": (13, 15, 52),
    "宇都宮ブレックス": (11, 15, -31), "川崎ブレイブサンダース": (10, 17, -44),
    "横浜ビー・コルセアーズ": (9, 19, -272), "秋田ノーザンハピネッツ": (7, 21, -231),
    "アルティーリ千葉": (7, 21, -253), "名古屋ダイヤモンドドルフィンズ": (22, 3, 327),
    "広島ドラゴンフライズ": (22, 5, 286), "京都ハンナリーズ": (17, 10, 127),
    "三遠ネオフェニックス": (14, 10, 53), "シーホース三河": (14, 11, 126),
    "琉球ゴールデンキングス": (15, 11, 41), "長崎ヴェルカ": (16, 13, 20),
    "島根スサノオマジック": (13, 14, 95), "滋賀レイクス": (11, 15, -42),
    "信州ブレイブウォリアーズ": (8, 20, -160), "神戸ストークス": (5, 22, -255),
    "大阪エヴェッサ": (4, 23, -465), "佐賀バルーナーズ": (3, 23, -404),
}


def load():
    rows = list(csv.DictReader(open(os.path.join(HERE, "games.csv"), encoding="utf-8")))
    played, remaining = [], []
    for r in rows:
        if r["home_score"] not in ("", None):
            played.append((r["date"], r["home"], r["away"],
                           int(r["home_score"]), int(r["away_score"])))
        else:
            remaining.append((r["date"], r["home"], r["away"]))
    return played, remaining


def fit_bt(teams, played, lam=1.0):
    """P(home win) = sigmoid(beta_home - beta_away + h). L2 prior N(0, 1/lam) on beta."""
    idx = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    H = np.array([idx[g[1]] for g in played])
    A = np.array([idx[g[2]] for g in played])
    y = np.array([1.0 if g[3] > g[4] else 0.0 for g in played])

    def nll(p):
        beta, h = p[:n], p[n]
        z = beta[H] - beta[A] + h
        ll = np.sum(y * z - np.logaddexp(0, z))
        return -ll + 0.5 * lam * np.sum(beta ** 2)

    def grad(p):
        beta, h = p[:n], p[n]
        z = beta[H] - beta[A] + h
        pr = 1 / (1 + np.exp(-z))
        d = pr - y
        g = np.zeros(n + 1)
        np.add.at(g, H, d)
        np.add.at(g, A, -d)
        g[:n] += lam * beta
        g[n] = np.sum(d)
        return g

    res = minimize(nll, np.zeros(n + 1), jac=grad, method="L-BFGS-B")
    beta = res.x[:n] - np.mean(res.x[:n])
    return beta, float(res.x[n])


def fit_margin(teams, played, lam=0.02):
    """margin = mu_home - mu_away + h_pts + eps, eps~N(0, sigma^2). Ridge回帰."""
    idx = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    X = np.zeros((len(played), n + 1))
    m = np.zeros(len(played))
    for k, g in enumerate(played):
        X[k, idx[g[1]]] = 1
        X[k, idx[g[2]]] = -1
        X[k, n] = 1
        m[k] = g[3] - g[4]
    # 不戦勝 20-0 は点差モデルから除外
    keep = np.array([not (g[3] == 20 and g[4] == 0) for g in played])
    X, m = X[keep], m[keep]
    P = np.eye(n + 1) * lam
    P[n, n] = 0.0
    coef = np.linalg.solve(X.T @ X + P, X.T @ m)
    resid = m - X @ coef
    sigma = float(np.std(resid))
    mu = coef[:n] - np.mean(coef[:n])
    return mu, float(coef[n]), sigma


def sigmoid(z):
    return 1 / (1 + np.exp(-z))


def _ordinal(s):
    y, m, d = map(int, s.split("-"))
    return date(y, m, d).toordinal()


def dynamic_winlose(teams, played, alpha=0.3, beta_decay=0.02):
    """Motegi & Masuda (2012) dynamic win-lose score.

    各チームが勝ちスコア w と負けスコア l を持ち、スコア s = w - l。
    試合 (勝者i が敗者j に勝利, 時刻t[日]) ごとに:
      1. 全チーム減衰: w, l *= exp(-beta_decay * Δt)   Δt = 前の試合日からの日数
      2. w_i += 1 + alpha * w_j   (強い相手を倒すほどボーナス)
      3. l_j += 1 + alpha * l_i   (弱い相手に負けるほどペナルティ)
    定義はユーザーの dynrank 実装 (dynamic-winlose-score) に一致。
    返り値: (最終スコア dict, 日次スナップショット [(date, {team: s}), ...])
    同一日の試合は日付順に逐次処理し、その日の全試合後にスナップショットを取る。
    """
    w = {t: 0.0 for t in teams}
    l = {t: 0.0 for t in teams}
    last_t = None
    series = []
    games = sorted(played, key=lambda g: g[0])
    for k, (d, home, away, hs, as_) in enumerate(games):
        t = _ordinal(d)
        if last_t is not None and t > last_t:
            decay = math.exp(-beta_decay * (t - last_t))
            for tm in teams:
                w[tm] *= decay
                l[tm] *= decay
        winner, loser = (home, away) if hs > as_ else (away, home)
        w_loser, l_winner = w[loser], l[winner]  # 更新前の相手スコアを読む
        w[winner] += 1.0 + alpha * w_loser
        l[loser] += 1.0 + alpha * l_winner
        last_t = t
        if k + 1 == len(games) or games[k + 1][0] != d:
            series.append((d, {tm: w[tm] - l[tm] for tm in teams}))
    return {tm: w[tm] - l[tm] for tm in teams}, series


def elo_ratings(teams, played, k_factor=20.0, home_adv=43.0, initial=1500.0):
    """Elo (ホーム補正つき)。BTモデルのオンライン近似 (SGD)。

    E_home = 1 / (1 + 10^(-(R_home + home_adv - R_away)/400))
    R += K * (結果 - E)。home_adv はBT推定 h=0.25 logit を
    Elo点に換算した値 (0.25 * 400 / ln10 ≈ 43) を既定とする。
    返り値: (最終レーティング dict, 日次スナップショット)
    """
    r = {t: initial for t in teams}
    series = []
    games = sorted(played, key=lambda g: g[0])
    for k, (d, home, away, hs, as_) in enumerate(games):
        e_home = 1.0 / (1.0 + 10.0 ** (-(r[home] + home_adv - r[away]) / 400.0))
        y = 1.0 if hs > as_ else 0.0
        r[home] += k_factor * (y - e_home)
        r[away] += k_factor * ((1.0 - y) - (1.0 - e_home))
        if k + 1 == len(games) or games[k + 1][0] != d:
            series.append((d, dict(r)))
    return r, series


def main():
    played, remaining = load()
    teams = sorted({g[1] for g in played} | {g[2] for g in played},
                   key=lambda t: (t not in EAST, EAST.index(t) if t in EAST else t))
    idx = {t: i for i, t in enumerate(teams)}
    print(f"played={len(played)} remaining={len(remaining)} teams={len(teams)}")
    print(f"played range: {played[0][0]} .. {max(g[0] for g in played)}")
    print(f"remaining range: {min(g[0] for g in remaining)} .. {max(g[0] for g in remaining)}")

    # --- 検証: 公式順位表との照合 ---
    W = defaultdict(int); L = defaultdict(int); DIFF = defaultdict(int)
    for _, h, a, hs, as_ in played:
        if hs > as_:
            W[h] += 1; L[a] += 1
        else:
            W[a] += 1; L[h] += 1
        DIFF[h] += hs - as_; DIFF[a] += as_ - hs
    print("\n[検証] 公式順位表(12/30)との照合:")
    bad = 0
    for t in teams:
        ow, ol, od = OFFICIAL[t]
        ok = (W[t], L[t], DIFF[t]) == (ow, ol, od)
        if not ok:
            bad += 1
            print(f"  不一致 {SHORT[t]}: 集計 {W[t]}-{L[t]} diff{DIFF[t]} / 公式 {ow}-{ol} diff{od}")
    print("  全チーム一致" if bad == 0 else f"  {bad}チーム不一致")

    beta, h = fit_bt(teams, played, lam=0.25)
    mu, h_pts, sigma = fit_margin(teams, played)
    print(f"\nBT home補正 h = {h:.3f} (同格対戦のホーム勝率 {sigmoid(h):.3f})")
    print(f"点差モデル home補正 = {h_pts:.2f}点, 残差SD sigma = {sigma:.2f}点")

    # 感度: 正則化の強さ
    for lam in (0.1, 1.0, 5.0):
        b, hh = fit_bt(teams, played, lam=lam)
        print(f"  lam={lam}: h={hh:.3f}, beta範囲 [{b.min():.2f}, {b.max():.2f}]")

    # --- パターン6: Dynamic win-lose score / パターン7: Elo ---
    # DWL: alpha=0.3 は dynrank 既定。beta_decay は日単位で 0.02/日
    #   (半減期 ln2/0.02 ≈ 35日 ≒ 直近1か月強の試合が主に効く)。
    #   Bリーグは週2試合ペースなので、dynrank の相撲想定既定 0.05/日
    #   (半減期14日) では直近4〜5試合しか効かず速すぎる。
    # Elo: K=20 (NBA系の慣行値), ホーム補正はBT推定 h をElo点に換算。
    dwl_alpha, dwl_beta = 0.3, 0.02
    dwl, dwl_series = dynamic_winlose(teams, played, dwl_alpha, dwl_beta)
    elo_k = 20.0
    elo_home = h * 400.0 / math.log(10)
    elo, elo_series = elo_ratings(teams, played, elo_k, elo_home)
    print(f"\nDWL alpha={dwl_alpha}, beta_decay={dwl_beta}/日 "
          f"(半減期{math.log(2)/dwl_beta:.0f}日), Elo K={elo_k}, "
          f"ホーム補正={elo_home:.0f}点 (BT h={h:.3f}換算)")
    # 感度: 減衰率とKを振って順位の安定性を見る (Spearman相関)
    from scipy.stats import spearmanr
    for bd in (0.0, 0.01, 0.05):
        s_alt, _ = dynamic_winlose(teams, played, dwl_alpha, bd)
        rho = spearmanr([dwl[t] for t in teams], [s_alt[t] for t in teams]).statistic
        print(f"  DWL beta_decay={bd}: 既定との順位相関 rho={rho:.3f}")
    for kk in (10.0, 32.0):
        e_alt, _ = elo_ratings(teams, played, kk, elo_home)
        rho = spearmanr([elo[t] for t in teams], [e_alt[t] for t in teams]).statistic
        print(f"  Elo K={kk:.0f}: 既定との順位相関 rho={rho:.3f}")

    # --- 分解 ---
    # 地力分: 平均相手(beta=0)・ホーム比率0.5 で同じ試合数を戦った場合の期待勝ち星
    #   = G * 0.5 * [sigmoid(beta+h) + sigmoid(beta-h)]
    # 日程分: 実際の対戦カードでの期待勝ち星 - 地力分
    # 運分:   実際の勝ち星 - 実際の対戦カードでの期待勝ち星
    # 注意: BT(勝敗)の最尤推定ではスコア方程式により
    #   実際の勝ち星 - 期待勝ち星 = lam * beta_i
    # となり「運分」が地力に比例して退化する。分解は点差モデル(mu, sigma)から
    # 変換した勝率 Phi((mu_i-mu_j+h_pts)/sigma) で行う。
    def winp(i, j, home_i=True):
        d = mu[i] - mu[j] + (h_pts if home_i else -h_pts)
        return float(norm.cdf(d / sigma))
    exp_actual = defaultdict(float)
    home_games = defaultdict(int); games = defaultdict(int)
    opp_beta_sum = defaultdict(float)
    for _, hh_, aa_, hs, as_ in played:
        p = winp(idx[hh_], idx[aa_])
        exp_actual[hh_] += p
        exp_actual[aa_] += 1 - p
        home_games[hh_] += 1
        games[hh_] += 1; games[aa_] += 1
        opp_beta_sum[hh_] += beta[idx[aa_]]
        opp_beta_sum[aa_] += beta[idx[hh_]]

    # --- 残り日程 ---
    rem_games = defaultdict(int); rem_exp = defaultdict(float)
    rem_opp = defaultdict(float); rem_home = defaultdict(int)
    for _, hh_, aa_ in remaining:
        p = winp(idx[hh_], idx[aa_])
        rem_exp[hh_] += p; rem_exp[aa_] += 1 - p
        rem_games[hh_] += 1; rem_games[aa_] += 1
        rem_opp[hh_] += beta[idx[aa_]]; rem_opp[aa_] += beta[idx[hh_]]
        rem_home[hh_] += 1

    rows = []
    for t in teams:
        i = idx[t]; g = games[t]
        base = g * 0.5 * (float(norm.cdf((mu[i] + h_pts) / sigma))
                          + float(norm.cdf((mu[i] - h_pts) / sigma)))
        sched = exp_actual[t] - base
        luck = W[t] - exp_actual[t]
        rows.append(dict(
            team=t, short=SHORT[t], conf="東" if t in EAST else "西",
            games=g, wins=W[t], losses=L[t], winpct=W[t] / g, diff=DIFF[t],
            home_ratio=home_games[t] / g,
            beta=float(beta[i]), mu=float(mu[i]),
            dwl=float(dwl[t]), elo=float(elo[t]),
            opp_beta_avg=opp_beta_sum[t] / g,
            base_wins=float(base), sched_wins=float(sched), luck_wins=float(luck),
            exp_wins=float(exp_actual[t]),
            rem_games=rem_games[t], rem_exp_wins=float(rem_exp[t]),
            rem_opp_beta_avg=rem_opp[t] / rem_games[t] if rem_games[t] else 0.0,
            rem_home_ratio=rem_home[t] / rem_games[t] if rem_games[t] else 0.0,
            proj_final_wins=float(W[t] + rem_exp[t]),
        ))

    def rank(key, reverse=True):
        order = sorted(rows, key=lambda r: r[key], reverse=reverse)
        for k, r in enumerate(order, 1):
            r[key + "_rank"] = k
    rank("winpct"); rank("beta"); rank("mu"); rank("proj_final_wins")
    rank("dwl"); rank("elo")

    def series_json(series):
        return dict(dates=[d for d, _ in series],
                    scores={SHORT[t]: [round(s[t], 3) for _, s in series]
                            for t in teams})

    out = dict(meta=dict(played=len(played), remaining=len(remaining),
                         cutoff=max(g[0] for g in played),
                         home_logit=h, home_winpct=float(sigmoid(h)),
                         home_pts=h_pts, sigma_pts=sigma,
                         dwl_alpha=dwl_alpha, dwl_beta_decay=dwl_beta,
                         dwl_half_life_days=math.log(2) / dwl_beta,
                         elo_k=elo_k, elo_home_adv=elo_home),
               teams=rows,
               dwl_series=series_json(dwl_series),
               elo_series=series_json(elo_series))
    with open(os.path.join(HERE, "results.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    with open(os.path.join(HERE, "results.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    print("\n=== 勝率順 vs BT順 (全体26チーム) ===")
    for r in sorted(rows, key=lambda r: r["winpct_rank"]):
        print(f"{r['short']:>5} {r['conf']} {r['wins']:>2}-{r['losses']:<2} "
              f"勝率{r['winpct']:.3f}(#{r['winpct_rank']:>2}) beta{r['beta']:+.2f}(#{r['beta_rank']:>2}) "
              f"mu{r['mu']:+5.1f}(#{r['mu_rank']:>2}) 日程{r['sched_wins']:+.2f}勝 運{r['luck_wins']:+.2f}勝 "
              f"残{r['rem_games']}試合 期待{r['rem_exp_wins']:.1f}勝 最終予測{r['proj_final_wins']:.1f}勝")
    print("\n日程に恵まれた順:", [(r["short"], round(r["sched_wins"], 2))
                              for r in sorted(rows, key=lambda r: -r["sched_wins"])[:5]])
    print("日程がきつかった順:", [(r["short"], round(r["sched_wins"], 2))
                                for r in sorted(rows, key=lambda r: r["sched_wins"])[:5]])
    print("運が良かった順:", [(r["short"], round(r["luck_wins"], 2))
                            for r in sorted(rows, key=lambda r: -r["luck_wins"])[:5]])
    print("残り日程が楽な順(相手beta平均):", [(r["short"], round(r["rem_opp_beta_avg"], 2))
                                         for r in sorted(rows, key=lambda r: r["rem_opp_beta_avg"])[:5]])
    print("残り日程がきつい順:", [(r["short"], round(r["rem_opp_beta_avg"], 2))
                              for r in sorted(rows, key=lambda r: -r["rem_opp_beta_avg"])[:5]])
    print("\n=== Dynamic win-lose / Elo (全体26チーム) ===")
    for r in sorted(rows, key=lambda r: r["dwl_rank"]):
        print(f"{r['short']:>5} DWL{r['dwl']:+6.2f}(#{r['dwl_rank']:>2}) "
              f"Elo{r['elo']:.0f}(#{r['elo_rank']:>2}) "
              f"BT#{r['beta_rank']:>2} 勝率#{r['winpct_rank']:>2}")
    print("DWL順位がBTより高い順(直近の勢い):",
          [(r["short"], r["beta_rank"] - r["dwl_rank"])
           for r in sorted(rows, key=lambda r: r["dwl_rank"] - r["beta_rank"])[:5]])
    print("DWL順位がBTより低い順:",
          [(r["short"], r["beta_rank"] - r["dwl_rank"])
           for r in sorted(rows, key=lambda r: r["beta_rank"] - r["dwl_rank"])[:5]])


if __name__ == "__main__":
    main()
