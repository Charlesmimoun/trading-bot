# Bot de trading thématique diversifié : tech, défense, écologie, Japon, refuges et Bitcoin (backtest + paper trading)

> 🇬🇧 English version: [README.en.md](README.en.md)
>
> **In one sentence (EN):** a monthly dual-momentum strategy built on my own long-term themes (technology, defense, ecology and water, Japan, safe havens and currencies, Bitcoin), backtested over 19 years with transaction costs against SPY, then run in paper trading through the Alpaca API with a small discretionary "bets" sleeve and an automatic monthly report. No real money is involved.

Projet personnel d'apprentissage réalisé en 1re année de BComm (John Molson School of Business, Concordia). L'objectif est de suivre le même cycle qu'une équipe de gestion quantitative : **conviction → règle écrite → test sur l'historique → mesure du risque → exécution automatisée → suivi en temps réel**.

---

## 1. Ma thèse d'investissement

Je choisis les thèmes, le bot choisit le moment et le véhicule.

Version 3 (décembre 2026). En suivant le portefeuille, j'ai trouvé la v2 trop concentrée sur la tech (50 %). J'ai réduit la tech à 30 % et ajouté trois poches qui ne réagissent pas comme elle.

| Poche | Poids | Pourquoi j'y crois | Candidats |
|---|---|---|---|
| **Tech et robotique** | 30 % | La « smart tech » va s'étendre : voitures autonomes, robots livreurs, IA, ordinateurs. | QQQ (Nasdaq 100), SMH (semi-conducteurs), ROBO (robotique) |
| **Défense** | 15 % | Les budgets militaires augmentent aux États-Unis, en Europe et en Israël. | ITA (défense américaine), ESLT (Elbit Systems, Israël), EUAD (défense européenne) |
| **Écologie et ressources** | 15 % | Le recyclage et l'eau deviennent des ressources rares. Je voulais des « répliques de Veolia » cotées aux États-Unis. | PHO (ETF eau), ICLN (ETF énergie propre), WM et RSG (déchets et recyclage), AWK (eau potable), XYL (traitement de l'eau) |
| **Japon** | 15 % | Une forte discipline de travail et une économie qui peut croître. | EWJ (marché japonais), DXJ (exportatrices, couvert contre le yen) |
| **Refuges et devises** | 10 % | Ce qui monte souvent quand les actions baissent. | GLD (or), UUP (dollar), FXF (franc suisse), FXY (yen) |
| **Bitcoin** | 5 % | Un actif nouveau, très volatil : une petite part seulement. | IBIT (ETF bitcoin de BlackRock) |
| **Paris** (gérés par moi) | 10 % | Idées de court terme (section 4). | TTWO (GTA 6) |

Pas de Chine : les entreprises de défense chinoises sont interdites aux investisseurs américains, donc introuvables chez Alpaca.

---

## 2. La règle du bot (momentum double)

Le dernier jour de bourse de chaque mois, **dans chaque poche** :

1. **Momentum relatif :** le bot prend les candidats qui ont le plus monté sur les 12 derniers mois : les **2 meilleurs** (à parts égales) dans chaque poche, sauf le Japon et le Bitcoin (1 seul candidat retenu).
2. **Momentum absolu :** il ne garde un candidat que s'il a fait mieux que les bons du Trésor (ETF **BIL**) sur la même période. Sinon, sa part se met à l'abri dans BIL.

Pourquoi 2 titres et pas 1 ? Par prudence : avec un seul titre, la poche tech pouvait être à 100 % en semi-conducteurs (SMH), donc très dépendante de Nvidia, et la poche écologie pouvait mettre 25 % du portefeuille sur une seule entreprise. Voir l'encadré « Rendre le bot plus prudent sur la tech » plus bas.

Autrement dit : même si je crois à un thème, le bot ne l'achète pas pendant qu'il chute. Cette règle vient de Gary Antonacci, *Dual Momentum Investing* (2014), que j'applique ici à des poches thématiques. L'effet momentum est l'une des anomalies les mieux documentées en finance (Jegadeesh et Titman, 1993 ; Moskowitz, Ooi et Pedersen, 2012).

---

## 3. Résultats du backtest (janv. 2008 à oct. 2026, 18,8 ans)

