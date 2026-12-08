# Trader behaviour analysis

A dealing desk has to decide, client by client, whether to **internalise** the client's flow or **hedge** it in the market. This notebook turns a MetaTrader 4 account statement into a behaviour profile that supports that decision.

## Why this notebook exists

**The problem.** On the dealing desk where I first built this, client accounts were reviewed by the dealers by reading the trade history line by line and I was as surprised as you are when I've seen that this analysis was done manually given the importance of risk management and the amount of information to process. There was no tool and no shared framework, so two dealers could read the same account differently. Reading several hundred trades by eye is slow and tiring, and it misses exactly the details that matter: a size that creeps up after losses, or a profit that comes from two lucky weeks.

**What I built.** A tool that measures every account the same way, in seconds, and shows the result as charts and one comparable row per trader. I used it daily. This repository is that analysis rebuilt from scratch on synthetic data (for data protection purpose). 

**What it changes for the desk.**

- **Same yardstick for every client.** The review no longer depends on who reads the account or how tired they are.
- **Patterns a list of trades hides.** Sizing after losses, leverage actually used, and how the profit is spread over time become visible at a glance.
- **A reasoned starting point.** Each account gets an indication (hedge, internalise, watch list) with the checks behind it. The dealer still decides.

## An example of what the eye misses

The account below ended the period slightly in profit, which is what a dealer sees first in a statement. Replayed at one fixed size (the account's own average lot), the same trades lose money. The profit exists only because this trader bets about three times bigger after every loss.

![Equity curve against the same trades at the account's average size](images/equity_vs_constant_size.png)

**Open the analysis:** [`trader_behaviour_analysis.ipynb`](trader_behaviour_analysis.ipynb) (GitHub displays it with its tables and static charts; the interactive dashboard in step 1.14 needs the notebook to be run locally).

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

## Stack

Python · pandas · NumPy · Matplotlib · Plotly · Jupyter
