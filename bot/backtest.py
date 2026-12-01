"""
Moteur de backtest mensuel et calcul des indicateurs de performance.

Chronologie d'un mois (aucune information du futur n'est utilisée) :
  1. À la clôture du mois t, on calcule les signaux avec les prix connus à t.
  2. On rééquilibre le portefeuille vers les poids cibles, en payant des frais
     proportionnels au montant échangé.
  3. On encaisse le rendement des actifs pendant le mois t+1.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class BacktestResult:
    equity: pd.Series      # valeur du portefeuille à chaque fin de mois
    returns: pd.Series     # rendement mensuel net de frais
    weights: pd.DataFrame  # poids détenus pendant le mois suivant
    turnover: pd.Series    # part du portefeuille échangée à chaque rééquilibrage


def run_backtest(prices, weights, cost_bps=10, cash_rate_annual=0.0, initial_capital=100_000):
    """Simule la stratégie mois par mois.

    prices  : prix de fin de mois (date x actif)
    weights : poids cibles décidés à chaque fin de mois (même forme que prices)
    """
    asset_returns = prices.pct_change(fill_method=None)
    cash_monthly = (1 + cash_rate_annual) ** (1 / 12) - 1
    cost_rate = cost_bps / 10_000

    dates = prices.index
    held = pd.Series(0.0, index=prices.columns)  # poids réellement détenus
    equity = [initial_capital]
    rets, turnovers, held_hist = [], [], []

    for i in range(len(dates) - 1):
        target = weights.iloc[i].fillna(0.0)
        # Rééquilibrage : on paie des frais sur tout ce qui change.
        turnover = (target - held).abs().sum()
        cost = turnover * cost_rate
        # Rendement du mois suivant avec les nouveaux poids.
        r_next = asset_returns.iloc[i + 1].fillna(0.0)
        cash_weight = 1.0 - target.sum()
        gross = (target * r_next).sum() + cash_weight * cash_monthly
        net = (1 - cost) * (1 + gross) - 1
        equity.append(equity[-1] * (1 + net))
        rets.append(net)
        turnovers.append(turnover)
        held_hist.append(target)
        # Les poids dérivent avec les prix pendant le mois.
        grown = target * (1 + r_next)
        total = grown.sum() + cash_weight * (1 + cash_monthly)
        held = grown / total if total > 0 else grown

    idx = dates[1:]
    return BacktestResult(
        equity=pd.Series(equity, index=dates),
        returns=pd.Series(rets, index=idx),
        weights=pd.DataFrame(held_hist, index=dates[:-1]),
        turnover=pd.Series(turnovers, index=dates[:-1]),
    )


def buy_and_hold(prices, symbol, initial_capital=100_000):
    """Référence : tout acheter au départ et ne plus rien faire."""
    p = prices[symbol]
    equity = initial_capital * p / p.iloc[0]
    return BacktestResult(
        equity=equity,
        returns=equity.pct_change().dropna(),
        weights=pd.DataFrame({symbol: 1.0}, index=prices.index),
        turnover=pd.Series(0.0, index=prices.index),
    )


def drawdown(equity: pd.Series) -> pd.Series:
    """Perte en % depuis le plus haut historique atteint jusque-là."""
    return equity / equity.cummax() - 1


def performance_stats(result: BacktestResult, rf_annual=0.0) -> dict:
    """Indicateurs standards utilisés par les gérants de fonds."""
    r = result.returns
    years = len(r) / 12
    eq = result.equity
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
    vol = r.std() * np.sqrt(12)
    rf_monthly = (1 + rf_annual) ** (1 / 12) - 1
    excess = r - rf_monthly
    sharpe = excess.mean() / r.std() * np.sqrt(12) if r.std() > 0 else np.nan
    downside = r[r < 0].std() * np.sqrt(12)
    sortino = (excess.mean() * 12) / downside if downside > 0 else np.nan
    mdd = drawdown(eq).min()
    yearly = (1 + r).groupby(r.index.year).prod() - 1
    return {
        "Rendement annualisé (CAGR)": cagr,
        "Volatilité annualisée": vol,
        "Ratio de Sharpe": sharpe,
        "Ratio de Sortino": sortino,
        "Perte maximale (max drawdown)": mdd,
        "Ratio de Calmar (CAGR / |MDD|)": cagr / abs(mdd) if mdd < 0 else np.nan,
        "Pire année": yearly.min(),
        "Meilleure année": yearly.max(),
        "Mois positifs": (r > 0).mean(),
        "Rotation annuelle (turnover)": result.turnover.sum() / years,
        "Capital final": eq.iloc[-1],
    }
