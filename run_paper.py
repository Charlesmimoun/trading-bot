"""
Le bot en paper trading (argent fictif uniquement) : calcule les positions cibles du mois et passe les ordres.

À lancer une fois par mois, le dernier jour de bourse, idéalement 30 minutes
avant la clôture (15 h 30, heure de Montréal ou de New York).

    python run_paper.py                      # simulateur local, simple aperçu
    python run_paper.py --execute            # simulateur local, exécute les ordres
    python run_paper.py --broker alpaca      # Alpaca paper, simple aperçu
    python run_paper.py --broker alpaca --execute
    python run_paper.py --broker alpaca --auto   # mode automatique (GitHub Actions)

En mode --auto, le bot n'agit que le dernier jour de bourse du mois, dans
les 90 dernières minutes de la séance, et une seule fois ce jour-là. Le reste
du temps, il s'arrête sans rien faire.

Sans --execute, le bot affiche ce qu'il ferait sans rien envoyer (dry run).
"""
import argparse
import csv
import math
import os
from datetime import date, datetime
from pathlib import Path

import pandas as pd

import config
from bot.broker import AlpacaBroker, SimBroker
from bot.data import load_local_prices
from bot.report import build_report, load_history, record_snapshot, save_report
from bot.stops import active_bets
from bot.strategy import latest_target_weights, momentum

ROOT = Path(__file__).resolve().parent
LOG_FILE = ROOT / "logs" / "trades.csv"


