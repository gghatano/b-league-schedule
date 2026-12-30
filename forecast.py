#!/usr/bin/env python3
"""B.LEAGUE PREMIER 2026-27: 複数手法による残りシーズンの予想

残り436試合を、各手法の勝率モデルでモンテカルロ・シミュレーションする
(10,000回、乱数シード固定)。手法ごとに最終勝ち星の期待値と90%区間、
地区優勝確率、プレーオフ進出確率を出す。

勝率モデル:
  - bt:     sigmoid(beta_home - beta_away + h)            [手法2]
  - margin: Phi((mu_home - mu_away + h_pts) / sigma)     [手法3]
  - elo:    1 / (1 + 10^(-(R_home + H - R_away)/400))    [手法7]
  - dwl:    sigmoid(a * (s_home - s_away) + c)           [手法6]
            DWLスコア差から勝率への変換係数 a, c は、実施済み344試合について
            「試合直前のスコア差」と勝敗からロジスティック回帰で推定する
            (c はホーム補正の役割。DWL自体はホームを区別しないため)
  - winpct: sigmoid(a * (勝率_home - 勝率_away) + c)     [手法1・参考]
            係数は実施済み試合の「試合直前までの累積勝率差」から推定し、
            予想には現時点の勝率を使う

プレーオフ形式 (2026-27 B.LEAGUE PREMIER):
  各地区上位3クラブ (計6) + 残り20クラブのうち上位2クラブ
  (ワイルドカード) の計8クラブ。
  出典: B.LEAGUEリーグ戦試合実施要項 第9条
  https://www.bleague.jp/files/user/about/pdf/r-19.pdf
  順位は勝率 (全チーム60試合なので勝ち星順と同等)。
  同率の場合は公式には当該クラブ間の対戦成績・得失点差等で決まるが、
  シミュレーションでは簡易にランダムなタイブレークで処理する
  (同率で並んだチームが等確率で上位になる、という近似)。

入力: games.csv
出力: forecast.json / forecast.csv
"""
import csv
import json
import math
import os
from collections import defaultdict

import numpy as np
from scipy.optimize import minimize
from scipy.stats import norm

import analyze as az

HERE = os.path.dirname(os.path.abspath(__file__))
N_SIM = 10000
SEED = 42

METHODS = [
    ("bt", "Bradley-Terry"),
    ("margin", "得失点差モデル"),
    ("elo", "Elo"),
    ("dwl", "Dynamic win-lose"),
    ("winpct", "素の勝率（参考）"),
]


def sigmoid(z):
    return 1 / (1 + np.exp(-z))


def fit_logistic_1d(x, y):
    """y ~ sigmoid(a*x + c) を最尤推定。返り値 (a, c)。"""
    def nll(p):
        z = p[0] * x + p[1]
        return -np.sum(y * z - np.logaddexp(0, z))
    res = minimize(nll, np.array([1.0, 0.0]), method="Nelder-Mead")
    return float(res.x[0]), float(res.x[1])


def dwl_pregame_diffs(teams, played, alpha=0.3, beta_decay=0.02):
    """実施済み試合を時系列に再生し、試合直前のDWLスコア差 (home-away) を返す。
    更新規則は analyze.dynamic_winlose と同一。"""
    w = {t: 0.0 for t in teams}
    l = {t: 0.0 for t in teams}
    last_t = None
    diffs, ys = [], []
    for d, home, away, hs, as_ in sorted(played, key=lambda g: g[0]):
        t = az._ordinal(d)
        if last_t is not None and t > last_t:
            decay = math.exp(-beta_decay * (t - last_t))
            for tm in teams:
                w[tm] *= decay
                l[tm] *= decay
        diffs.append((w[home] - l[home]) - (w[away] - l[away]))
        ys.append(1.0 if hs > as_ else 0.0)
        winner, loser = (home, away) if hs > as_ else (away, home)
        w_loser, l_winner = w[loser], l[winner]
        w[winner] += 1.0 + alpha * w_loser
        l[loser] += 1.0 + alpha * l_winner
        last_t = t
    return np.array(diffs), np.array(ys)


def winpct_pregame_diffs(teams, played, min_games=5):
    """試合直前までの累積勝率差 (home-away)。両チームとも min_games 以上
    消化した試合だけを使う (序盤の勝率はノイズが大きいため)。"""
    W = defaultdict(int)
    G = defaultdict(int)
    diffs, ys = [], []
    for d, home, away, hs, as_ in sorted(played, key=lambda g: g[0]):
        if G[home] >= min_games and G[away] >= min_games:
            diffs.append(W[home] / G[home] - W[away] / G[away])
            ys.append(1.0 if hs > as_ else 0.0)
        winner = home if hs > as_ else away
        W[winner] += 1
        G[home] += 1
        G[away] += 1
    return np.array(diffs), np.array(ys)


