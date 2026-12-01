"""
Courtiers : la partie qui passe (ou simule) les ordres.

Deux implémentations, avec les mêmes méthodes, pour que le reste du code ne
sache pas à quel courtier il parle :

  SimBroker    : simulateur local. Aucun compte requis ; le portefeuille fictif
                 est enregistré dans paper_state.json.
  AlpacaBroker : compte *paper* d'Alpaca (argent fictif, vrais prix du marché).
                 Le mode argent réel est volontairement impossible ici.
"""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent


class SimBroker:
    """Portefeuille fictif tenu dans un fichier JSON, exécuté aux prix fournis."""

    def __init__(self, state_file=ROOT / "paper_state.json", initial_cash=100_000, cost_bps=10):
        self.state_file = Path(state_file)
        self.cost_rate = cost_bps / 10_000
        if self.state_file.exists():
            self.state = json.loads(self.state_file.read_text())
        else:
            self.state = {"cash": float(initial_cash), "positions": {}}

    def name(self):
        return "Simulateur local"

    def get_positions(self):
        return {s: float(q) for s, q in self.state["positions"].items() if q}

    def get_equity(self, prices):
        value = sum(q * prices[s] for s, q in self.get_positions().items())
        return self.state["cash"] + value

    def submit_market_order(self, symbol, qty, side, price):
        amount = qty * price
        fee = amount * self.cost_rate
        pos = self.state["positions"].get(symbol, 0)
        if side == "buy":
            self.state["cash"] -= amount + fee
            self.state["positions"][symbol] = pos + qty
        else:
            self.state["cash"] += amount - fee
            self.state["positions"][symbol] = pos - qty
        return {"status": "filled", "price": price, "fee": round(fee, 2)}

    def save(self):
        self.state["updated_at"] = datetime.now(timezone.utc).isoformat()
        self.state_file.write_text(json.dumps(self.state, indent=2))


class AlpacaBroker:
    """Compte paper Alpaca. Clés lues dans les variables d'environnement (fichier .env)."""

    def __init__(self):
        try:
            from alpaca.data.historical import StockHistoricalDataClient
            from alpaca.trading.client import TradingClient
        except ImportError as exc:
            raise SystemExit("Installe d'abord le SDK : pip install alpaca-py") from exc

        key = os.getenv("ALPACA_API_KEY")
        secret = os.getenv("ALPACA_SECRET_KEY")
        if not key or not secret:
            raise SystemExit(
                "Clés Alpaca manquantes. Copie .env.example en .env et colle tes clés *paper*."
            )
        # paper=True est écrit en dur : ce bot ne peut pas toucher un compte réel.
        self.trading = TradingClient(key, secret, paper=True)
        self.data = StockHistoricalDataClient(key, secret)

    def name(self):
        return "Alpaca (paper)"

    def get_positions(self):
        return {p.symbol: float(p.qty) for p in self.trading.get_all_positions()}

    def get_equity(self, prices=None):
        return float(self.trading.get_account().equity)

    def monthly_prices(self, symbols, years=3):
        """Cours quotidiens ajustés des dividendes, ramenés en fin de mois.

        Le dernier point est le cours le plus récent du mois en cours : lancé le
        dernier jour de bourse du mois, il joue le rôle du cours de fin de mois.
        """
        from alpaca.data.enums import Adjustment, DataFeed
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame

        req = StockBarsRequest(
            symbol_or_symbols=symbols,
            timeframe=TimeFrame.Day,
            start=datetime.now(timezone.utc) - timedelta(days=365 * years),
            adjustment=Adjustment.ALL,
            feed=DataFeed.IEX,  # flux gratuit, disponible sur tous les comptes
        )
        bars = self.data.get_stock_bars(req).df.reset_index()
        daily = bars.pivot(index="timestamp", columns="symbol", values="close")
        daily.index = pd.to_datetime(daily.index).tz_localize(None)
        monthly = daily.resample("ME").last()
        return monthly[symbols].dropna()

    def submit_market_order(self, symbol, qty, side, price=None):
        from alpaca.trading.enums import OrderSide, TimeInForce
        from alpaca.trading.requests import MarketOrderRequest

        order = self.trading.submit_order(MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
            time_in_force=TimeInForce.DAY,
        ))
        return {"status": str(order.status), "id": str(order.id)}

    def open_orders(self):
        """Ordres envoyés mais pas encore exécutés."""
        from alpaca.trading.enums import QueryOrderStatus
        from alpaca.trading.requests import GetOrdersRequest

        return self.trading.get_orders(GetOrdersRequest(status=QueryOrderStatus.OPEN))

    def wait_for_fills(self, timeout=60):
        """Attend que les ordres au marché soient exécutés (quelques secondes en général)."""
        import time

        start = time.time()
        while self.open_orders() and time.time() - start < timeout:
            time.sleep(2)
        return not self.open_orders()

    # ----- Utilisé par l'automatisation (GitHub Actions) et les règles de sortie -----
    def clock(self):
        """Horloge du marché : is_open, next_close... (heure de New York)."""
        return self.trading.get_clock()

    def is_last_trading_day_of_month(self, today):
        """Vrai si `today` est le dernier jour de bourse du mois (jours fériés compris)."""
        from alpaca.trading.requests import GetCalendarRequest

        month_end = (pd.Timestamp(today) + pd.offsets.MonthEnd(0)).date()
        days = self.trading.get_calendar(GetCalendarRequest(start=today, end=month_end))
        return bool(days) and days[-1].date == today

    def last_price(self, symbol):
        """Dernier cours échangé (flux IEX gratuit)."""
        from alpaca.data.enums import DataFeed
        from alpaca.data.requests import StockLatestTradeRequest

        trade = self.data.get_stock_latest_trade(
            StockLatestTradeRequest(symbol_or_symbols=symbol, feed=DataFeed.IEX))
        return float(trade[symbol].price)

    def past_closes(self, symbol, n, before):
        """Les `n` dernières clôtures quotidiennes avant la date `before` (exclue)."""
        from alpaca.data.enums import Adjustment, DataFeed
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame

        req = StockBarsRequest(symbol_or_symbols=symbol, timeframe=TimeFrame.Day,
                               start=datetime.now(timezone.utc) - timedelta(days=15),
                               adjustment=Adjustment.ALL, feed=DataFeed.IEX)
        bars = self.data.get_stock_bars(req).df.reset_index()
        bars = bars[pd.to_datetime(bars["timestamp"]).dt.tz_convert("America/New_York").dt.date < before]
        return [float(c) for c in bars["close"].tail(n)]

    def save(self):
        pass  # l'état est tenu par Alpaca
