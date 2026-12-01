"""
Rapport mensuel du bot : où en est le portefeuille, comparé au SPY.

À chaque rééquilibrage exécuté, une ligne est ajoutée à logs/suivi.csv
(date, valeur du portefeuille, cours du SPY). Le rapport compare la
progression du portefeuille à celle du SPY depuis le premier rééquilibrage.
"""
import csv
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRACK_FILE = ROOT / "logs" / "suivi.csv"
REPORT_DIR = ROOT / "reports"


def load_history():
    if not TRACK_FILE.exists():
        return []
    with TRACK_FILE.open() as f:
        return [{"date": r["date"], "equity": float(r["equity"]), "spy": float(r["spy"])}
                for r in csv.DictReader(f)]


def record_snapshot(equity, spy_price, today=None):
    TRACK_FILE.parent.mkdir(exist_ok=True)
    new = not TRACK_FILE.exists()
    with TRACK_FILE.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "equity", "spy"])
        w.writerow([(today or date.today()).isoformat(), round(equity, 2), round(spy_price, 4)])


def pocket_of(symbol, cfg):
    for name, p in cfg.POCKETS.items():
        if symbol in p["etfs"]:
            return name
    if symbol in cfg.SATELLITE["positions"]:
        return "Paris (choisis par moi)"
    if symbol == cfg.CASH_ETF:
        return "Attente (bons du Trésor)"
    return "Hors stratégie"


def money(x):
    return f"{x:,.0f} $".replace(",", " ")


def build_report(cfg, broker_name, equity, spy_price, positions, prices, orders, executed):
    """Construit le rapport en Markdown (sans rien écrire sur le disque)."""
    today = date.today()
    hist = load_history()
    lines = [f"# Rapport du bot au {today:%d/%m/%Y}", "",
             f"Courtier : {broker_name}. Argent fictif (paper trading).", ""]
    if not executed:
        lines += ["*Aperçu : aucun ordre n'a été envoyé.*", ""]

    lines += ["## Performance", ""]
    if hist:
        first, last = hist[0], hist[-1]
        perf = equity / first["equity"] - 1
        spy = spy_price / first["spy"] - 1
        lines += ["| Période | Mon portefeuille | SPY | Écart |", "|---|---|---|---|",
                  f"| Depuis le départ ({first['date']}) | {perf:+.1%} | {spy:+.1%} | {perf - spy:+.1%} |"]
        if len(hist) > 1 or last["date"] != today.isoformat():
            p1 = equity / last["equity"] - 1
            s1 = spy_price / last["spy"] - 1
            lines.append(f"| Depuis le dernier rapport ({last['date']}) | {p1:+.1%} | {s1:+.1%} | {p1 - s1:+.1%} |")
    else:
        lines.append("Premier rapport : la comparaison avec le SPY commence aujourd'hui.")
    lines += ["", f"Valeur du portefeuille : **{money(equity)}**", ""]

    lines += ["## Positions", "", "| Poche | Titre | Quantité | Prix | Valeur | % du portefeuille |",
              "|---|---|---|---|---|---|"]
    invested = 0.0
    for sym, qty in sorted(positions.items(), key=lambda kv: pocket_of(kv[0], cfg)):
        if qty == 0:
            continue
        px = float(prices.get(sym, float("nan")))
        value = qty * px
        invested += value
        lines.append(f"| {pocket_of(sym, cfg)} | {sym} | {qty:g} | {px:.2f} | {money(value)} | "
                     f"{value / equity:.1%} |")
    lines.append(f"| Cash | | | | {money(equity - invested)} | {(equity - invested) / equity:.1%} |")

    lines += ["", "## Ordres du mois", ""]
    if orders:
        for o in orders:
            sens = "Achat" if o["side"] == "buy" else "Vente"
            lines.append(f"- {sens} de {o['qty']} {o['symbol']} (~{o['price']:.2f} $)")
    else:
        lines.append("Aucun : le portefeuille était déjà aligné sur la cible.")
    return "\n".join(lines) + "\n"


def save_report(text):
    REPORT_DIR.mkdir(exist_ok=True)
    path = REPORT_DIR / f"rapport_{date.today():%Y-%m-%d}.md"
    path.write_text(text, encoding="utf-8")
    return path
