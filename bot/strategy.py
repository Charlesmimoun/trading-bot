"""
Les deux stratégies du projet. Chacune transforme des prix de fin de mois en
poids cibles (la part du portefeuille à mettre dans chaque ETF).

v2 « thématique » (stratégie principale)
    Mes convictions de long terme : la tech et la robotique, l'écologie et les
    ressources rares (eau, énergie propre), et le Japon. Je choisis les thèmes ;
    le bot décide chaque mois, dans chaque thème :
      1. quel ETF est le plus fort (meilleur rendement sur 12 mois) ;
      2. si ce meilleur ETF fait mieux que les bons du Trésor sur 12 mois.
         Si oui, la poche lui est attribuée. Sinon, la poche passe en bons du
         Trésor : on n'achète pas un thème qui baisse, même si on y croit.
    C'est le « momentum double » (relatif + absolu) décrit par Gary Antonacci,
    *Dual Momentum Investing* (2014), appliqué à des poches thématiques.

v1 « tendance » (point de comparaison)
    On garde chacun des 4 ETF (actions US, actions internationales, obligations,
    or) seulement si son prix est au-dessus de sa moyenne des 10 derniers mois.
    Mebane Faber, « A Quantitative Approach to Tactical Asset Allocation », 2007.

Aucune des deux n'utilise d'information future : la décision prise à la clôture
du mois t ne dépend que des prix connus à cette date.
"""
import pandas as pd


# ---------------------------------------------------------------------------
# v2 : momentum double par poche thématique
# ---------------------------------------------------------------------------
def momentum(prices: pd.DataFrame, lookback: int) -> pd.DataFrame:
    """Rendement sur les `lookback` derniers mois (NaN si l'historique est trop court)."""
    return prices / prices.shift(lookback) - 1


def thematic_weights(prices, pockets, cash_etf, lookback=12) -> pd.DataFrame:
    """Poids cibles mois par mois pour la stratégie thématique."""
    mom = momentum(prices, lookback)
    cash_mom = mom[cash_etf].fillna(0.0)  # avant l'existence de BIL : seuil de 0 %
    weights = pd.DataFrame(0.0, index=prices.index, columns=prices.columns)
    total = sum(p["weight"] for p in pockets.values())  # les poids sont ramenés à 100 %

    for pocket in pockets.values():
        pocket_weight = pocket["weight"] / total
        etfs = list(pocket["etfs"])
        pocket_mom = mom[etfs]
        # Garde-fou optionnel plus rapide : le titre choisi doit aussi être
        # au-dessus de sa moyenne des `exit_sma` derniers mois.
        n = pocket.get("exit_sma")
        above = prices[etfs] > prices[etfs].rolling(n).mean() if n else None
        for date in prices.index:
            scores = pocket_mom.loc[date].dropna()  # un ETF trop récent n'est pas candidat
            if scores.empty:
                # Pas encore assez d'historique. Poche « récente » (ex. Bitcoin,
                # dont l'ETF date de 2024) : en bons du Trésor en attendant.
                # Sinon la poche reste vide (le backtest commence plus tard).
                if pocket.get("cash_if_empty"):
                    weights.loc[date, cash_etf] += pocket_weight
                continue
            # On garde les `top` meilleurs candidats (1 par défaut), à parts égales.
            top = scores.sort_values(ascending=False).head(pocket.get("top", 1))
            share = pocket_weight / len(top)
            for sym, score in top.items():
                fast_ok = True if above is None else bool(above.loc[date, sym])
                if score > cash_mom.loc[date] and fast_ok:
                    weights.loc[date, sym] += share
                else:
                    weights.loc[date, cash_etf] += share
    return weights


def passive_thematic_weights(prices, pockets, cash_etf="BIL") -> pd.DataFrame:
    """Référence : les mêmes thèmes, mais sans aucune règle.

    Chaque poche est répartie à parts égales entre ses ETF disponibles, et le
    portefeuille est rééquilibré chaque mois. Comparer la stratégie à ce
    portefeuille mesure ce qu'apportent vraiment les règles du bot.
    """
    weights = pd.DataFrame(0.0, index=prices.index, columns=prices.columns)
    total = sum(p["weight"] for p in pockets.values())
    for pocket in pockets.values():
        etfs = list(pocket["etfs"])
        available = prices[etfs].notna()
        n = available.sum(axis=1).replace(0, float("nan"))
        weights[etfs] += available.astype(float).div(n, axis=0).fillna(0.0) * pocket["weight"] / total
        if pocket.get("cash_if_empty"):
            weights[cash_etf] += (available.sum(axis=1) == 0).astype(float) * pocket["weight"] / total
    return weights


# ---------------------------------------------------------------------------
# v1 : filtre de tendance 10 mois
# ---------------------------------------------------------------------------
def trend_signals(monthly_prices: pd.DataFrame, sma_months: int) -> pd.DataFrame:
    """True si le prix de fin de mois est au-dessus de sa moyenne mobile."""
    sma = monthly_prices.rolling(sma_months).mean()
    signals = monthly_prices > sma
    signals[sma.isna()] = False
    return signals


def target_weights(signals: pd.DataFrame) -> pd.DataFrame:
    """v1 : 1/N par actif en tendance haussière, le reste en cash."""
    return signals.astype(float) / signals.shape[1]


# ---------------------------------------------------------------------------
# Point d'entrée utilisé par le bot
# ---------------------------------------------------------------------------
def strategy_weights(prices, cfg) -> pd.DataFrame:
    """Poids cibles de la stratégie choisie dans config.STRATEGY."""
    if cfg.STRATEGY == "thematique":
        return thematic_weights(prices, cfg.POCKETS, cfg.CASH_ETF, cfg.LOOKBACK_MONTHS)
    return target_weights(trend_signals(prices, cfg.SMA_MONTHS))


def latest_target_weights(prices, cfg, bets=None) -> pd.Series:
    """Poids cibles du mois pour le bot : la stratégie + la poche « paris ».

    La stratégie reçoit (1 - poids des paris) ; chaque pari reçoit une part
    égale du reste. La poche paris n'existe que pour la stratégie thématique.
    """
    core = strategy_weights(prices, cfg).iloc[-1]
    if cfg.STRATEGY != "thematique":
        return core
    sat = cfg.SATELLITE
    weights = core * (1 - sat["weight"])
    # `bets` : les paris encore actifs (un pari vendu par sa règle de sortie n'y est plus).
    bets = list(sat["positions"]) if bets is None else list(bets)
    for sym in bets:
        weights[sym] = weights.get(sym, 0.0) + sat["weight"] / len(bets)
    if not bets:
        weights[cfg.CASH_ETF] += sat["weight"]
    return weights
