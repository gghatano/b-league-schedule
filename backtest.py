#!/usr/bin/env python3
"""B.LEAGUE PREMIER 2026-27: 手法のバックテスト（勝敗予想の当たり具合）

「どの手法が一番当たるか」を、未来の情報を一切使わずに検証する。

評価デザイン:
  A. ホールドアウト: 実施済み試合を時系列順に並べ、前半8割で学習、
     後半2割で評価。各手法とも学習期間の推定値で固定して予測する
     （動的手法 Elo/DWL も、評価期間中は更新しない「固定」版）。
  B. 逐次評価（ローリング）: 各試合を「直前までの全試合」で予測する。
     静的手法（BT/点差）は再推定コストを避けるためカットオフを
     段階的に進める（学習試合数を 100, 120, ... と増やし、その区間の
     試合を直前カットオフの推定値で予測）。動的手法（Elo/DWL）と
     素の勝率は試合ごとに逐次更新する。
     序盤は推定が不安定なため、最初の100試合は評価対象から外す。
  C. 参考: ホールドアウト評価期間について、動的手法だけ評価期間中も
     逐次更新した場合（Elo/DWL/素の勝率）。

手法（勝率モデルは forecast.py と同一）:
  - bt:     sigmoid(beta_home - beta_away + h)            [手法2]
  - margin: Phi((mu_home - mu_away + h_pts) / sigma)     [手法3]
  - elo:    1 / (1 + 10^(-(R_home + H - R_away)/400))    [手法7]
  - dwl:    sigmoid(a * (s_home - s_away) + c)           [手法6]
            変換係数 a, c は学習期間の「試合直前スコア差」から推定
  - winpct: sigmoid(a * (勝率_home - 勝率_away) + c)     [手法1・参考]
            変換係数は学習期間の「試合直前までの累積勝率差」から推定
  - home:   ホームチームが常に勝つと予測（確率 = 学習期間のホーム勝率）
  - coin:   コインフリップ（確率0.5）

リーク防止:
  - 学習は評価対象試合より前の試合のみ。同一日の試合は「その日の
    開始時点」の情報で予測する（同日内の結果は使わない）。
    静的手法の学習集合も日付単位で切る。
  - DWL/勝率の変換係数も学習期間内のみで推定する。
  - Elo のホーム補正 H は BT の h から換算する慣行だが、バックテスト
    では学習期間の BT 推定から換算し、未来の h を使わない。

指標: 正解率 (accuracy)、log loss、Brier score、較正表
      (予測確率帯ごとの実際のホーム勝率)。

入力: games.csv
出力: backtest.json / backtest.csv
"""
import csv
import json
import math
import os
from collections import defaultdict

import numpy as np
from scipy.stats import norm

import analyze as az
import forecast as fc

HERE = os.path.dirname(os.path.abspath(__file__))
EPS = 1e-9

METHODS = [
    ("bt", "Bradley-Terry"),
    ("margin", "得失点差モデル"),
    ("elo", "Elo"),
    ("dwl", "Dynamic win-lose"),
    ("winpct", "素の勝率（参考）"),
    ("home", "ホーム常勝（基準）"),
    ("coin", "コインフリップ（基準）"),
]


def sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


def metrics(probs, ys):
    p = np.clip(np.array(probs, dtype=float), EPS, 1 - EPS)
    y = np.array(ys, dtype=float)
    return dict(
        n=int(len(y)),
        accuracy=float(np.mean((p >= 0.5) == (y >= 0.5))),
        log_loss=float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
        brier=float(np.mean((p - y) ** 2)),
    )


def calibration(probs, ys, bins=(0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 1.0)):
    p = np.array(probs, dtype=float)
    y = np.array(ys, dtype=float)
    out = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p >= lo) & (p < hi if hi < 1.0 else p <= hi)
        if m.sum() == 0:
            continue
        out.append(dict(lo=lo, hi=hi, n=int(m.sum()),
                        pred_mean=float(p[m].mean()),
                        actual=float(y[m].mean())))
    return out