Hypothèses : 10 points de base de frais sur chaque transaction, prix ajustés des dividendes, aucune information du futur. Toutes les stratégies démarrent le même mois.

| Indicateur | **Bot v3 (diversifié)** | Bot v3 (ETF seulement) | v2 (50 % tech) | Mêmes thèmes v3, sans règle | SPY acheté-conservé |
|---|---|---|---|---|---|
| Rendement annualisé | **10,8 %** | 9,5 % | 13,0 % | 11,9 % | 11,5 % |
| Volatilité annualisée | **10,1 %** | 10,3 % | 12,9 % | 13,7 % | 15,5 % |
| Ratio de Sharpe | **1,07** | 0,94 | 1,01 | 0,89 | 0,78 |
| Perte maximale | **-11,0 %** | -13,4 % | -13,5 % | -36,7 % | -46,3 % |
| Pire année | **-7,6 %** (2022) | -7,2 % | -12,5 % | -22,1 % | -32,7 % (2008) |
| 100 000 $ deviennent | **689 000 $** | 550 000 $ | 982 000 $ | 824 000 $ | 775 000 $ |

![Évolution du capital](results/equity_curve.png)
![Drawdown](results/drawdown.png)
![Allocation](results/allocation.png)

Le détail (années, titres choisis, robustesse, deux moitiés de la période) est dans [`results/summary.md`](results/summary.md).

### Ce que j'en retiens

1. **La v3 échange du rendement contre de la sécurité.** Elle fait 2,2 points de moins par an que la v2 (10,8 % contre 13,0 %), mais sa pire année passe de -12,5 % à -7,6 % et sa volatilité baisse d'un cinquième. Son Sharpe (rendement par unité de risque) est le meilleur de toutes les versions : 1,07.
2. **La v2 a profité d'une période exceptionnelle pour la tech.** Son avance vient surtout de 2020 (+45 %) et 2023 (+27 %). Si la tech déçoit dans les prochaines années, la v3 devrait mieux résister. C'est un choix de prudence, pas de meilleur chiffre.
3. **La règle apporte de la protection, pas du rendement.** Les mêmes thèmes sans règle font un peu plus (11,9 %), mais avec une perte maximale trois fois plus forte (-37 %).
4. **Elle a un coût : le retard dans les rebonds.** En 2009, le bot fait +6 % contre +26 % pour le SPY, parce qu'il attend 12 mois de hausse avant de revenir.
5. **La protection est robuste.** Avec une fenêtre de 6, 9 ou 12 mois et des frais de 0 à 25 bp, la perte maximale de la v3 reste entre -11 % et -14 % et le rendement entre 9,5 % et 11,2 %.

### Rendre le bot plus prudent sur la tech (v2, novembre 2026)

Avant la v3, j'ai testé deux idées pour réduire le risque lié aux grandes valeurs tech (Nvidia, Alphabet...) :

| Variante (poche tech) | Rendement annuel | Perte maximale | Sharpe |
|---|---|---|---|
| 1 seul titre (version précédente) | 13,8 % | -18,3 % | 0,93 |
| Sortie rapide (1 titre) : vendre dès que le titre passe sous sa moyenne 6 mois | 11,2 % | -18,3 % | 0,83 |
| **2 titres à parts égales, tech et écologie (version retenue)** | **13,0 %** | **-13,5 %** | **1,01** |

La sortie rapide n'aide pas : le bot vend sur chaque petite baisse puis rachète plus cher, sans éviter les grosses chutes. Diversifier sur 2 titres coûte un peu de rendement, mais réduit nettement la volatilité et la perte maximale. J'ai retenu cette version parce qu'elle répond à un principe de prudence, pas parce qu'elle avait le meilleur chiffre. Choisir la variante qui a le meilleur historique serait du sur-ajustement.

### Limites (à connaître avant un entretien)

