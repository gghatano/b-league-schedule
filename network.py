#!/usr/bin/env python3
"""B.LEAGUE PREMIER 2026-27: 勝敗ネットワーク分析

チームをノード、試合結果を有向エッジとするネットワークを作り、
中心性・コミュニティ・三つ巴（循環）・対戦カードの偏りを調べる。

エッジの向きの定義:
  勝敗エッジは「敗者 → 勝者」とする（prestige / PageRank の慣行に合わせ、
  「強い相手に負けた」ことが勝者への投票になる向き）。
  重みは勝利数。対戦カードの偏りを見る無向ネットワークでは
  重み = 対戦回数とする。

分析:
  1. 中心性: prestige（PageRank型、dynrank の static prestige と同定義を
     目指す。遷移は敗者→勝者、重みは勝利数、ダンピング0.85）、
     勝ち越し次数（勝ち相手の種類数 − 負け相手の種類数）、
     媒介中心性（無向・対戦回数を距離の逆数として）。
     地力 β（Bradley-Terry）・勝率との Spearman 相関。
  2. コミュニティ検出: 無向・対戦回数重みで Louvain 法（自前実装、
     乱数シード固定・複数回試行して最良のモジュラリティ）。
     地区（東/西）との一致度（調整ランド指数 ARI）と比較。
     勝敗の向きを使ったコミュニティも参考に試す。
  3. 三つ巴: 3チームの組について、勝ち越し関係（対戦成績で勝ち越して
     いる側へ向き）で循環 A>B>C>A になる割合。BT の地力順序で
     予測される循環率（シミュレーション）と比較し、相性の存在を検討。
     あわせて「地力順序と対戦成績の向きが食い違うペア」の割合。
  4. 対戦カードの偏り: 対戦回数の分布、未対戦ペア、地区内/地区間の
     平均対戦回数。

入力: games.csv / results.json（β・勝率）
出力: network.json / network.csv
外部依存: numpy のみ（networkx は使わず自前実装）。
"""
import csv
import itertools
import json
import math
import os
import random
from collections import defaultdict

import numpy as np

import analyze as az

HERE = os.path.dirname(os.path.abspath(__file__))


def prestige(teams, wins, damping=0.85, iters=1000, tol=1e-12):
    """PageRank型 prestige。エッジは敗者→勝者、重みは勝利数。

    各チームの prestige は「自分に負けた相手の prestige」の重み付き和に
    比例する（強い相手を倒すほど上がる）。dynrank の static prestige
    （Park & Newman / Motegi & Masuda の prestige score の静的版）と
    同じ考え方で、ダンピング項で一様分布へ戻す。
    """
    n = len(teams)
    idx = {t: i for i, t in enumerate(teams)}
    # M[i][j] = j が i に負けた回数 / j の総敗北数（j から i への遷移確率）
    M = np.zeros((n, n))
    for (winner, loser), c in wins.items():
        M[idx[winner], idx[loser]] += c
    col = M.sum(axis=0)
    for j in range(n):
        if col[j] > 0:
            M[:, j] /= col[j]
        else:
            M[:, j] = 1.0 / n
    p = np.full(n, 1.0 / n)
    for _ in range(iters):
        p_new = (1 - damping) / n + damping * (M @ p)
        if np.max(np.abs(p_new - p)) < tol:
            p = p_new
            break
        p = p_new
    return p


def betweenness(teams, meetings):
    """媒介中心性（無向）。辺の距離 = 1/対戦回数。Brandes法。"""
    n = len(teams)
    idx = {t: i for i, t in enumerate(teams)}
    adj = [[] for _ in range(n)]
    for (a, b), c in meetings.items():
        i, j = idx[a], idx[b]
        adj[i].append((j, 1.0 / c))
        adj[j].append((i, 1.0 / c))
    import heapq
    cb = np.zeros(n)
    for s in range(n):
        dist = [math.inf] * n
        dist[s] = 0.0
        sigma = np.zeros(n)
        sigma[s] = 1.0
        pred = [[] for _ in range(n)]
        order = []
        pq = [(0.0, s)]
        seen = [False] * n
        while pq:
            d, v = heapq.heappop(pq)
            if seen[v]:
                continue
            seen[v] = True
            order.append(v)
            for w, wt in adj[v]:
                nd = d + wt
                if nd < dist[w] - 1e-12:
                    dist[w] = nd
                    sigma[w] = sigma[v]
                    pred[w] = [v]
                    heapq.heappush(pq, (nd, w))
                elif abs(nd - dist[w]) < 1e-12:
                    sigma[w] += sigma[v]
                    pred[w].append(v)
        delta = np.zeros(n)
        for v in reversed(order):
            for p_ in pred[v]:
                delta[p_] += (sigma[p_] / sigma[v]) * (1 + delta[v])
            if v != s:
                cb[v] += delta[v]
    return cb / 2.0  # 無向なので半分


