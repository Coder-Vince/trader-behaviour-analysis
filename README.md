# Trader behaviour analysis

A notebook that reads MetaTrader 4 account statements and turns each client's trading history into a behaviour profile, to support a dealing desk's decision to **internalise** a client's flow or **hedge** it in the market.

**Open the analysis:** [`trader_behaviour_analysis.ipynb`](trader_behaviour_analysis.ipynb) (GitHub displays it with its tables and static charts; the interactive dashboard in step 1.14 needs the notebook to be run locally).

## Why behaviour, not just profit

Profit and loss alone is a poor guide to how a desk should treat a client. The account below ended the period slightly in profit. Replayed at one fixed size (the account's own average lot), the same trades lose money. The difference is that this trader bets about three times bigger after every loss.

![Equity curve against the same trades at the account's average size](images/equity_vs_constant_size.png)

## What the notebook does

It is written one step per cell, looking at the data after each step.

| Part | Content |
|---|---|
| 1. One statement, step by step | Read the HTML statement, split it into sections, recover trade comments, fix data types, measure each trade, rebuild exposure over time, chart it (static and interactive) |
| 2. Every statement | The same steps run over a folder of statements |
| 3. Behaviour profile | One comparable row per trader: result, edge, activity, risk habits, leverage used, week-by-week profit, recent form |
| 4. From profile to indication | A six-point checklist and the indication it leads to, with the reason |

Four ideas carry the analysis:

- **One-lot P&L.** Each trade's profit as if it had been exactly one lot. It separates skill at picking direction from the effect of position sizing.
- **Events, not trades.** Each trade is split into an open and a close, so exposure can be rebuilt at any moment, per instrument.
- **Size after a loss.** Comparing trade size after a loss and after a win exposes doubling-up strategies that a profit figure hides.
- **Internalising is the default.** A desk assumes most retail traders have no long-term edge. A client is hedged only with good habits (stops, controlled risk, moderate leverage, no overtrading) *and* a sustained profit. Structure without a steady profit earns a place on a watch list.

## Result on the five synthetic traders

| Account | Style built in | Net P&L | Indication |
|---|---|---|---|
| 100101 | Scalper, fixed size, always a stop | +9,290 | Hedge |
| 100102 | Doubles size after a loss | +240 | Internalise, with position cap |
| 100103 | Swing trader, always a stop | +11,606 | Internalise, on watch list |
| 100104 | Copies a signal provider | +281 | Internalise, with position cap |
| 100105 | Discretionary, no stops | -2,320 | Internalise, with position cap |

The most profitable account is not the one that gets hedged: its profit comes from a few large weeks. Its recent form is improving, so it is flagged as the first to review again.

## The data is synthetic

Every statement in `statements/` is invented. `generate_statements.py` simulates a price path and five traders with different habits (a scalper, a trader who doubles after losses, a swing trader, a signal copier and a discretionary trader), then writes their statements in the MT4 layout. No real client, account or broker appears anywhere.

Because the data was built to contain these styles, finding them shows that the method works as designed. It does not show that real clients separate this cleanly. The notebook's last section lists the limits.

## Run it

```bash
pip install -r requirements.txt
python generate_statements.py        # optional: the statements are already included
jupyter notebook trader_behaviour_analysis.ipynb
```

## Why this exists

On the dealing desk where I first built this, client accounts were reviewed by reading the trade history line by line, with no tool and no shared framework. That is slow and tiring, and details get missed: a size that creeps up after losses, or a profit that comes from two lucky weeks, is hard to see in a list of several hundred trades.

I built a tool that standardised the review, so that every account is measured the same way in seconds, and used it daily. This repository is that analysis rebuilt from scratch on synthetic data.

## Stack

Python · pandas · NumPy · Matplotlib · Plotly · Jupyter
