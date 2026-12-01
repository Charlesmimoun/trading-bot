"""
Chargement des prix.

Les prix utilisés sont des prix de clôture *ajustés* (dividendes et divisions
d'actions inclus). Sans cet ajustement, un ETF qui verse un dividende semble
« baisser » le jour du versement, ce qui fausserait le rendement.
"""
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_local_prices(symbols, data_dir=DATA_DIR):
    """Lit les CSV mensuels du dossier data/ et renvoie un tableau date x symbole."""
    series = {}
    for sym in symbols:
        path = Path(data_dir) / f"{sym}.csv"
        if not path.exists():
            raise FileNotFoundError(
                f"{path} introuvable. Lance `python update_data.py` pour télécharger les prix."
            )
        df = pd.read_csv(path, parse_dates=["date"])
        s = df.set_index("date")["adj_close"].sort_index()
        # On ramène chaque date au dernier jour calendaire du mois, titre par
        # titre (30/10 et 31/10 deviennent le même mois) : plus simple à aligner.
        s.index = s.index.to_period("M").to_timestamp("M")
        series[sym] = s[~s.index.duplicated(keep="last")]
    prices = pd.DataFrame(series)
    # Les ETF n'ont pas tous le même âge : un ETF plus récent a des NaN au début,
    # et la stratégie l'ignore tant qu'il n'a pas assez d'historique.
    return prices.dropna(how="all")


def to_month_end(daily_prices):
    """Convertit des prix quotidiens en prix de fin de mois (dernier cours du mois)."""
    monthly = daily_prices.resample("ME").last()
    return monthly.dropna(how="all")


def save_local_prices(monthly_prices, data_dir=DATA_DIR):
    """Écrit un CSV par symbole, au même format que les fichiers fournis."""
    Path(data_dir).mkdir(exist_ok=True)
    for sym in monthly_prices.columns:
        out = monthly_prices[sym].dropna().rename("adj_close").to_frame()
        out.index.name = "date"
        out.sort_index(ascending=False).to_csv(Path(data_dir) / f"{sym}.csv", float_format="%.4f")