def main():
    played, remaining = az.load()
    teams = sorted({g[1] for g in played} | {g[2] for g in played},
                   key=lambda t: (t not in az.EAST,
                                  az.EAST.index(t) if t in az.EAST else t))
    idx = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    print(f"played={len(played)} remaining={len(remaining)} teams={n}")

    wins_now = np.zeros(n, dtype=int)
    games_now = np.zeros(n, dtype=int)
    for _, h, a, hs, as_ in played:
        wins_now[idx[h if hs > as_ else a]] += 1
        games_now[idx[h]] += 1
        games_now[idx[a]] += 1

    # --- 各手法の強さ推定 (analyze.py と同じ設定) ---
    beta, h = az.fit_bt(teams, played, lam=0.25)
    mu, h_pts, sigma = az.fit_margin(teams, played)
    dwl, _ = az.dynamic_winlose(teams, played, 0.3, 0.02)
    elo_home = h * 400.0 / math.log(10)
    elo, _ = az.elo_ratings(teams, played, 20.0, elo_home)
    winpct = wins_now / games_now

    # DWL / 勝率 の勝率変換係数をフィット
    dx, dy = dwl_pregame_diffs(teams, played)
    dwl_a, dwl_c = fit_logistic_1d(dx, dy)
    wx, wy = winpct_pregame_diffs(teams, played)
    wp_a, wp_c = fit_logistic_1d(wx, wy)
    print(f"DWL変換: sigmoid({dwl_a:.4f} * スコア差 + {dwl_c:.3f}) "
          f"(フィット対象 {len(dx)}試合)")
    print(f"勝率変換: sigmoid({wp_a:.3f} * 勝率差 + {wp_c:.3f}) "
          f"(フィット対象 {len(wx)}試合)")

    # --- 残り試合の勝率 (ホーム勝率) を手法ごとに計算 ---
    H = np.array([idx[g[1]] for g in remaining])
    A = np.array([idx[g[2]] for g in remaining])
    dwl_arr = np.array([dwl[t] for t in teams])
    elo_arr = np.array([elo[t] for t in teams])
    probs = {
        "bt": sigmoid(beta[H] - beta[A] + h),
        "margin": norm.cdf((mu[H] - mu[A] + h_pts) / sigma),
        "elo": 1.0 / (1.0 + 10.0 ** (-(elo_arr[H] + elo_home - elo_arr[A]) / 400.0)),
        "dwl": sigmoid(dwl_a * (dwl_arr[H] - dwl_arr[A]) + dwl_c),
        "winpct": sigmoid(wp_a * (winpct[H] - winpct[A]) + wp_c),
    }

    east_mask = np.array([t in az.EAST for t in teams])
    rng = np.random.default_rng(SEED)

    results = {}
    for key, label in METHODS:
        p = probs[key]
        # シミュレーション: (N_SIM, 残り試合数) のホーム勝利フラグ
        home_win = rng.random((N_SIM, len(remaining))) < p
        final = np.tile(wins_now, (N_SIM, 1)).astype(float)
        # 勝ち星の集計 (incidence行列との積)
        inc_home = np.zeros((len(remaining), n))
        inc_away = np.zeros((len(remaining), n))
        inc_home[np.arange(len(remaining)), H] = 1
        inc_away[np.arange(len(remaining)), A] = 1
        final += home_win @ inc_home + (~home_win) @ inc_away

        # 順位付け: 勝ち星 + ランダムタイブレーク (同率は等確率で上位)
        score = final + rng.random((N_SIM, n)) * 0.5
        champ = np.zeros(n)
        playoff = np.zeros(n)
        for conf_mask in (east_mask, ~east_mask):
            conf_idx = np.where(conf_mask)[0]
            order = conf_idx[np.argsort(-score[:, conf_idx], axis=1)]
            np.add.at(champ, order[:, 0], 1)  # 地区1位
            for k in range(3):       # 地区上位3は自動進出
                np.add.at(playoff, order[:, k], 1)
        # ワイルドカード: 自動進出6チームを除いた中で上位2
        # (各シミュレーションで進出済みをマスクして全体順位を取る)
        # 上のループでは進出チームが分からないため、再度判定する
        qualified = np.zeros((N_SIM, n), dtype=bool)
        for conf_mask in (east_mask, ~east_mask):
            conf_idx = np.where(conf_mask)[0]
            order = conf_idx[np.argsort(-score[:, conf_idx], axis=1)]
            for k in range(3):
                qualified[np.arange(N_SIM), order[:, k]] = True
        rest_score = np.where(qualified, -np.inf, score)
        wc_order = np.argsort(-rest_score, axis=1)
        for k in range(2):
            np.add.at(playoff, wc_order[:, k], 1)

        results[key] = dict(
            label=label,
            exp_final=final.mean(axis=0),
            p05=np.percentile(final, 5, axis=0),
            p95=np.percentile(final, 95, axis=0),
            champ_prob=champ / N_SIM,
            playoff_prob=playoff / N_SIM,
        )
        print(f"\n=== {label} ===")
        order = np.argsort(-results[key]["exp_final"])
        for i in order:
            r = results[key]
            print(f"{az.SHORT[teams[i]]:>5} {'東' if east_mask[i] else '西'} "
                  f"現在{wins_now[i]}勝 最終期待{r['exp_final'][i]:.1f}勝 "
                  f"[{r['p05'][i]:.0f}-{r['p95'][i]:.0f}] "
                  f"地区優勝{r['champ_prob'][i]*100:.1f}% "
                  f"PO進出{r['playoff_prob'][i]*100:.1f}%")

    # --- 手法間の一致・不一致 ---
    keys = [k for k, _ in METHODS]
    print("\n=== 手法間の期待勝ち星の相関 (Pearson) ===")
    for i, k1 in enumerate(keys):
        for k2 in keys[i + 1:]:
            c = np.corrcoef(results[k1]["exp_final"],
                            results[k2]["exp_final"])[0, 1]
            print(f"  {k1} vs {k2}: {c:.3f}")
    print("\n手法で最も割れるチーム (期待勝ち星の最大-最小):")
    spread = np.array([max(results[k]["exp_final"][i] for k in keys)
                       - min(results[k]["exp_final"][i] for k in keys)
                       for i in range(n)])
    for i in np.argsort(-spread)[:8]:
        vals = {k: round(float(results[k]["exp_final"][i]), 1) for k in keys}
        print(f"  {az.SHORT[teams[i]]}: 幅{spread[i]:.1f}勝 {vals}")

    # --- 出力 ---
    out = dict(
        meta=dict(n_sim=N_SIM, seed=SEED, cutoff=max(g[0] for g in played),
                  remaining=len(remaining),
                  dwl_conv=dict(a=dwl_a, c=dwl_c, n_fit=len(dx)),
                  winpct_conv=dict(a=wp_a, c=wp_c, n_fit=len(wx)),
                  playoff_format="各地区上位3クラブ＋ワイルドカード2クラブ＝8クラブ"
                                 "（B.LEAGUEリーグ戦試合実施要項 第9条）",
                  tiebreak="同率はランダム（等確率）で処理する近似"),
        methods=[dict(key=k, label=label) for k, label in METHODS],
        teams=[
            dict(team=t, short=az.SHORT[t],
                 conf="東" if east_mask[i] else "西",
                 wins_now=int(wins_now[i]), games_now=int(games_now[i]),
                 by_method={
                     k: dict(exp_final=float(results[k]["exp_final"][i]),
                             p05=float(results[k]["p05"][i]),
                             p95=float(results[k]["p95"][i]),
                             champ_prob=float(results[k]["champ_prob"][i]),
                             playoff_prob=float(results[k]["playoff_prob"][i]))
                     for k in keys})
            for i, t in enumerate(teams)],
    )
    with open(os.path.join(HERE, "forecast.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    with open(os.path.join(HERE, "forecast.csv"), "w", encoding="utf-8",
              newline="") as f:
        w = csv.writer(f)
        w.writerow(["team", "short", "conf", "wins_now", "method",
                    "exp_final", "p05", "p95", "champ_prob", "playoff_prob"])
        for i, t in enumerate(teams):
            for k in keys:
                r = results[k]
                w.writerow([t, az.SHORT[t], "東" if east_mask[i] else "西",
                            int(wins_now[i]), k,
                            round(float(r["exp_final"][i]), 2),
                            float(r["p05"][i]), float(r["p95"][i]),
                            round(float(r["champ_prob"][i]), 4),
                            round(float(r["playoff_prob"][i]), 4)])
    print("\nforecast.json / forecast.csv written")


if __name__ == "__main__":
    main()