- **Une seule histoire.** 19 ans dominés par la tech américaine. Rien ne garantit que la prochaine décennie lui ressemble. C'est pour ça que le paper trading en temps réel compte : c'est le vrai test « hors échantillon ».
- **Concentration.** Même avec 2 titres par poche, une seule action peut peser 7,5 % du portefeuille (WM, RSG ou ESLT aujourd'hui), et SMH détient une grosse part de Nvidia.
- **Biais de sélection.** J'ai choisi les thèmes et les titres en connaissant le passé. ICLN est un bon rappel : le thème « énergie propre » était très populaire en 2021, puis l'ETF a perdu plus de la moitié de sa valeur.
- **Historique court pour certains titres.** ROBO n'existe que depuis fin 2013, XYL depuis fin 2011, la défense européenne (EUAD) depuis fin 2024 et l'ETF bitcoin (IBIT) depuis 2024. La poche Bitcoin n'a donc été testée que sur 2025-2026 ; avant, elle est en bons du Trésor dans le backtest. Le backtest ne dit presque rien de son comportement.
- **Défense et biais de sélection.** Elbit Systems (ESLT) a fait +64 % sur un an grâce aux guerres récentes. C'est exactement le genre de titre qu'on choisit parce qu'il a déjà monté.
- **Rotation élevée.** Le bot change souvent de titre (achats plus ventes ≈ 5 fois le portefeuille par an). Dans un compte imposable, chaque vente avec gain est taxée, ce qui n'est pas inclus ici.
- **Exécution au cours de clôture.** En réalité, l'ordre part un peu avant la clôture, à un prix légèrement différent.

### Ancienne version (v1)

La première version suivait la règle de tendance de Mebane Faber (2007) sur 4 actifs diversifiés (SPY, EFA, IEF, GLD). Elle était très prudente : 5,2 % par an depuis 2008 et une perte maximale de -10 %. Je suis passé à la v2 parce qu'elle reflète mes propres convictions, et je garde la v1 comme point de comparaison (`STRATEGY = "tendance"` dans `config.py`).

---

## 4. Le bot en paper trading

Le même code (mêmes paramètres dans `config.py`) sert au backtest et au bot : ce qui est testé est exactement ce qui est exécuté.

Chaque fin de mois, `run_paper.py` :
1. récupère les prix ajustés récents ;
2. calcule le rendement sur 12 mois de chaque candidat et les poids cibles ;
3. compare avec les positions actuelles et calcule les ordres (ventes d'abord, puis achats, en actions entières) ;
4. affiche les ordres, et les envoie seulement avec `--execute` ;
5. les note dans `logs/trades.csv` et écrit le rapport du mois dans `reports/`.

**Décision v3 au 31/10/2026 (portefeuille complet) :** QQQ 15 % et SMH 15 % (tech), ESLT 7,5 % (défense ; ITA et EUAD baissent, leur part va en BIL), WM 7,5 % et RSG 7,5 % (écologie), DXJ 15 % (Japon), UUP 5 % (dollar ; l'or et les autres devises baissent), Bitcoin en BIL (IBIT -30 % sur un an), TTWO 10 % (paris). Environ 17 % en bons du Trésor au total. Seuil BIL : +3,7 % sur 12 mois.

**La poche « paris » (10 %).** Ce sont mes propres idées de court terme. Le bot ne les choisit pas : il achète ce que j'écris dans `SATELLITE` (fichier `config.py`), à parts égales. Mon premier pari est Take-Two Interactive (TTWO), pour la sortie de GTA 6. Ces paris ne sont pas dans le backtest, puisqu'on ne peut pas tester une intuition sur le passé. Le rapport mensuel les affiche à part, pour comparer mon intuition à la règle du bot.

**Règle de sortie des paris.** Chaque pari peut avoir sa règle dans `SATELLITE_RULES`. Pour TTWO : je le garde quoi qu'il arrive jusqu'au 15 janvier 2027 ; ensuite, s'il chute de plus de 10 % par rapport à la clôture de la veille ou de l'avant-veille, `check_stops.py` vend toute la position, sans moi. Un pari vendu n'est pas racheté : sa part passe en bons du Trésor jusqu'à ce que je choisisse un autre pari. Les sorties sont notées dans `logs/sorties.csv`.

**Le bot tourne tout seul (GitHub Actions).** Le fichier `.github/workflows/bot.yml` lance le bot sur les serveurs de GitHub toutes les 30 minutes pendant la séance, même si mon ordinateur est éteint. Il vérifie les règles de sortie, puis rééquilibre seulement le dernier jour de bourse du mois, dans les 90 dernières minutes et une seule fois (`run_paper.py --auto`, qui lit le calendrier boursier d'Alpaca, jours fériés compris). Les journaux et rapports sont ensuite enregistrés dans le dépôt : l'historique des décisions du bot est public et daté. Les clés Alpaca sont des secrets GitHub, jamais écrites dans le code.

**Le rapport mensuel.** À chaque rééquilibrage exécuté, le bot écrit `reports/rapport_AAAA-MM-JJ.md`. On y trouve la performance depuis le départ et depuis le mois précédent, comparée au SPY, les positions par poche et les ordres du mois. L'historique est dans `logs/suivi.csv`.

**Sécurités :** le connecteur Alpaca est figé en mode *paper* (`paper=True` dans le code) : aucun argent réel n'est possible. Par défaut, le bot ne fait qu'un aperçu. Il refuse d'exécuter en dehors de la fin de mois sans `--force`. Il ignore les écarts de moins de 0,5 % du portefeuille, pour ne pas payer de frais pour rien.

Deux courtiers au choix :
- **Simulateur local** (par défaut) : aucun compte requis, portefeuille fictif dans `paper_state.json`.
- **Alpaca paper** : vrais prix du marché, ordres fictifs passés par l'API d'un vrai courtier.

---

## 5. Utilisation

```bash
# 1. Installer Python 3.10+ puis les dépendances
pip install -r requirements.txt

# 2. Lancer le backtest (écrit les graphiques et le rapport dans results/)
python run_backtest.py

# 3. Aperçu des ordres du mois avec le simulateur local
python run_paper.py

# 4. Brancher Alpaca paper
#    a. Créer un compte gratuit sur alpaca.markets (le paper trading suffit, aucun dépôt)
#    b. Dans le tableau de bord, en mode "Paper", générer une clé API
#    c. Copier .env.example en .env et y coller la clé et le secret
python run_paper.py --broker alpaca            # aperçu
python run_paper.py --broker alpaca --execute  # le dernier jour de bourse du mois
python check_stops.py                          # aperçu des règles de sortie des paris

# 5. (Optionnel) Rafraîchir les données historiques
python update_data.py
```

---

## 6. Structure du code

```
config.py            mes poches, leurs poids, les candidats, la poche paris, les frais
bot/data.py          lecture des prix ajustés, conversion en fin de mois
bot/strategy.py      les règles : momentum double par poche (v2/v3), tendance 10 mois (v1)
bot/backtest.py      simulation mois par mois et indicateurs (CAGR, Sharpe, drawdown...)
bot/broker.py        simulateur local et connecteur Alpaca paper
bot/report.py        rapport mensuel : performance vs SPY, positions, ordres
bot/stops.py         règles de sortie des paris
run_backtest.py      lance le backtest, les comparaisons et produit results/
run_paper.py         le bot mensuel (--auto pour le mode automatique)
check_stops.py       vérifie les règles de sortie des paris pendant la séance
.github/workflows/   l'automatisation GitHub Actions
update_data.py       met à jour data/ depuis Yahoo Finance
data/                prix mensuels ajustés jusqu'à oct. 2026 (source : Alpha Vantage)
results/             rapport et graphiques générés
```

**Choix techniques importants :**
- **Pas de regard vers le futur** : la décision du mois t n'utilise que les prix connus à la clôture du mois t, et s'applique au rendement du mois t+1.
- **Un titre n'est candidat qu'avec 12 mois d'historique** : pas de choix sur des données inexistantes.
- **Frais sur la rotation réelle** : les poids dérivent avec les prix pendant le mois ; on paie des frais sur l'écart entre les poids dérivés et les poids cibles.
- **Des références honnêtes** : le SPY (« le marché »), et surtout les mêmes thèmes détenus sans règle, pour isoler ce qu'apporte vraiment le bot par rapport à mes simples convictions.

---

## 7. Pistes d'amélioration

- Pondérer chaque titre selon sa volatilité (« inverse volatility ») plutôt qu'à parts égales.
- Ne rééquilibrer que si une position s'écarte de plus de 2-3 points de sa cible (moins de frais et d'impôts).
- Tester hors échantillon : choisir les règles sur 2008-2017, puis les juger sur 2018-2026 seulement.
- Ajouter des candidats japonais en robotique (Fanuc, Keyence via leurs ADR) ou d'autres thèmes (cybersécurité, uranium).
- Comparer avec un indice mondial (ACWI) en plus du SPY.

---

*Projet éducatif. Rien ici n'est un conseil en placement.*