def modularity(adj_w, comm):
    """無向重み付きモジュラリティ。adj_w は対称行列（対角0）。"""
    m2 = adj_w.sum()
    if m2 == 0:
        return 0.0
    k = adj_w.sum(axis=1)
    q = 0.0
    n = len(comm)
    for i in range(n):
        for j in range(n):
            if comm[i] == comm[j]:
                q += adj_w[i, j] - k[i] * k[j] / m2
    return q / m2


def louvain(adj_w, seed=0, restarts=20):
    """Louvain法の簡易実装（局所移動のみ、集約なしで十分な規模）。
    乱数でノード順を変えて複数回試し、最良のモジュラリティを返す。"""
    n = adj_w.shape[0]
    m2 = adj_w.sum()
    k = adj_w.sum(axis=1)
    best = None
    for r in range(restarts):
        rng = random.Random(seed + r)
        comm = list(range(n))
        improved = True
        while improved:
            improved = False
            order = list(range(n))
            rng.shuffle(order)
            for i in order:
                cur = comm[i]
                # 候補コミュニティ: 隣接ノードのコミュニティ
                cand = {comm[j] for j in range(n) if adj_w[i, j] > 0}
                cand.add(cur)
                best_c, best_gain = cur, 0.0
                # コミュニティの次数和
                tot = defaultdict(float)
                for j in range(n):
                    tot[comm[j]] += k[j]
                for c in cand:
                    if c == cur:
                        continue
                    # i を cur から c へ移すモジュラリティ変化（定数倍を除く）
                    w_in_c = sum(adj_w[i, j] for j in range(n)
                                 if comm[j] == c and j != i)
                    w_in_cur = sum(adj_w[i, j] for j in range(n)
                                   if comm[j] == cur and j != i)
                    gain = (w_in_c - w_in_cur
                            - k[i] * (tot[c] - (tot[cur] - k[i])) / m2)
                    if gain > best_gain + 1e-12:
                        best_gain, best_c = gain, c
                if best_c != cur:
                    comm[i] = best_c
                    improved = True
        # ラベルを 0.. に正規化
        remap = {}
        comm_norm = []
        for c in comm:
            if c not in remap:
                remap[c] = len(remap)
            comm_norm.append(remap[c])
        q = modularity(adj_w, comm_norm)
        if best is None or q > best[0]:
            best = (q, comm_norm)
    return best


def adjusted_rand(labels_a, labels_b):
    n = len(labels_a)
    cont = defaultdict(int)
    ca = defaultdict(int)
    cb = defaultdict(int)
    for a, b in zip(labels_a, labels_b):
        cont[(a, b)] += 1
        ca[a] += 1
        cb[b] += 1
    comb2 = lambda x: x * (x - 1) / 2
    sum_comb = sum(comb2(v) for v in cont.values())
    comb_a = sum(comb2(v) for v in ca.values())
    comb_b = sum(comb2(v) for v in cb.values())
    total = comb2(n)
    expected = comb_a * comb_b / total if total else 0
    max_index = 0.5 * (comb_a + comb_b)
    if max_index == expected:
        return 1.0
    return (sum_comb - expected) / (max_index - expected)


def spearman(x, y):
    from scipy.stats import spearmanr
    return float(spearmanr(x, y).statistic)