class StaticModel:
    """学習期間の試合から全手法の「固定」パラメータを推定する。"""

    def __init__(self, teams, train):
        self.teams = teams
        self.idx = {t: i for i, t in enumerate(teams)}
        self.beta, self.h = az.fit_bt(teams, train, lam=0.25)
        self.mu, self.h_pts, self.sigma = az.fit_margin(teams, train)
        self.elo_home = self.h * 400.0 / math.log(10)
        self.elo, _ = az.elo_ratings(teams, train, 20.0, self.elo_home)
        self.dwl, _ = az.dynamic_winlose(teams, train, 0.3, 0.02)
        dx, dy = fc.dwl_pregame_diffs(teams, train)
        self.dwl_a, self.dwl_c = fc.fit_logistic_1d(dx, dy)
        wx, wy = fc.winpct_pregame_diffs(teams, train)
        self.wp_a, self.wp_c = fc.fit_logistic_1d(wx, wy)
        W = defaultdict(int)
        G = defaultdict(int)
        home_wins = 0
        for _, h, a, hs, as_ in train:
            W[h if hs > as_ else a] += 1
            G[h] += 1
            G[a] += 1
            home_wins += 1 if hs > as_ else 0
        self.winpct = {t: (W[t] / G[t] if G[t] else 0.5) for t in teams}
        self.home_win_rate = home_wins / len(train)

    def predict(self, home, away):
        i, j = self.idx[home], self.idx[away]
        return {
            "bt": sigmoid(self.beta[i] - self.beta[j] + self.h),
            "margin": float(norm.cdf((self.mu[i] - self.mu[j] + self.h_pts)
                                     / self.sigma)),
            "elo": 1.0 / (1.0 + 10.0 ** (-(self.elo[home] + self.elo_home
                                           - self.elo[away]) / 400.0)),
            "dwl": sigmoid(self.dwl_a * (self.dwl[home] - self.dwl[away])
                           + self.dwl_c),
            "winpct": sigmoid(self.wp_a * (self.winpct[home]
                                           - self.winpct[away]) + self.wp_c),
            "home": self.home_win_rate,
            "coin": 0.5,
        }


class DynamicState:
    """Elo / DWL / 素の勝率を逐次更新する状態。

    同一日の試合はその日の開始時点の状態で予測し、全試合後に更新する
    （同日内のリーク防止）。変換係数と Elo ホーム補正は初期学習期間で
    推定して固定する。
    """

    def __init__(self, teams, train):
        base = StaticModel(teams, train)
        self.teams = teams
        self.elo = dict(base.elo)
        self.elo_home = base.elo_home
        self.dwl_a, self.dwl_c = base.dwl_a, base.dwl_c
        self.wp_a, self.wp_c = base.wp_a, base.wp_c
        self.home_win_rate = base.home_win_rate
        # DWL の w/l を学習期間の再生で復元
        self.w = {t: 0.0 for t in teams}
        self.l = {t: 0.0 for t in teams}
        self.last_t = None
        for g in sorted(train, key=lambda g: g[0]):
            self._apply_dwl(g)
        self.W = defaultdict(int)
        self.G = defaultdict(int)
        for _, h, a, hs, as_ in train:
            self.W[h if hs > as_ else a] += 1
            self.G[h] += 1
            self.G[a] += 1

    def _decay_to(self, d):
        t = az._ordinal(d)
        if self.last_t is not None and t > self.last_t:
            decay = math.exp(-0.02 * (t - self.last_t))
            for tm in self.teams:
                self.w[tm] *= decay
                self.l[tm] *= decay
        self.last_t = t

    def _apply_dwl(self, g):
        d, home, away, hs, as_ = g
        self._decay_to(d)
        winner, loser = (home, away) if hs > as_ else (away, home)
        w_loser, l_winner = self.w[loser], self.l[winner]
        self.w[winner] += 1.0 + 0.3 * w_loser
        self.l[loser] += 1.0 + 0.3 * l_winner

    def predict(self, home, away):
        s_home = self.w[home] - self.l[home]
        s_away = self.w[away] - self.l[away]
        wp_home = self.W[home] / self.G[home] if self.G[home] else 0.5
        wp_away = self.W[away] / self.G[away] if self.G[away] else 0.5
        return {
            "elo": 1.0 / (1.0 + 10.0 ** (-(self.elo[home] + self.elo_home
                                           - self.elo[away]) / 400.0)),
            "dwl": sigmoid(self.dwl_a * (s_home - s_away) + self.dwl_c),
            "winpct": sigmoid(self.wp_a * (wp_home - wp_away) + self.wp_c),
            "home": self.home_win_rate,
            "coin": 0.5,
        }

    def update_day(self, day_games):
        for g in day_games:
            d, home, away, hs, as_ = g
            e_home = 1.0 / (1.0 + 10.0 ** (-(self.elo[home] + self.elo_home
                                              - self.elo[away]) / 400.0))
            y = 1.0 if hs > as_ else 0.0
            self.elo[home] += 20.0 * (y - e_home)
            self.elo[away] += 20.0 * ((1.0 - y) - (1.0 - e_home))
            self._apply_dwl(g)
            self.W[home if hs > as_ else away] += 1
            self.G[home] += 1
            self.G[away] += 1