def load_dotenv(path=ROOT / ".env"):
    """Lecture minimale d'un fichier .env (CLE=valeur), sans dépendance externe."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def is_end_of_month(today=None, window_days=3):
    """Vrai si on est dans les derniers jours ouvrés du mois."""
    today = pd.Timestamp(today or date.today())
    month_end = today + pd.offsets.BMonthEnd(0)
    remaining = len(pd.bdate_range(today, month_end)) - 1
    return remaining < window_days


def plan_orders(equity, weights, prices, positions, min_trade=0.005):
    """Transforme des poids cibles en nombre d'actions à acheter ou vendre.

    On arrondit à l'action entière inférieure : le petit reste reste en cash.
    Un écart de moins de 0,5 % du portefeuille n'est pas corrigé : ça éviterait
    de payer des frais pour rien (par exemple vendre 1 action après les frais).
    """
    orders = []
    symbols = set(weights.index) | set(positions)
    for sym in symbols:
        w = weights.get(sym, 0.0)
        target_qty = math.floor(equity * w / prices[sym])
        diff = target_qty - positions.get(sym, 0)
        if abs(diff) >= 1 and abs(diff) * prices[sym] >= min_trade * equity:
            orders.append({"symbol": sym, "side": "buy" if diff > 0 else "sell",
                           "qty": int(abs(diff)), "price": float(prices[sym])})
    # Vendre d'abord libère le cash nécessaire aux achats.
    return sorted(orders, key=lambda o: (o["side"] != "sell", o["symbol"]))


def log_trade(broker_name, order, result):
    LOG_FILE.parent.mkdir(exist_ok=True)
    new = not LOG_FILE.exists()
    with LOG_FILE.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["horodatage", "courtier", "symbole", "sens", "quantité", "prix_estimé", "statut"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), broker_name, order["symbol"],
                    order["side"], order["qty"], round(order["price"], 2), result.get("status")])


def auto_should_run(broker):
    """Mode automatique : faut-il rééquilibrer maintenant ?"""
    clock = broker.clock()
    now = clock.timestamp
    today = now.date()  # heure de New York
    if not clock.is_open:
        return False, "marché fermé"
    if not broker.is_last_trading_day_of_month(today):
        return False, "pas le dernier jour de bourse du mois"
    minutes_left = (clock.next_close - now).total_seconds() / 60
    if minutes_left > 90:
        return False, f"trop tôt ({minutes_left:.0f} min avant la clôture)"
    hist = load_history()
    if hist and hist[-1]["date"] == today.isoformat():
        return False, "déjà rééquilibré aujourd'hui"
    return True, f"dernier jour de bourse du mois, {minutes_left:.0f} min avant la clôture"


def main():
    parser = argparse.ArgumentParser(description="Bot de trading en paper trading (argent fictif)")
    parser.add_argument("--broker", choices=["sim", "alpaca"], default="sim")
    parser.add_argument("--execute", action="store_true", help="envoyer réellement les ordres (fictifs)")
    parser.add_argument("--force", action="store_true", help="autoriser l'exécution hors fin de mois")
    parser.add_argument("--auto", action="store_true",
                        help="mode automatique : n'agit que le dernier jour de bourse du mois")
    args = parser.parse_args()

    load_dotenv()
    symbols = config.strategy_symbols()  # ce que le bot peut détenir
    fetch = list(dict.fromkeys(symbols + [config.BENCHMARK]))  # + le SPY pour le rapport

    if args.broker == "alpaca":
        broker = AlpacaBroker()
        if args.auto:
            go, why = auto_should_run(broker)
            print(f"Mode automatique : {why}.")
            if not go:
                return
            args.execute = args.force = True
        monthly = broker.monthly_prices(fetch)
    else:
        broker = SimBroker(initial_cash=config.INITIAL_CAPITAL, cost_bps=config.COST_BPS)
        monthly = load_local_prices(fetch)

    bets = active_bets(config)  # un pari vendu par sa règle de sortie n'est pas racheté
    weights = latest_target_weights(monthly, config, bets).reindex(symbols, fill_value=0.0)
    prices = monthly.iloc[-1]
    positions = broker.get_positions()
    equity = broker.get_equity(prices)

    print(f"\nCourtier : {broker.name()}   |   Données jusqu'au {monthly.index[-1]:%d/%m/%Y}")
    print(f"Valeur du portefeuille : {equity:,.2f} $\n".replace(",", " "))
    if config.STRATEGY == "thematique":
        mom = momentum(monthly, config.LOOKBACK_MONTHS).iloc[-1]
        print(f"Seuil à battre : {config.CASH_ETF} {mom[config.CASH_ETF]:+.1%} sur "
              f"{config.LOOKBACK_MONTHS} mois\n")
        for pname, pocket in config.POCKETS.items():
            print(f"{pname} ({pocket['weight']:.0%})")
            print(f"  {'Titre':<6} {'Prix':>10} {'Rend. ' + str(config.LOOKBACK_MONTHS) + ' mois':>13} {'Cible':>7}")
            for s in pocket["etfs"]:
                m = f"{mom[s]:+.1%}" if pd.notna(mom[s]) else "n.d."
                print(f"  {s:<6} {prices[s]:>10.2f} {m:>13} {weights[s]:>7.0%}")
        sat = config.SATELLITE
        print(f"Paris choisis par moi ({sat['weight']:.0%}, hors règle du bot)")
        for s in sat["positions"]:
            note = "" if s in bets else "  (vendu par sa règle de sortie)"
            print(f"  {s:<6} {prices[s]:>10.2f} {'':>13} {weights[s]:>7.0%}{note}")
        print(f"{config.CASH_ETF} (attente) : {weights[config.CASH_ETF]:.0%}\n")
    else:
        sma = monthly.rolling(config.SMA_MONTHS).mean().iloc[-1]
        print(f"{'ETF':<5} {'Prix':>10} {'Moy. ' + str(config.SMA_MONTHS) + ' mois':>14} {'Tendance':>10} {'Cible':>7}")
        for s in symbols:
            trend = "hausse" if prices[s] > sma[s] else "baisse"
            print(f"{s:<5} {prices[s]:>10.2f} {sma[s]:>14.2f} {trend:>10} {weights[s]:>7.0%}")
        print(f"{'Cash':<5} {'':>10} {'':>14} {'':>10} {1 - weights.sum():>7.0%}\n")

    orders = plan_orders(equity, weights, prices, positions)
    if not orders:
        print("Aucun ordre : le portefeuille est déjà aligné sur la cible.")
    for o in orders:
        print(f"  {'ACHAT ' if o['side'] == 'buy' else 'VENTE '} {o['qty']:>5} {o['symbol']:<4} ~ {o['price']:.2f} $")

    executed = False
    if not args.execute:
        print("\nAperçu seulement (dry run). Ajoute --execute pour envoyer ces ordres fictifs.")
    elif not is_end_of_month() and not args.force:
        print("\nOn n'est pas en fin de mois : la stratégie testée ne rééquilibre qu'en fin de mois.")
        print("Relance le dernier jour de bourse du mois, ou ajoute --force pour passer outre.")
        return
    else:
        # Sécurité : si des ordres d'un lancement précédent sont encore en attente,
        # on ne renvoie rien (sinon on risquerait d'acheter deux fois).
        if hasattr(broker, "open_orders") and broker.open_orders():
            print("\nDes ordres précédents sont encore en attente chez le courtier.")
            print("Attends leur exécution (ou annule-les sur Alpaca), puis relance.")
            return
        for o in orders:
            result = broker.submit_market_order(o["symbol"], o["qty"], o["side"], o["price"])
            log_trade(broker.name(), o, result)
            print(f"  -> {o['symbol']} {o['side']} {o['qty']} : {result.get('status')}")
        broker.save()
        executed = True
        if orders:
            print(f"\nOrdres envoyés et journalisés dans {LOG_FILE.relative_to(ROOT)}")
        if hasattr(broker, "wait_for_fills") and orders:
            print("Attente de l'exécution des ordres...")
            if not broker.wait_for_fills():
                print("Certains ordres ne sont pas encore exécutés (marché fermé ?). "
                      "Ils le seront à la prochaine ouverture.")
        positions = broker.get_positions()
        equity = broker.get_equity(prices)

    report = build_report(config, broker.name(), equity, prices[config.BENCHMARK],
                          positions, prices, orders, executed)
    if executed:
        record_snapshot(equity, prices[config.BENCHMARK])
        path = save_report(report)
        print(f"\nRapport enregistré dans {path.relative_to(ROOT)} :\n")
    else:
        print("\nAperçu du rapport :\n")
    print(report)

if __name__ == "__main__":
    main()
