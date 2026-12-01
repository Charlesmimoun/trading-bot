"""
Règles de sortie automatique des paris (poche « paris »), voir SATELLITE_RULES
dans config.py. Lancé toutes les 30 minutes pendant la séance par GitHub Actions.

    python check_stops.py              # aperçu : dit ce qu'il ferait
    python check_stops.py --execute    # vend vraiment (argent fictif) si une règle se déclenche

Exemple pour TTWO : gardé quoi qu'il arrive jusqu'au 15 janvier 2027 ; ensuite,
si le cours chute de plus de 10 % par rapport à la clôture de la veille ou
d'avant-veille, toute la position est vendue.
"""
import argparse
from datetime import datetime
from zoneinfo import ZoneInfo

import config
from bot.broker import AlpacaBroker
from bot.stops import active_bets, check_rule, record_exit
from run_paper import load_dotenv, log_trade


def main():
    parser = argparse.ArgumentParser(description="Règles de sortie des paris (argent fictif)")
    parser.add_argument("--execute", action="store_true", help="vendre réellement (compte paper)")
    args = parser.parse_args()

    load_dotenv()
    broker = AlpacaBroker()
    today = datetime.now(ZoneInfo("America/New_York")).date()
    clock = broker.clock()
    if not clock.is_open:
        print("Marché fermé : rien à vérifier.")
        return

    positions = broker.get_positions()
    for sym in active_bets(config):
        rule = config.SATELLITE_RULES.get(sym)
        qty = positions.get(sym, 0)
        if not rule or qty <= 0:
            continue
        price = broker.last_price(sym)
        closes = broker.past_closes(sym, rule["days"], before=today)
        sell, why = check_rule(rule, price, closes, today)
        print(f"{sym} à {price:.2f} $ : {why}")
        if not sell:
            continue
        if not args.execute:
            print(f"  Aperçu : je vendrais {qty:g} {sym}. Ajoute --execute pour vendre.")
            continue
        order = {"symbol": sym, "side": "sell", "qty": int(qty), "price": price}
        result = broker.submit_market_order(sym, int(qty), "sell", price)
        log_trade(broker.name(), order, result)
        record_exit(sym, int(qty), price, why)
        print(f"  VENTE de {int(qty)} {sym} : {result.get('status')} ({why})")


if __name__ == "__main__":
    main()
