"""
Lance le backtest complet et écrit les résultats dans results/.

    python run_backtest.py

Produit :
  results/summary.md         indicateurs, rendements annuels, robustesse, positions actuelles
  results/metrics.csv        les indicateurs principaux en CSV
  results/equity_curve.png   évolution de 100 000 $ (échelle log)
  results/drawdown.png       pertes depuis le dernier plus haut
  results/allocation.png     ce que le bot a détenu, mois par mois
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config
from bot.backtest import buy_and_hold, drawdown, performance_stats, run_backtest
from bot.data import load_local_prices
from bot.strategy import (momentum, passive_thematic_weights, target_weights,
                          thematic_weights, trend_signals)

RESULTS = Path(__file__).resolve().parent / "results"

BOT = "Bot thématique (avec actions)"
BOT_ETF = "Bot thématique (ETF seulement)"
PASSIVE = "Mêmes thèmes, sans règle"
SPY = "SPY acheté-conservé"
TREND = "Tendance 4 actifs (v1)"
BOT_V2 = "Ancienne version (v2, 50 % tech)"

# La v2 (nov. 2026), gardée pour mesurer ce que change la diversification.
POCKETS_V2 = {
    "Tech et robotique": {"weight": 0.50, "top": 2, "etfs": dict.fromkeys(["QQQ", "SMH", "ROBO"], "")},
    "Écologie et ressources": {"weight": 0.25, "top": 2,
                               "etfs": dict.fromkeys(["PHO", "ICLN", "WM", "RSG", "AWK", "XYL"], "")},
    "Japon": {"weight": 0.25, "etfs": dict.fromkeys(["EWJ", "DXJ"], "")},
}


def pockets_without_stocks(pockets):
    """Les mêmes poches, sans les actions individuelles (seulement des ETF)."""
    out = {}
    for name, p in pockets.items():
        etfs = {s: d for s, d in p["etfs"].items() if s not in config.SINGLE_STOCKS}
        out[name] = {**p, "etfs": etfs}
    return out


def all_weights(prices, lookback=None):
    """Poids cibles de chaque stratégie, sur tout l'historique."""
    lookback = lookback or config.LOOKBACK_MONTHS
    trend_cols = list(config.TREND_UNIVERSE)
    trend = target_weights(trend_signals(prices[trend_cols], config.SMA_MONTHS))
    return {
        BOT: thematic_weights(prices, config.POCKETS, config.CASH_ETF, lookback),
        BOT_ETF: thematic_weights(prices, pockets_without_stocks(config.POCKETS),
                                  config.CASH_ETF, lookback),
        BOT_V2: thematic_weights(prices, POCKETS_V2, config.CASH_ETF, lookback),
        PASSIVE: passive_thematic_weights(prices, config.POCKETS, config.CASH_ETF),
        TREND: trend.reindex(columns=prices.columns, fill_value=0.0),
    }


def first_full_date(weights):
    """Premier mois où toutes les poches sont investies (poids total = 100 %)."""
    full = weights.sum(axis=1) > 0.999
    return full[full].index[0]


def run_all(prices, start, cost_bps=None, lookback=None):
    cost_bps = config.COST_BPS if cost_bps is None else cost_bps
    p = prices.loc[start:]
    out = {}
    for name, w in all_weights(prices, lookback).items():
        out[name] = run_backtest(p, w.loc[start:], cost_bps=cost_bps,
                                 cash_rate_annual=config.CASH_RATE_ANNUAL,
                                 initial_capital=config.INITIAL_CAPITAL)
    out[SPY] = buy_and_hold(p, config.BENCHMARK, config.INITIAL_CAPITAL)
    order = [BOT, BOT_ETF, BOT_V2, PASSIVE, SPY, TREND]
    return {k: out[k] for k in order}


def period_stats(returns):
    """CAGR, Sharpe et perte maximale sur un sous-ensemble de mois."""
    eq = (1 + returns).cumprod()
    eq = pd.concat([pd.Series([1.0]), eq.reset_index(drop=True)])
    cagr = eq.iloc[-1] ** (12 / len(returns)) - 1
    sharpe = returns.mean() / returns.std() * np.sqrt(12)
    mdd = (eq / eq.cummax() - 1).min()
    return cagr, sharpe, mdd