def main():
    played, remaining = az.load()
    results = json.load(open(os.path.join(HERE, "results.json"),
                             encoding="utf-8"))
    teams = [r["team"] for r in results["teams"]]
    idx = {t: i for i, t in enumerate(teams)}
    beta = {r["team"]: r["beta"] for r in results["teams"]}
    winpct = {r["team"]: r["winpct"] for r in results["teams"]}
    h = results["meta"]["home_logit"]
    print(f"played={len(played)} teams={len(teams)}")

    wins = defaultdict(int)        # (winner, loser) -> 回数
    meetings = defaultdict(int)    # (a, b) a<b -> 対戦回数（実施済み）
    meetings_all = defaultdict(int)  # 残り含む全日程
    for _, home, away, hs, as_ in played:
        winner, loser = (home, away) if hs > as_ else (away, home)
        wins[(winner, loser)] += 1
        key = tuple(sorted((home, away)))
        meetings[key] += 1
        meetings_all[key] += 1
    for _, home, away in remaining:
        meetings_all[tuple(sorted((home, away)))] += 1

    # --- 1. 中心性 ---
    pres = prestige(teams, wins)
    betw = betweenness(teams, meetings)
    beat = {t: set() for t in teams}   # 勝ったことのある相手
    lost = {t: set() for t in teams}   # 負けたことのある相手
    for (winner, loser) in wins:
        beat[winner].add(loser)
        lost[loser].add(winner)
    net_degree = {t: len(beat[t]) - len(lost[t]) for t in teams}

    beta_arr = [beta[t] for t in teams]
    winpct_arr = [winpct[t] for t in teams]
    print("\n[中心性] Spearman相関")
    for name, arr in (("prestige", pres), ("媒介中心性", betw),
                      ("勝ち越し次数", [net_degree[t] for t in teams])):
        print(f"  {name}: vs β ρ={spearman(arr, beta_arr):.3f} / "
              f"vs 勝率 ρ={spearman(arr, winpct_arr):.3f}")
    pres_rank = {t: r + 1 for r, t in
                 enumerate(sorted(teams, key=lambda t: -pres[idx[t]]))}
    beta_rank = {r["team"]: r["beta_rank"] for r in results["teams"]}
    print("  prestige順位がβ順位より高い順:",
          [(az.SHORT[t], beta_rank[t] - pres_rank[t])
           for t in sorted(teams, key=lambda t: pres_rank[t] - beta_rank[t])[:5]])
    print("  prestige順位がβ順位より低い順:",
          [(az.SHORT[t], beta_rank[t] - pres_rank[t])
           for t in sorted(teams, key=lambda t: beta_rank[t] - pres_rank[t])[:5]])

    # --- 2. コミュニティ検出（対戦回数の無向ネットワーク） ---
    n = len(teams)
    adj = np.zeros((n, n))
    for (a, b), c in meetings.items():
        adj[idx[a], idx[b]] += c
        adj[idx[b], idx[a]] += c
    q, comm = louvain(adj)
    conf_labels = [0 if t in az.EAST else 1 for t in teams]
    q_conf = modularity(adj, conf_labels)
    ari = adjusted_rand(comm, conf_labels)
    print(f"\n[コミュニティ] Louvain: {len(set(comm))}コミュニティ "
          f"Q={q:.3f} / 地区分割 Q={q_conf:.3f} / ARI(地区との一致)={ari:.3f}")
    for c in sorted(set(comm)):
        members = [az.SHORT[t] for t in teams if comm[idx[t]] == c]
        print(f"  C{c}: {' '.join(members)}")

    # --- 3. 三つ巴（循環）と相性 ---
    # ペアごとの勝ち越し: wins差が正なら勝ち越し、0なら五分
    def pair_diff(a, b):
        return wins.get((a, b), 0) - wins.get((b, a), 0)

    triples = list(itertools.combinations(teams, 3))
    cyclic = 0
    decisive = 0
    cyclic_examples = []
    for a, b, c in triples:
        d_ab, d_bc, d_ca = pair_diff(a, b), pair_diff(b, c), pair_diff(c, a)
        if d_ab == 0 or d_bc == 0 or d_ca == 0:
            continue
        decisive += 1
        if (d_ab > 0 and d_bc > 0 and d_ca > 0) or \
           (d_ab < 0 and d_bc < 0 and d_ca < 0):
            cyclic += 1
            if len(cyclic_examples) < 8:
                cyclic_examples.append([az.SHORT[a], az.SHORT[b], az.SHORT[c]])
    print(f"\n[三つ巴] 全{len(triples)}組中、3ペアとも勝ち越しが決まった組 "
          f"{decisive}組、うち循環 {cyclic}組 ({cyclic/decisive*100:.1f}%)")
    print(f"  例: {cyclic_examples}")

    # BT地力で同じ対戦カードをシミュレーションした場合の循環率
    rng = np.random.default_rng(42)
    n_sim = 200
    sim_cyclic_rates = []
    for _ in range(n_sim):
        sim_wins = defaultdict(int)
        for _, home, away, hs, as_ in played:
            p = 1.0 / (1.0 + math.exp(-(beta[home] - beta[away] + h)))
            if rng.random() < p:
                sim_wins[(home, away)] += 1
            else:
                sim_wins[(away, home)] += 1
        cyc = dec = 0
        for a, b, c in triples:
            d1 = sim_wins.get((a, b), 0) - sim_wins.get((b, a), 0)
            d2 = sim_wins.get((b, c), 0) - sim_wins.get((c, b), 0)
            d3 = sim_wins.get((c, a), 0) - sim_wins.get((a, c), 0)
            if d1 == 0 or d2 == 0 or d3 == 0:
                continue
            dec += 1
            if (d1 > 0 and d2 > 0 and d3 > 0) or (d1 < 0 and d2 < 0 and d3 < 0):
                cyc += 1
        sim_cyclic_rates.append(cyc / dec if dec else 0)
    sim_mean = float(np.mean(sim_cyclic_rates))
    sim_sd = float(np.std(sim_cyclic_rates))
    print(f"  BT地力のみで生成した場合の循環率: {sim_mean*100:.1f}% "
          f"±{sim_sd*100:.1f}pt（{n_sim}回シミュレーション）")

    # 地力順序と対戦成績の向きの食い違い
    pairs = list(itertools.combinations(teams, 2))
    met_pairs = [p for p in pairs if meetings.get(tuple(sorted(p)), 0) > 0]
    decisive_pairs = [p for p in met_pairs if pair_diff(*p) != 0]
    upset_pairs = []
    for a, b in decisive_pairs:
        stronger, weaker = (a, b) if beta[a] > beta[b] else (b, a)
        if pair_diff(stronger, weaker) < 0:
            upset_pairs.append((az.SHORT[stronger], az.SHORT[weaker],
                                wins.get((weaker, stronger), 0),
                                wins.get((stronger, weaker), 0),
                                round(abs(beta[a] - beta[b]), 2)))
    print(f"[相性] 対戦済みペア{len(met_pairs)}/{len(pairs)}、"
          f"勝ち越しが決まったペア{len(decisive_pairs)}、"
          f"うち地力下位が勝ち越しているペア{len(upset_pairs)} "
          f"({len(upset_pairs)/len(decisive_pairs)*100:.1f}%)")
    print("  地力差が大きいのに下位が勝ち越し:",
          sorted(upset_pairs, key=lambda x: -x[4])[:8])

    # --- 4. 対戦カードの偏り ---
    counts = [meetings.get(tuple(sorted(p)), 0) for p in pairs]
    hist = defaultdict(int)
    for c in counts:
        hist[c] += 1
    unmet = [p for p in pairs if meetings.get(tuple(sorted(p)), 0) == 0]
    intra = [meetings.get(tuple(sorted(p)), 0) for p in pairs
             if (p[0] in az.EAST) == (p[1] in az.EAST)]
    inter = [meetings.get(tuple(sorted(p)), 0) for p in pairs
             if (p[0] in az.EAST) != (p[1] in az.EAST)]
    print(f"\n[対戦カード] 対戦回数の分布 {dict(sorted(hist.items()))}")
    print(f"  未対戦ペア {len(unmet)}組 / 地区内平均 {np.mean(intra):.2f}回 / "
          f"地区間平均 {np.mean(inter):.2f}回")
    print("  未対戦の例:",
          [(az.SHORT[a], az.SHORT[b]) for a, b in unmet[:10]])
    counts_all = [meetings_all.get(tuple(sorted(p)), 0) for p in pairs]
    hist_all = defaultdict(int)
    for c in counts_all:
        hist_all[c] += 1
    print(f"  全日程（残り含む）の対戦回数分布 {dict(sorted(hist_all.items()))}")

    # --- 可視化用データ: ノード座標は地力β順の円環配置を初期値に、
    #     簡易Fruchterman-Reingoldで整える（決定的） ---
    pos = np.array([[math.cos(2 * math.pi * i / n),
                     math.sin(2 * math.pi * i / n)] for i in range(n)],
                   dtype=float)
    # β順に並べ替えた初期配置（強い順に時計回り）
    order_beta = sorted(range(n), key=lambda i: -beta[teams[i]])
    init = np.zeros_like(pos)
    for rank, i in enumerate(order_beta):
        init[i] = [math.cos(2 * math.pi * rank / n),
                   math.sin(2 * math.pi * rank / n)]
    pos = init.copy()
    # 辺: 対戦回数を重みに（無向）
    edges = [(idx[a], idx[b], c) for (a, b), c in meetings.items()]
    rng2 = np.random.default_rng(7)
    pos += rng2.normal(0, 0.01, pos.shape)
    for it in range(600):
        temp = 0.08 * (1 - it / 600) + 0.002
        disp = np.zeros_like(pos)
        for i in range(n):
            diff = pos[i] - pos
            dist = np.linalg.norm(diff, axis=1) + 1e-9
            dist[i] = np.inf
            # 反発
            disp[i] += np.sum(diff / (dist ** 2)[:, None] * 0.02, axis=0)
        for i, j, c in edges:
            diff = pos[i] - pos[j]
            dist = np.linalg.norm(diff) + 1e-9
            # 引力: 対戦が多いほど強く、目標距離は短く
            f = (dist - 0.55) * 0.02 * min(c, 4)
            disp[i] -= diff / dist * f
            disp[j] += diff / dist * f
        step = np.linalg.norm(disp, axis=1, keepdims=True) + 1e-9
        pos += disp / step * np.minimum(step, temp)
        pos -= pos.mean(axis=0)
    scale = 0.92 / max(np.max(np.abs(pos)), 1e-9)
    pos *= scale

    nodes = []
    for t in teams:
        i = idx[t]
        nodes.append(dict(
            team=t, short=az.SHORT[t], conf="東" if t in az.EAST else "西",
            beta=beta[t], winpct=winpct[t],
            prestige=float(pres[i]), prestige_rank=pres_rank[t],
            betweenness=float(betw[i]),
            net_degree=net_degree[t],
            beat_n=len(beat[t]), lost_n=len(lost[t]),
            community=int(comm[i]),
            x=float(pos[i, 0]), y=float(pos[i, 1]),
        ))
    edge_list = []
    for (a, b), c in sorted(meetings.items()):
        edge_list.append(dict(
            a=az.SHORT[a], b=az.SHORT[b], meetings=c,
            a_wins=wins.get((a, b), 0), b_wins=wins.get((b, a), 0)))

    out = dict(
        meta=dict(played=len(played), cutoff=results["meta"]["cutoff"],
                  edge_definition="勝敗エッジは敗者→勝者（重み=勝利数）。"
                                  "対戦ネットワークは無向（重み=対戦回数）",
                  prestige_damping=0.85),
        centrality=dict(
            prestige_vs_beta=spearman(pres, beta_arr),
            prestige_vs_winpct=spearman(pres, winpct_arr),
            betweenness_vs_beta=spearman(betw, beta_arr),
            betweenness_vs_winpct=spearman(betw, winpct_arr),
            net_degree_vs_beta=spearman([net_degree[t] for t in teams],
                                        beta_arr),
            net_degree_vs_winpct=spearman([net_degree[t] for t in teams],
                                          winpct_arr),
        ),
        community=dict(
            n_communities=len(set(comm)), modularity=q,
            conf_modularity=q_conf, ari_vs_conf=ari,
            members={str(c): [az.SHORT[t] for t in teams
                              if comm[idx[t]] == c]
                     for c in sorted(set(comm))},
        ),
        cycles=dict(
            triples_total=len(triples), decisive=decisive, cyclic=cyclic,
            cyclic_rate=cyclic / decisive if decisive else 0,
            bt_sim_rate_mean=sim_mean, bt_sim_rate_sd=sim_sd,
            examples=cyclic_examples,
            met_pairs=len(met_pairs), total_pairs=len(pairs),
            decisive_pairs=len(decisive_pairs),
            upset_pairs=len(upset_pairs),
            upset_rate=len(upset_pairs) / len(decisive_pairs)
            if decisive_pairs else 0,
            upset_examples=sorted(upset_pairs, key=lambda x: -x[4])[:8],
        ),
        meetings=dict(
            histogram={str(k): v for k, v in sorted(hist.items())},
            histogram_all={str(k): v for k, v in sorted(hist_all.items())},
            unmet=len(unmet),
            unmet_examples=[[az.SHORT[a], az.SHORT[b]] for a, b in unmet[:12]],
            intra_mean=float(np.mean(intra)),
            inter_mean=float(np.mean(inter)),
        ),
        nodes=nodes,
        edges=edge_list,
    )
    with open(os.path.join(HERE, "network.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    with open(os.path.join(HERE, "network.csv"), "w", encoding="utf-8",
              newline="") as f:
        w = csv.DictWriter(f, fieldnames=[k for k in nodes[0]
                                          if k not in ("x", "y")])
        w.writeheader()
        for nd in nodes:
            w.writerow({k: v for k, v in nd.items() if k not in ("x", "y")})
    print("\nnetwork.json / network.csv written")


if __name__ == "__main__":
    main()