def by_day(games):
    days = []
    for g in sorted(games, key=lambda g: g[0]):
        if days and days[-1][0] == g[0]:
            days[-1][1].append(g)
        else:
            days.append((g[0], [g]))
    return days


def evaluate_fixed(teams, train, test):
    model = StaticModel(teams, train)
    probs = {k: [] for k, _ in METHODS}
    ys = []
    for _, home, away, hs, as_ in sorted(test, key=lambda g: g[0]):
        pred = model.predict(home, away)
        for k in probs:
            probs[k].append(pred[k])
        ys.append(1.0 if hs > as_ else 0.0)
    return probs, ys


def evaluate_dynamic(teams, train, test):
    """動的手法（elo/dwl/winpct）を評価期間中も逐次更新。"""
    state = DynamicState(teams, train)
    probs = {k: [] for k in ("elo", "dwl", "winpct")}
    ys = []
    for _, day_games in by_day(test):
        for _, home, away, hs, as_ in day_games:
            pred = state.predict(home, away)
            for k in probs:
                probs[k].append(pred[k])
            ys.append(1.0 if hs > as_ else 0.0)
        state.update_day(day_games)
    return probs, ys


def evaluate_rolling(teams, played, min_train=100, step=20):
    """逐次評価: min_train 試合目以降の各試合を直前までの情報で予測。

    静的手法はカットオフ（min_train, min_train+step, ...）ごとに再推定し、
    その区間の試合を予測。動的手法は min_train 試合を初期学習として
    以降を逐次更新。カットオフは日付境界に丸める（同一日を跨がない）。
    """
    games = sorted(played, key=lambda g: g[0])
    days = by_day(games)
    # 日付ごとの累積試合数
    cum = []
    total = 0
    for d, dg in days:
        total += len(dg)
        cum.append(total)
    # 評価開始日: 累積が min_train を初めて超えた次の日
    start_day = next(i for i, c in enumerate(cum) if c >= min_train)
    train0 = [g for _, dg in days[:start_day + 1] for g in dg]
    test_days = days[start_day + 1:]

    probs = {k: [] for k, _ in METHODS}
    ys = []
    # 動的手法の状態
    dyn = DynamicState(teams, train0)
    # 静的手法のカットオフ管理
    static_model = StaticModel(teams, train0)
    next_refit_at = len(train0) + step
    seen = len(train0)
    history = list(train0)
    for d, day_games in test_days:
        if seen >= next_refit_at:
            static_model = StaticModel(teams, history)
            next_refit_at = seen + step
        for _, home, away, hs, as_ in day_games:
            pred_s = static_model.predict(home, away)
            pred_d = dyn.predict(home, away)
            probs["bt"].append(pred_s["bt"])
            probs["margin"].append(pred_s["margin"])
            probs["elo"].append(pred_d["elo"])
            probs["dwl"].append(pred_d["dwl"])
            probs["winpct"].append(pred_d["winpct"])
            probs["home"].append(pred_s["home"])
            probs["coin"].append(0.5)
            ys.append(1.0 if hs > as_ else 0.0)
        dyn.update_day(day_games)
        history.extend(day_games)
        seen += len(day_games)
    return probs, ys, len(train0)


def summarize(probs, ys):
    return {k: dict(label=label, **metrics(probs[k], ys),
                    calibration=calibration(probs[k], ys))
            for k, label in METHODS if k in probs}