def fmt(name, value):
    if name in ("Ratio de Sharpe", "Ratio de Sortino", "Ratio de Calmar (CAGR / |MDD|)"):
        return f"{value:.2f}"
    if name == "Capital final":
        return f"{value:,.0f} $".replace(",", " ")
    if name == "Rotation annuelle (turnover)":
        return f"{value:.0%}"
    return f"{value:.1%}"


def md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return lines


def make_charts(results):
    colors = {BOT: "#1f77b4", BOT_ETF: "#17becf", BOT_V2: "#9467bd", PASSIVE: "#ff7f0e", SPY: "#2ca02c", TREND: "#7f7f7f"}

    fig, ax = plt.subplots(figsize=(10, 5.5))
    for name, r in results.items():
        ax.plot(r.equity.index, r.equity, label=name, lw=2.2 if name == BOT else 1.4,
                color=colors[name])
    ax.set_yscale("log")
    capital = f"{config.INITIAL_CAPITAL:,}".replace(",", " ")
    ax.set_title(f"Évolution de {capital} $ (échelle logarithmique, net de frais)")
    ax.set_ylabel("Valeur du portefeuille ($)")
    ax.grid(alpha=0.3, which="both")
    ax.legend()
    fig.tight_layout()
    fig.savefig(RESULTS / "equity_curve.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4))
    for name, r in results.items():
        ax.plot(r.equity.index, drawdown(r.equity) * 100, label=name,
                lw=1.8 if name == BOT else 1.1, color=colors[name])
    ax.set_title("Perte depuis le dernier plus haut (drawdown)")
    ax.set_ylabel("%")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower left", fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "drawdown.png", dpi=150)
    plt.close(fig)

    w = results[BOT].weights * 100
    w = w.loc[:, w.sum() > 0]
    order = [s for p in config.POCKETS.values() for s in p["etfs"]] + [config.CASH_ETF]
    w = w[[s for s in order if s in w]]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    cmap = plt.get_cmap("tab20")
    ax.stackplot(w.index, [w[c] for c in w.columns], labels=list(w.columns),
                 colors=[cmap(i) for i in range(len(w.columns))], alpha=0.9, step="post")
    ax.set_ylim(0, 100)
    ax.set_title("Ce que le bot a détenu chaque mois (BIL = bons du Trésor, la position d'attente)")
    ax.set_ylabel("% du portefeuille")
    ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "allocation.png", dpi=150)
    plt.close(fig)


