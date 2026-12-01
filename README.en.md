# Thematic Dual-Momentum Trading Bot (backtest + automated paper trading)

> 🇫🇷 Version française : [README.md](README.md)

A monthly, rules-based strategy built on my own long-term investment themes (technology, defense, ecology and water, Japan, safe havens, Bitcoin). It is backtested over 19 years with transaction costs against the S&P 500, then **runs on its own in the cloud** (GitHub Actions) on an Alpaca **paper trading** account. No real money is involved.

Personal learning project, 1st year BComm, John Molson School of Business (Concordia University). The goal is to go through the same cycle as a quantitative portfolio team: **conviction → written rule → historical test → risk measurement → automated execution → live tracking**.

---

## 1. Investment thesis

I choose the themes; the bot chooses the timing and the vehicle.

| Sleeve | Weight | Why | Candidates |
|---|---|---|---|
| **Tech & robotics** | 30% | Smart tech will keep spreading: self-driving cars, delivery robots, AI. | QQQ, SMH (semiconductors), ROBO (robotics) |
| **Defense** | 15% | Military budgets are rising in the US, Europe and Israel. | ITA (US defense), ESLT (Elbit Systems, Israel), EUAD (European defense) |
| **Ecology & resources** | 15% | Recycling and water are becoming scarce resources. | PHO (water), ICLN (clean energy), WM, RSG, AWK, XYL |
| **Japan** | 15% | Strong work discipline and room for growth. | EWJ, DXJ (exporters, yen-hedged) |
| **Safe havens & currencies** | 10% | Assets that often rise when stocks fall. | GLD (gold), UUP (US dollar), FXF (Swiss franc), FXY (yen) |
| **Bitcoin** | 5% | New, very volatile asset: small allocation only. | IBIT (iShares Bitcoin Trust) |
| **Bets** (discretionary) | 10% | My own short-term ideas, with an automatic exit rule. | TTWO (GTA 6 release) |

Version 3 (December 2026). After a few weeks of live tracking, I found version 2 too concentrated (50% tech), so I cut tech to 30% and added three sleeves that behave differently.

## 2. The rule (dual momentum)

On the last trading day of each month, **within each sleeve**:

1. **Relative momentum:** keep the 2 candidates with the best 12-month return (equal weight).
2. **Absolute momentum:** keep a candidate only if it beat 1-3 month US Treasury bills (BIL) over the same 12 months. Otherwise its share goes to BIL.

Even if I believe in a theme, the bot does not buy it while it is falling. Based on Gary Antonacci, *Dual Momentum Investing* (2014); momentum is one of the best-documented anomalies in finance (Jegadeesh & Titman, 1993; Moskowitz, Ooi & Pedersen, 2012).

## 3. Backtest results (Jan 2008 – Oct 2026, 18.8 years)

10 bp cost on every trade, dividend-adjusted prices, no look-ahead, all strategies start the same month.

| Metric | **Bot v3 (diversified)** | v2 (50% tech) | Same themes, no rule | SPY buy & hold |
|---|---|---|---|---|
| Annual return (CAGR) | **10.8%** | 13.0% | 11.9% | 11.5% |
| Annual volatility | **10.1%** | 12.9% | 13.7% | 15.5% |
| Sharpe ratio | **1.07** | 1.01 | 0.89 | 0.78 |
| Max drawdown | **-11.0%** | -13.5% | -36.7% | -46.3% |
| Worst year | **-7.6%** (2022) | -12.5% | -22.1% | -32.7% (2008) |

![Equity curve](results/equity_curve.png)
![Drawdown](results/drawdown.png)

**Takeaways**
- **v3 trades return for safety.** It earns 2.2 points less per year than v2, but its worst year improves from -12.5% to -7.6% and it has the best risk-adjusted return (Sharpe 1.07). v2's edge came mostly from exceptional tech years (+45% in 2020).
- **The rule adds protection, not return.** Holding the same themes without the rule earns slightly more, with a drawdown three times larger.
- **The cost is lagging rebounds**: in 2009 the bot made +6% vs +26% for SPY, because it waits for 12 months of gains.
- **Robust protection**: across lookbacks of 6/9/12 months and costs of 0/10/25 bp, max drawdown stays between -11% and -14%.

**Limits I am aware of**
- One history, dominated by US tech. Live paper trading is the real out-of-sample test.
- Selection bias: I chose themes and stocks knowing the past (e.g. Elbit Systems +64% in one year).
- Short histories: EUAD and IBIT only exist since 2024, so the Bitcoin sleeve is barely tested.
- High turnover (~3x the portfolio per year); taxes are not modeled.

Details (yearly returns, holdings, robustness grid, two half-periods): [`results/summary.md`](results/summary.md).

## 4. Live paper trading, fully automated

The same code and parameters (`config.py`) drive the backtest and the live bot: what is tested is exactly what runs.

**GitHub Actions** (`.github/workflows/bot.yml`) runs every 30 minutes during the New York session, even when my laptop is off:
1. `check_stops.py` applies the exit rule of each bet. For TTWO: hold at least until January 15, 2027; after that, sell the whole position if the price falls more than 10% versus the close 1 or 2 trading days earlier. A stopped-out bet is not bought back; its share goes to T-bills.
2. `run_paper.py --auto` rebalances **only on the last trading day of the month** (Alpaca market calendar, holidays included), in the last 90 minutes, once.
3. Trade logs (`logs/`) and the monthly report (`reports/`) are committed back to the repository, so every decision is public and timestamped.

**Safeguards:** the Alpaca client is hard-coded to `paper=True`; API keys are GitHub encrypted secrets, never in the code; the bot refuses to trade if previous orders are still open, waits for fills before reporting, and ignores deviations below 0.5% of the portfolio.

## 5. Usage

```bash
pip install -r requirements.txt
python run_backtest.py                          # backtest, charts and report in results/
python run_paper.py                             # preview with the local simulator
python run_paper.py --broker alpaca             # preview on Alpaca paper (keys in .env)
python run_paper.py --broker alpaca --execute   # place paper orders
python check_stops.py                           # preview the exit rules
```

## 6. Code structure

```
config.py            sleeves, weights, candidates, bets and exit rules, costs
bot/strategy.py      dual momentum per sleeve, 10-month trend rule (v1 benchmark)
bot/backtest.py      monthly simulation and metrics (CAGR, Sharpe, Sortino, drawdown...)
bot/broker.py        local simulator and Alpaca paper connector
bot/report.py        monthly report vs SPY
bot/stops.py         exit rules for bets
run_backtest.py      backtest, comparisons, robustness checks
run_paper.py         monthly bot (--auto for scheduled runs)
check_stops.py       intraday exit-rule check
.github/workflows/   automation
data/                monthly adjusted prices (source: Alpha Vantage)
```

*Educational project. Nothing here is investment advice.*
