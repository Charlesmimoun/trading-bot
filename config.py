"""
Paramètres du projet, regroupés à un seul endroit.

Changer une valeur ici change le backtest ET le bot de paper trading :
c'est ce qui garantit que le bot exécute exactement la stratégie testée.
"""

# Stratégie utilisée par le bot : "thematique" (v2, la mienne) ou "tendance" (v1, Faber).
STRATEGY = "thematique"

# ---------------------------------------------------------------------------
# v2 : stratégie thématique (mes convictions de long terme)
# ---------------------------------------------------------------------------
# v3 (déc. 2026) : six poches, pour ne plus dépendre de la tech.
# Les poids sont ceux du portefeuille final : ils totalisent 90 %, les 10 %
# restants vont à la poche « paris » ci-dessous. (Dans le backtest, sans les
# paris, ils sont ramenés à 100 % dans les mêmes proportions.)
# Dans chaque poche, le bot garde chaque mois les `top` candidats les plus
# forts (à parts égales), s'ils battent les bons du Trésor sur 12 mois.
# top = 2 : par prudence, jamais tout sur un seul titre.
# Ajouter un candidat = ajouter son symbole ici (et son fichier dans data/).
POCKETS = {
    "Tech et robotique": {
        "weight": 0.30,
        "top": 2,
        "etfs": {
            "QQQ": "Nasdaq 100 (grandes valeurs tech américaines)",
            "SMH": "Semi-conducteurs (les puces des voitures autonomes, de l'IA...)",
            "ROBO": "Robotique et automatisation (mondial)",
        },
    },
    "Défense": {
        "weight": 0.15,
        "top": 2,
        "etfs": {
            "ITA": "Aéronautique et défense américaines (Lockheed, RTX, General Dynamics...)",
            "ESLT": "Elbit Systems : premier groupe de défense israélien (action)",
            "EUAD": "Défense européenne (Rheinmetall, Thales, Safran...), depuis 2024",
        },
    },
    "Écologie et ressources": {
        "weight": 0.15,
        "top": 2,
        "etfs": {
            "PHO": "Eau : traitement, infrastructures, distribution",
            "ICLN": "Énergie propre (solaire, éolien, hydrogène)",
            # Les « répliques de Veolia » cotées aux États-Unis (actions, pas des ETF) :
            "WM": "Waste Management : collecte, tri et recyclage des déchets",
            "RSG": "Republic Services : déchets et recyclage",
            "AWK": "American Water Works : distribution d'eau potable",
            "XYL": "Xylem : technologies de traitement de l'eau",
        },
    },
    "Japon": {
        "weight": 0.15,
        "etfs": {
            "EWJ": "Marché japonais large",
            "DXJ": "Grandes exportatrices japonaises, couvert contre le yen",
        },
    },
    "Refuges et devises": {
        "weight": 0.10,
        "top": 2,
        "etfs": {
            "GLD": "Or",
            "UUP": "Dollar américain contre les grandes devises",
            "FXF": "Franc suisse",
            "FXY": "Yen japonais",
        },
    },
    "Bitcoin": {
        "weight": 0.05,
        # IBIT n'existe que depuis 2024 : avant, cette poche est en bons du Trésor.
        "cash_if_empty": True,
        "etfs": {
            "IBIT": "Bitcoin (ETF iShares de BlackRock)",
        },
    },
}

# ---------------------------------------------------------------------------
# Poche « paris » : gérée par moi, pas par le bot
# ---------------------------------------------------------------------------
# Une petite part du portefeuille pour mes idées de court terme (événements,
# tendances). Le bot ne choisit rien ici : il achète ce que j'écris, à parts
# égales (90 % bot, 10 % paris).
# Pour changer de pari : modifier la liste avant le rééquilibrage mensuel.
# Liste vide = cette part va en bons du Trésor (BIL).
# Ces paris ne sont pas dans le backtest : on ne peut pas tester une intuition.
SATELLITE = {
    "weight": 0.10,
    "positions": {
        "TTWO": "Take-Two Interactive : pari sur la sortie de GTA 6 (nov. 2026)",
    },
}

# Règles de sortie automatique des paris (vérifiées toutes les 30 minutes
# pendant la séance par check_stops.py, sans moi).
#   hold_until : on garde le titre quoi qu'il arrive jusqu'à cette date incluse ;
#   max_drop   : ensuite, vente de toute la position si le cours chute de plus
#                de ce pourcentage...
#   days       : ...par rapport à la clôture d'il y a 1 jour ou d'il y a `days` jours de bourse.
# Une fois vendu, le pari n'est plus racheté : sa part va en bons du Trésor (BIL)
# au rééquilibrage suivant, jusqu'à ce que je choisisse un nouveau pari.
SATELLITE_RULES = {
    "TTWO": {"hold_until": "2027-01-15", "max_drop": 0.10, "days": 2},
}

# Les candidats de la liste ci-dessus qui sont des actions individuelles.
# run_backtest.py les retire pour comparer « avec » et « sans » actions.
SINGLE_STOCKS = ["WM", "RSG", "AWK", "XYL", "ESLT"]

# Où va l'argent d'une poche quand aucun de ses ETF n'est assez fort :
# BIL = bons du Trésor américain de 1 à 3 mois (quasiment sans risque).
CASH_ETF = "BIL"

# Fenêtre pour mesurer la force d'un ETF (rendement des 12 derniers mois).
LOOKBACK_MONTHS = 12

# ---------------------------------------------------------------------------
# v1 : stratégie de tendance sur 4 classes d'actifs (Faber, 2007)
# ---------------------------------------------------------------------------
TREND_UNIVERSE = {
    "SPY": "Actions américaines (S&P 500)",
    "EFA": "Actions internationales développées (Europe, Japon...)",
    "IEF": "Obligations du Trésor américain 7-10 ans",
    "GLD": "Or",
}
SMA_MONTHS = 10  # moyenne mobile 10 mois ≈ 200 jours

# ---------------------------------------------------------------------------
# Commun
# ---------------------------------------------------------------------------
BENCHMARK = "SPY"  # la référence : acheter le S&P 500 et ne plus y toucher

# Frais supposés par transaction, en points de base (1 bp = 0,01 %) du montant échangé.
# Alpaca ne prend pas de commission, mais on paie l'écart achat-vente et le glissement.
COST_BPS = 10

# Rendement annuel du cash non investi dans la stratégie v1 (0 % = prudent).
CASH_RATE_ANNUAL = 0.0

INITIAL_CAPITAL = 100_000


def thematic_symbols():
    syms = [s for p in POCKETS.values() for s in p["etfs"]]
    return syms + [CASH_ETF]


def strategy_symbols():
    """Les titres que le bot peut détenir avec la stratégie choisie."""
    if STRATEGY == "thematique":
        return list(dict.fromkeys(thematic_symbols() + list(SATELLITE["positions"])))
    return list(TREND_UNIVERSE)