def main():
    RESULTS.mkdir(exist_ok=True)
    symbols = list(dict.fromkeys(config.thematic_symbols() + list(config.TREND_UNIVERSE)
                                 + [config.BENCHMARK]))
    prices = load_local_prices(symbols)

    # Toutes les stratégies démarrent le même mois : le premier où chaque poche
    # du bot a au moins un candidat avec 12 mois d'historique.
    start = first_full_date(all_weights(prices)[BOT])
    results = run_all(prices, start)
    bot = results[BOT]

    stats = pd.DataFrame({name: performance_stats(r) for name, r in results.items()})
    stats.to_csv(RESULTS / "metrics.csv")
    make_charts(results)

    # ---------- Rendements par année ----------
    yearly = pd.DataFrame({n: (1 + r.returns).groupby(r.returns.index.year).prod() - 1
                           for n, r in results.items()})

    # ---------- Quels titres le bot a-t-il choisis ? ----------
    held = (bot.weights > 0).mean()
    pocket_rows = []
    for pname, p in config.POCKETS.items():
        for s, desc in p["etfs"].items():
            pocket_rows.append([pname, s, desc, f"{held.get(s, 0):.0%}"])
    pocket_rows.append(["Attente", config.CASH_ETF, "Bons du Trésor 1-3 mois",
                        f"{held.get(config.CASH_ETF, 0):.0%}"])

    # ---------- Robustesse : fenêtre de momentum et niveau de frais ----------
    robust_rows = []
    lookbacks = (6, 9, 12)
    st = max(first_full_date(all_weights(prices, lb)[BOT]) for lb in lookbacks)
    for lb in lookbacks:
        for cost in (0, 10, 25):
            res = run_all(prices, st, cost_bps=cost, lookback=lb)
            for name in (BOT, BOT_ETF, BOT_V2):
                s = performance_stats(res[name])
                robust_rows.append([name, lb, cost, f"{s['Rendement annualisé (CAGR)']:.1%}",
                                    f"{s['Ratio de Sharpe']:.2f}",
                                    f"{s['Perte maximale (max drawdown)']:.1%}"])

    # ---------- Stabilité : les deux moitiés de la période ----------
    idx = bot.returns.index
    mid = idx[len(idx) // 2]
    halves = [(idx[0], idx[idx < mid][-1]), (mid, idx[-1])]
    half_rows = []
    for a, b in halves:
        for name in (BOT, BOT_V2, PASSIVE, SPY):
            cagr, sh, mdd = period_stats(results[name].returns.loc[a:b])
            half_rows.append([f"{a:%m/%Y} à {b:%m/%Y}", name, f"{cagr:.1%}", f"{sh:.2f}", f"{mdd:.1%}"])

    # ---------- Décision actuelle du bot ----------
    last_date = prices.index[-1]
    target = all_weights(prices)[BOT].iloc[-1]
    mom = momentum(prices, config.LOOKBACK_MONTHS).iloc[-1]
    current = []
    total = sum(p["weight"] for p in config.POCKETS.values())
    for pname, p in config.POCKETS.items():
        scores = ", ".join(f"{s} {mom[s]:+.0%}" for s in p["etfs"] if pd.notna(mom[s]))
        held_now = [f"{s} {target[s]:.1%}" for s in p["etfs"] if target[s] > 0]
        cash_share = p["weight"] / total - sum(target[s] for s in p["etfs"])
        if cash_share > 1e-9:
            held_now.append(f"{config.CASH_ETF} {cash_share:.1%}")
        choice = ", ".join(held_now)
        current.append([pname, f"{p['weight'] / total:.0%}", scores, choice])
    current.append(["BIL (seuil à battre)", "", f"{mom[config.CASH_ETF]:+.1%}", ""])

    # ---------- Rapport ----------
    period = f"{bot.equity.index[0]:%m/%Y} à {bot.equity.index[-1]:%m/%Y}"
    lines = [f"# Résultats du backtest ({period}, {len(bot.returns) / 12:.1f} ans)", "",
             f"Frais : {config.COST_BPS} bp par transaction. Sharpe calculé avec un taux sans "
             "risque de 0 %. Toutes les stratégies démarrent le même mois.", ""]
    lines += md_table(["Indicateur"] + list(stats.columns),
                      [[i] + [fmt(i, v) for v in row] for i, row in stats.iterrows()])
    lines += ["", "## Rendements par année", ""]
    lines += md_table(["Année"] + list(yearly.columns),
                      [[y] + [f"{v:.1%}" for v in row] for y, row in yearly.iterrows()])
    lines += ["", "## Part des mois où chaque titre a été détenu par le bot", ""]
    lines += md_table(["Poche", "Titre", "Description", "Mois détenus"], pocket_rows)
    lines += ["", f"## Robustesse (fenêtre de momentum × frais, depuis {st:%m/%Y})", ""]
    lines += md_table(["Version", "Fenêtre (mois)", "Frais (bp)", "CAGR", "Sharpe", "Max drawdown"],
                      robust_rows)
    lines += ["", "## Stabilité : première et deuxième moitié de la période", ""]
    lines += md_table(["Période", "Stratégie", "CAGR", "Sharpe", "Max drawdown"], half_rows)
    lines += ["", f"## Décision du bot au {last_date:%d/%m/%Y} (momentum 12 mois)", ""]
    lines += md_table(["Poche", "Poids", "Rendement 12 mois des candidats", "Choix"], current)
    (RESULTS / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n".join(lines))
    print(f"\nGraphiques et rapport écrits dans {RESULTS}/")


if __name__ == "__main__":
    main()
