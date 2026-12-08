"""
Generate synthetic MT4-style account statements.

Every trader, account number, price and trade produced here is invented.
The script simulates a price path per instrument, then lets five traders with
different habits trade on it, and writes one HTML statement per trader in the
layout MetaTrader 4 uses for its "Detailed Statement" export.

Run:  python generate_statements.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 7
rng = np.random.default_rng(SEED)
OUT = Path("statements")
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------- price paths
# One price per minute, Monday to Friday, over about three months.
minutes = pd.date_range("2026-08-03", "2026-10-30 23:59", freq="min")
minutes = minutes[minutes.dayofweek < 5]

INSTRUMENTS = {
    # name: start price, volatility per minute, contract size, spread, decimals, swap long/short per lot per night
    "xauusd": dict(start=2650.0, vol=0.00028, contract=100, spread=0.25, digits=2, swap=(-6.5, 1.2)),
    "eurusd": dict(start=1.0850, vol=0.00011, contract=100_000, spread=0.00012, digits=5, swap=(-7.0, 2.0)),
}
PRICES = {}
for name, spec in INSTRUMENTS.items():
    steps = rng.normal(0, spec["vol"], len(minutes))
    PRICES[name] = spec["start"] * np.exp(np.cumsum(steps))
    spec["unit"] = spec["start"] * 0.0004          # a "typical small move", used to size stops and targets

TRADING_MINUTES = np.where((minutes.hour >= 6) & (minutes.hour < 21))[0]


def simulate_trade(symbol, i_open, direction, lots, tp=None, sl=None, max_hold=60, stop_out=None):
    """Open at minute i_open and walk forward until target, stop, stop-out or time limit."""
    spec, px = INSTRUMENTS[symbol], PRICES[symbol]
    u = spec["unit"]
    open_price = px[i_open] + direction * spec["spread"] / 2          # pay half the spread on the way in
    end = min(i_open + max_hold, len(px) - 1)
    path = px[i_open + 1:end + 1]
    move = direction * (path - open_price)
    exit_idx, reason = len(path) - 1, ""
    hits = []
    if tp is not None:
        h = np.argmax(move >= tp * u) if (move >= tp * u).any() else None
        if h is not None: hits.append((h, "[tp]"))
    if sl is not None:
        h = np.argmax(move <= -sl * u) if (move <= -sl * u).any() else None
        if h is not None: hits.append((h, "[sl]"))
    if stop_out is not None:
        h = np.argmax(move <= -stop_out * u) if (move <= -stop_out * u).any() else None
        if h is not None: hits.append((h, "so"))
    if hits:
        exit_idx, reason = min(hits)
    i_close = i_open + 1 + exit_idx
    close_price = px[i_close] - direction * spec["spread"] / 2
    profit = direction * (close_price - open_price) * lots * spec["contract"]
    nights = (minutes[i_close].normalize() - minutes[i_open].normalize()).days
    swap = nights * lots * spec["swap"][0 if direction == 1 else 1]
    return dict(symbol=symbol, i_open=i_open, i_close=i_close, type="buy" if direction == 1 else "sell",
                lots=round(lots, 2), open_price=open_price, close_price=close_price,
                sl=(open_price - direction * sl * u) if sl else 0.0,
                tp=(open_price + direction * tp * u) if tp else 0.0,
                profit=round(profit, 2), swap=round(swap, 2), reason=reason)


def informed_direction(symbol, i, horizon, skill):
    """Pick the direction the market will go over `horizon` minutes with probability `skill`."""
    px = PRICES[symbol]
    future = np.sign(px[min(i + horizon, len(px) - 1)] - px[i]) or 1
    return int(future if rng.random() < skill else -future)


# ------------------------------------------------------------------- traders
def scalper():
    """Hundreds of trades held for a few minutes, fixed size, tight stop and target."""
    trades = []
    for i in np.sort(rng.choice(TRADING_MINUTES[:-20], 900, replace=False)):
        d = informed_direction("xauusd", i, 3, 0.68)
        trades.append(simulate_trade("xauusd", i, d, 1.0, tp=0.9, sl=1.1, max_hold=6))
    return trades


def martingale():
    """Small target, no stop order, and the size doubles after every loss."""
    trades, lots, i = [], 0.10, TRADING_MINUTES[0]
    while i < len(minutes) - 3000 and len(trades) < 260:
        d = int(rng.choice([-1, 1]))
        t = simulate_trade("xauusd", i, d, lots, tp=3.0, max_hold=2880, stop_out=6)
        t["reason"] = "" if t["reason"] == "so" else t["reason"]      # the loser is closed by hand
        trades.append(t)
        lots = 0.10 if t["profit"] > 0 else min(lots * 2, 3.2)
        i = t["i_close"] + int(rng.integers(20, 400))
    return trades


def swing_trader():
    """Few trades held for hours or days, always with a stop and a wider target."""
    trades = []
    for i in np.sort(rng.choice(TRADING_MINUTES[:-4500], 120, replace=False)):
        d = informed_direction("xauusd", i, 900, 0.60)
        trades.append(simulate_trade("xauusd", i, d, 0.5, tp=28, sl=12, max_hold=4320))
    return trades


def signal_copier():
    """Copies a signal provider: trades at set times, small target, distant stop, size creeping up."""
    trades, days = [], pd.unique(minutes.normalize())
    for n, day in enumerate(days):
        for hh, mm in [(14, 0), (16, 45)]:
            if rng.random() < 0.15:
                continue
            i = int(np.searchsorted(minutes, day + pd.Timedelta(hours=hh, minutes=mm)))
            if i >= len(minutes) - 400:
                continue
            lots = 0.30 + 0.30 * n / len(days)
            t = simulate_trade("xauusd", i, int(rng.choice([-1, 1])), lots, tp=3.4, sl=20, max_hold=300)
            t["reason"] = "copy" + t["reason"]
            trades.append(t)
    return trades


def discretionary():
    """Takes profits quickly, lets losses run, and trades bigger after a couple of wins."""
    trades, wins = [], 0
    for i in np.sort(rng.choice(TRADING_MINUTES[:-1000], 300, replace=False)):
        symbol = "eurusd" if rng.random() < 0.3 else "xauusd"
        d = informed_direction(symbol, i, 60, 0.47)
        lots = 0.20 * (1.5 if wins >= 2 else 1.0)
        t = simulate_trade(symbol, i, d, lots, tp=4.0, max_hold=720, stop_out=18)
        t["reason"] = ""                       # a manual close leaves no comment on the statement
        wins = wins + 1 if t["profit"] > 0 else 0
        trades.append(t)
    return trades


TRADERS = [
    (100101, "Synthetic Trader A", 30_000, scalper),
    (100102, "Synthetic Trader B", 5_000, martingale),
    (100103, "Synthetic Trader C", 30_000, swing_trader),
    (100104, "Synthetic Trader D", 3_000, signal_copier),
    (100105, "Synthetic Trader E", 5_000, discretionary),
]


# --------------------------------------------------------------- HTML output
def money(x):
    """MT4 writes thousands with a space: 1 234.56"""
    return f"{x:,.2f}".replace(",", " ")


def stamp(i):
    return minutes[i].strftime("%Y.%m.%d %H:%M") + f":{int(rng.integers(0, 60)):02d}"


def write_statement(account, name, deposit, trades, first_ticket):
    rows, ticket = [], first_ticket
    start = minutes[max(min(t["i_open"] for t in trades) - 30, 0)].strftime("%Y.%m.%d %H:%M:%S")
    rows.append(f'<tr align=right><td>{ticket}</td><td class=msdate nowrap>{start}</td><td>balance</td>'
                f'<td colspan=10 align=left>Deposit</td><td class=mspt>{money(deposit)}</td></tr>')
    for n, t in enumerate(sorted(trades, key=lambda t: t["i_open"])):
        ticket += int(rng.integers(3, 900))
        d = INSTRUMENTS[t["symbol"]]["digits"]
        comment = t["reason"]
        if comment.startswith("copy"):
            comment = f"copy #{ticket - 4}/0" + comment[4:]
        if comment == "so":
            comment = f"so: {rng.uniform(44, 50):.1f}%/{rng.uniform(5, 150):.1f}/{rng.uniform(12, 310):.1f}"
        title = f' title="{comment}"' if comment else ""
        rows.append(
            f'<tr align=right><td{title}>{ticket}</td><td class=msdate nowrap>{stamp(t["i_open"])}</td>'
            f'<td>{t["type"]}</td><td>{t["lots"]:.2f}</td><td>{t["symbol"]}</td>'
            f'<td>{t["open_price"]:.{d}f}</td><td>{t["sl"]:.{d}f}</td><td>{t["tp"]:.{d}f}</td>'
            f'<td class=msdate nowrap>{stamp(t["i_close"])}</td><td>{t["close_price"]:.{d}f}</td>'
            f'<td class=mspt>0.00</td><td class=mspt>0.00</td><td class=mspt>{money(t["swap"])}</td>'
            f'<td class=mspt>{money(t["profit"])}</td></tr>')
        if comment:                                # MT4 repeats the comment on a row of its own
            rows.append(f'<tr align=right><td colspan=10>&nbsp;</td><td colspan=4>{comment}</td></tr>')
        if n % 37 == 20:                           # an occasional pending order that never filled
            ticket += int(rng.integers(3, 900))
            p = t["close_price"] * 1.004
            rows.append(
                f'<tr align=right><td title="cancelled">{ticket}</td><td class=msdate nowrap>{stamp(t["i_close"])}</td>'
                f'<td>sell limit</td><td>{t["lots"]:.2f}</td><td>{t["symbol"]}</td><td>{p:.{d}f}</td>'
                f'<td>{0:.{d}f}</td><td>{0:.{d}f}</td><td class=msdate nowrap>{stamp(min(t["i_close"] + 25, len(minutes) - 1))}</td>'
                f'<td>{t["close_price"]:.{d}f}</td><td colspan=4>cancelled</td></tr>')
    closed = sum(t["profit"] + t["swap"] for t in trades)
    html = f"""<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01//EN" "http://www.w3.org/TR/html4/strict.dtd">
