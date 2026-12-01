"""
Met à jour les prix mensuels du dossier data/ depuis Yahoo Finance.

    pip install yfinance
    python update_data.py

Les CSV fournis vont jusqu'à octobre 2026 (source : Alpha Vantage,
clôtures ajustées). Ce script les remplace par des données fraîches.
"""
import config
from bot.data import save_local_prices, to_month_end


def main():
    try:
        import yfinance as yf
    except ImportError:
        raise SystemExit("Installe d'abord yfinance : pip install yfinance")

    # Tout ce dont le backtest a besoin : le bot, la v1 et la référence SPY.
    symbols = list(dict.fromkeys(config.strategy_symbols() + list(config.TREND_UNIVERSE)
                                 + [config.BENCHMARK]))
    # auto_adjust=True : prix ajustés des dividendes et des divisions d'actions.
    daily = yf.download(symbols, start="2004-12-01", auto_adjust=True, progress=False)["Close"]
    monthly = to_month_end(daily)  # garde les NaN des titres plus récents
    # On retire le mois en cours s'il n'est pas terminé : le backtest ne doit
    # utiliser que des mois complets.
    if monthly.index[-1].month == daily.index[-1].month and daily.index[-1] < monthly.index[-1]:
        monthly = monthly.iloc[:-1]
    save_local_prices(monthly)
    print(f"{len(monthly)} mois enregistrés dans data/ ({monthly.index[0]:%m/%Y} à {monthly.index[-1]:%m/%Y}).")


if __name__ == "__main__":
    main()
