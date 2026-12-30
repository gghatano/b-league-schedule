#!/usr/bin/env python3
"""過去シーズン（2025-26 / 2024-25）の同じ分析。

得失点差モデルで地力 μ を推定し、最終順位（勝率）と推定順位の違い、
勝ち星の分解（地力分／日程分／運分）を出す。あわせて、シーズン中盤
（今季の消化率 344/780 ≒ 44% 時点）でも同じ計算をし、日程の偏りが
シーズン終了までにどれだけ均されるかを見る。

入力: games_2025-26.csv / games_2024-25.csv（公式 bleague.jp 出典、
      公式最終順位表と完全一致を検証済み。past_seasons_memo.md 参照）
出力: past_seasons.json
"""
import csv
import json
import os

import numpy as np
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))

SHORT_EXTRA = {
    "ファイティングイーグルス名古屋": "FE名古屋",
    "越谷アルファーズ": "越谷",
}
# analyze.py の SHORT を再利用
from analyze import SHORT  # noqa: E402
SHORT = {**SHORT, **SHORT_EXTRA}

SEASONS = [
    ("2025-26", "games_2025-26.csv", "26チーム・東西2地区"),
    ("2024-25", "games_2024-25.csv", "24チーム・東中西3地区"),
]


def fit_margin(teams, played, lam=0.02):
    idx = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    X = np.zeros((len(played), n + 1))
    m = np.zeros(len(played))
    for k, g in enumerate(played):
        X[k, idx[g[1]]] = 1
        X[k, idx[g[2]]] = -1
        X[k, n] = 1
        m[k] = g[3] - g[4]
    keep = np.array([not (g[3] == 20 and g[4] == 0) for g in played])
    X, m = X[keep], m[keep]
    P = np.eye(n + 1) * lam
    P[n, n] = 0.0
    coef = np.linalg.solve(X.T @ X + P, X.T @ m)
    sigma = float(np.std(m - X @ coef))
    mu = coef[:n] - np.mean(coef[:n])
    return mu, float(coef[n]), sigma


def analyze(played):
    teams = sorted({g[1] for g in played} | {g[2] for g in played})
    idx = {t: i for i, t in enumerate(teams)}
    mu, h, sigma = fit_margin(teams, played)
    wins = {t: 0 for t in teams}
    games = {t: 0 for t in teams}
    exp_wins = {t: 0.0 for t in teams}
    for _, home, away, hs, as_ in played:
        games[home] += 1
        games[away] += 1
        wins[home if hs > as_ else away] += 1
        p = float(norm.cdf((mu[idx[home]] - mu[idx[away]] + h) / sigma))
        exp_wins[home] += p
        exp_wins[away] += 1 - p
    rows = []
    for t in teams:
        base = games[t] * 0.5 * (
            float(norm.cdf((mu[idx[t]] + h) / sigma))
            + float(norm.cdf((mu[idx[t]] - h) / sigma)))
        rows.append({
            "team": t, "short": SHORT.get(t, t),
            "games": games[t], "wins": wins[t],
            "losses": games[t] - wins[t],
            "winpct": wins[t] / games[t],
            "mu": float(mu[idx[t]]),
            "base_wins": base,
            "sched_wins": exp_wins[t] - base,
            "luck_wins": wins[t] - exp_wins[t],
        })
    for key, rank_key in (("winpct", "winpct_rank"), ("mu", "mu_rank")):
        for i, r in enumerate(sorted(rows, key=lambda x: -x[key]), 1):
            r[rank_key] = i
    return {"home_pts": h, "sigma": sigma, "teams": rows}


def main():
    out = {"seasons": []}
    for label, fname, note in SEASONS:
        rows = list(csv.DictReader(open(os.path.join(HERE, fname),
                                        encoding="utf-8")))
        played = [(r["date"], r["home"], r["away"],
                   int(r["home_score"]), int(r["away_score"]))
                  for r in rows if r["home_score"] not in ("", None)]
        played.sort()
        full = analyze(played)
        # 中盤スナップショット: 今季の消化率 344/780 ≒ 44% 時点
        cut = round(len(played) * 344 / 780)
        mid = analyze(played[:cut])
        out["seasons"].append({
            "label": label, "note": note, "games": len(played),
            "mid_games": cut, "mid_cutoff": played[cut - 1][0],
            "full": full, "mid": mid,
        })
        print(label, len(played), "games; mid cut", cut, played[cut - 1][0])
        for name, res in (("full", full), ("mid", mid)):
            sw = [abs(r["sched_wins"]) for r in res["teams"]]
            print(f"  {name}: |日程分| 平均 {np.mean(sw):.2f}勝 最大 {max(sw):.2f}勝"
                  f" / ホーム補正 {res['home_pts']:.2f}点 sigma {res['sigma']:.1f}")
        top = sorted(full["teams"], key=lambda r: r["mu_rank"])[:5]
        print("  推定上位:", [(r["short"], r["winpct_rank"], r["mu_rank"])
                              for r in top])
        big = sorted(full["teams"],
                     key=lambda r: -abs(r["winpct_rank"] - r["mu_rank"]))[:5]
        print("  順位乖離:", [(r["short"], r["winpct_rank"], r["mu_rank"],
                               round(r["sched_wins"], 2)) for r in big])
    json.dump(out, open(os.path.join(HERE, "past_seasons.json"), "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)
    print("past_seasons.json written")


if __name__ == "__main__":
    main()