<html><head><title>Statement: {account} - {name}</title></head>
<body><div align=center>
<div style="font: 20pt Times New Roman"><b>Synthetic Broker Ltd</b></div><br>
<table cellspacing=1 cellpadding=3 border=0>
<tr align=left><td colspan=2><b>Account: {account}</b></td><td colspan=5><b>Name: {name}</b></td>
<td colspan=2><b>Currency: USD</b></td><td colspan=2><b>Leverage: 1:100</b></td>
<td colspan=3 align=right><b>2026 October 31, 09:00</b></td></tr>
<tr align=left><td colspan=14><b>Closed Transactions:</b></td></tr>
<tr align=center bgcolor="#C0C0C0"><td>Ticket</td><td nowrap>Open Time</td><td>Type</td><td>Volume</td><td>Item</td>
<td>Price</td><td>S / L</td><td>T / P</td><td nowrap>Close Time</td><td>Price</td><td>Commission</td><td>Taxes</td><td>Swap</td><td>Profit</td></tr>
{chr(10).join(rows)}
<tr align=right><td colspan=12 align=right><b>Closed P/L:</b></td><td colspan=2 align=right class=mspt><b>{money(closed)}</b></td></tr>
<tr align=left><td colspan=14><b>Open Trades:</b></td></tr>
<tr align=center bgcolor="#C0C0C0"><td>Ticket</td><td nowrap>Open Time</td><td>Type</td><td>Volume</td><td>Item</td>
<td>Price</td><td>S / L</td><td>T / P</td><td>&nbsp;</td><td>Price</td><td>Commission</td><td>Taxes</td><td>Swap</td><td>Profit</td></tr>
<tr align=right><td colspan=13 align=center>No transactions</td></tr>
<tr align=left><td colspan=14><b>Working Orders:</b></td></tr>
<tr align=right><td colspan=13 align=center>No transactions</td></tr>
<tr align=left><td colspan=14><b>Summary:</b></td></tr>
<tr align=right><td colspan=2><b>Deposit/Withdrawal:</b></td><td colspan=2 class=mspt><b>{money(deposit)}</b></td><td colspan=10>&nbsp;</td></tr>
<tr align=right><td colspan=2><b>Closed Trade P/L:</b></td><td colspan=2 class=mspt><b>{money(closed)}</b></td><td colspan=10>&nbsp;</td></tr>
<tr align=right><td colspan=2><b>Balance:</b></td><td colspan=2 class=mspt><b>{money(deposit + closed)}</b></td><td colspan=10>&nbsp;</td></tr>
</table></div></body></html>
"""
    (OUT / f"Statement_{account}.htm").write_text(html, encoding="utf-8")
    return ticket


if __name__ == "__main__":
    ticket = 5_000_000
    for account, name, deposit, strategy in TRADERS:
        trades = strategy()
        ticket = write_statement(account, name, deposit, trades, ticket) + 1000
        pnl = sum(t["profit"] + t["swap"] for t in trades)
        print(f"{account}  {name:<20} {len(trades):>4} trades   closed P/L {pnl:>12,.2f}")