def main():
    played, _ = az.load()
    teams = sorted({g[1] for g in played} | {g[2] for g in played},
                   key=lambda t: (t not in az.EAST,
                                  az.EAST.index(t) if t in az.EAST else t))
    games = sorted(played, key=lambda g: g[0])
    days = by_day(games)
    n = len(games)
    print(f"played={n} days={len(days)} range={games[0][0]}..{games[-1][0]}")

    # --- A. ホールドアウト 8:2（日付境界で切る） ---
    cut_target = int(n * 0.8)
    cum = 0
    cut_day = None
    for i, (d, dg) in enumerate(days):
        cum += len(dg)
        if cum >= cut_target:
            cut_day = i
            break
    train = [g for _, dg in days[:cut_day + 1] for g in dg]
    test = [g for _, dg in days[cut_day + 1:] for g in dg]
    print(f"\n[A] ホールドアウト: 学習{len(train)}試合"
          f"（〜{days[cut_day][0]}） 評価{len(test)}試合"
          f"（{days[cut_day + 1][0]}〜{games[-1][0]}）")
    probs_a, ys_a = evaluate_fixed(teams, train, test)
    res_a = summarize(probs_a, ys_a)
    for k, label in METHODS:
        r = res_a[k]
        print(f"  {label:>18} 正解率{r['accuracy']*100:5.1f}% "
              f"logloss{r['log_loss']:.3f} Brier{r['brier']:.3f}")

    # --- C. ホールドアウト期間に動的手法を逐次更新 ---
    probs_c, ys_c = evaluate_dynamic(teams, train, test)
    res_c = {k: dict(label=dict(METHODS)[k], **metrics(probs_c[k], ys_c))
             for k in probs_c}
    print("\n[C] 同じ評価期間で動的手法を逐次更新した場合:")
    for k, r in res_c.items():
        print(f"  {r['label']:>18} 正解率{r['accuracy']*100:5.1f}% "
              f"logloss{r['log_loss']:.3f} Brier{r['brier']:.3f}")

    # --- B. 逐次評価（ローリング） ---
    probs_b, ys_b, n_train0 = evaluate_rolling(teams, played)
    res_b = summarize(probs_b, ys_b)
    print(f"\n[B] 逐次評価: 初期学習{n_train0}試合、評価{len(ys_b)}試合"
          f"（静的手法は20試合ごとに再推定、動的手法は逐次更新）")
    for k, label in METHODS:
        r = res_b[k]
        print(f"  {label:>18} 正解率{r['accuracy']*100:5.1f}% "
              f"logloss{r['log_loss']:.3f} Brier{r['brier']:.3f}")

    # 標準誤差の目安（正解率）
    for name, ys in (("A", ys_a), ("B", ys_b)):
        m = len(ys)
        print(f"  [{name}] 評価{m}試合: 正解率の標準誤差の目安 "
              f"±{100 * math.sqrt(0.25 / m):.1f}pt（p=0.5付近）")

    out = dict(
        meta=dict(
            played=n, cutoff=games[-1][0],
            holdout=dict(train_n=len(train), test_n=len(test),
                         train_until=days[cut_day][0],
                         test_from=days[cut_day + 1][0],
                         test_until=games[-1][0]),
            rolling=dict(initial_train_n=n_train0, test_n=len(ys_b),
                         refit_step=20),
            note="同一日の試合はその日の開始時点の情報で予測（同日リークなし）。"
                 "Aは全手法を学習期間で固定、Cは動的手法のみ評価期間中も逐次更新、"
                 "Bは静的手法を20試合ごとに再推定・動的手法を逐次更新。",
        ),
        holdout=res_a,
        holdout_dynamic=res_c,
        rolling=res_b,
    )
    with open(os.path.join(HERE, "backtest.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    with open(os.path.join(HERE, "backtest.csv"), "w", encoding="utf-8",
              newline="") as f:
        w = csv.writer(f)
        w.writerow(["design", "method", "label", "n", "accuracy",
                    "log_loss", "brier"])
        for design, res in (("holdout_fixed", res_a),
                            ("holdout_dynamic", res_c),
                            ("rolling", res_b)):
            for k, r in res.items():
                w.writerow([design, k, r["label"], r["n"],
                            round(r["accuracy"], 4),
                            round(r["log_loss"], 4),
                            round(r["brier"], 4)])
    print("\nbacktest.json / backtest.csv written")


if __name__ == "__main__":
    main()
