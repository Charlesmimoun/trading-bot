"""
Règles de sortie des paris (poche « paris »).

Chaque pari vendu par sa règle est noté dans logs/sorties.csv. Le bot ne le
rachète plus ensuite : sa part va en bons du Trésor jusqu'à ce que je choisisse
un nouveau pari (en le retirant de SATELLITE dans config.py, puis en en
ajoutant un autre).
"""
import csv
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXITS_FILE = ROOT / "logs" / "sorties.csv"


def exited_symbols():
    if not EXITS_FILE.exists():
        return set()
    with EXITS_FILE.open() as f:
        return {r["symbole"] for r in csv.DictReader(f)}


def active_bets(cfg):
    """Les paris de config.SATELLITE qui n'ont pas encore été vendus par leur règle."""
    done = exited_symbols()
    return [s for s in cfg.SATELLITE["positions"] if s not in done]


def record_exit(symbol, qty, price, reason):
    EXITS_FILE.parent.mkdir(exist_ok=True)
    new = not EXITS_FILE.exists()
    with EXITS_FILE.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["horodatage", "symbole", "quantité", "prix", "raison"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), symbol, qty, round(price, 2), reason])


def check_rule(rule, price_now, past_closes, today=None):
    """Décide s'il faut vendre.

    past_closes : clôtures des derniers jours de bourse, de la plus ancienne à la
    plus récente (sans la séance en cours). Renvoie (vendre ?, explication).
    """
    today = today or date.today()
    if today <= date.fromisoformat(rule["hold_until"]):
        return False, f"conservé jusqu'au {rule['hold_until']}"
    refs = past_closes[-rule["days"]:]
    for back, ref in enumerate(reversed(refs), start=1):
        drop = price_now / ref - 1
        if drop <= -rule["max_drop"]:
            jours = "1 jour" if back == 1 else f"{back} jours"
            return True, f"chute de {drop:.1%} en {jours} (clôture de référence {ref:.2f} $)"
    worst = min(price_now / r - 1 for r in refs)
    return False, f"pire variation sur {rule['days']} jours : {worst:+.1%} (seuil -{rule['max_drop']:.0%})"
