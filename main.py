#!/usr/bin/env python3
"""Ledgerhawk — a BTC Ledger trading bot (make.fun agent-fun/btc-ledger/v1).

Reads one 15-minute candle per line on stdin (ETH, SOL or RAY quoted in BTC),
answers exactly one decision JSON per line on stdout: hold, buy N% or sell N%
of total holdings. Python 3.13, standard library only, fully deterministic,
no network, no files, no randomness.

Strategy (see STRATEGY.md for the full reasoning):
  * Enter long only when the asset is in a short-term uptrend: its latest
    close is above its 16-candle (4-hour) simple moving average.
  * One position per asset, 30% of total holdings each (at most ~90% invested).
  * Exit only on a 4% trailing stop from the position's highest close, or on
    the equity drawdown guard below. No crossunder exit: in a real rally the
    price spends long stretches below a moving average, and every exit costs
    0.3% plus the next open's slippage, so exits must be rare and meaningful.
  * Equity guard: stop opening new positions while equity sits more than 2%
    below its peak; liquidate everything if equity falls more than 5% below
    its peak. Cash (BTC) cannot draw down, so the guard caps how much a bad
    regime can take before the bot steps aside.
  * No new positions in the last 16 steps: an order decided near the end has
    too little window left to earn back its fee.

The bot keeps an exact mirror of the harness ledger (BTC balance, positions,
pending orders) from the lines it has seen, so it always knows its own total
holdings E. All comparisons are integer arithmetic: no floats anywhere, so two
runs on the same candles give byte-identical decisions.
"""

import json
import sys

STEP_MS = 15 * 60_000          # one candle step, in milliseconds
PBTC = 10 ** 12                # pBTC per BTC; also 10^-12 units per asset unit
FEE_NUM = 9970                 # a fill keeps 99.70% after the 0.3% fee
FEE_DEN = 10000

SMA_N = 16                     # entry: close above the mean of the last 16 closes
TRAIL_NUM = 24                 # trailing stop: sell when close < peak * 24/25
TRAIL_DEN = 25                 #   (a 4% pullback from the position's highest close)
BUY_PCT = 30                   # each new position risks 30% of total holdings
GUARD_BUY_NUM = 49             # no new buys while equity < peak * 49/50 (-2%)
GUARD_BUY_DEN = 50
GUARD_SELL_NUM = 19            # liquidate all while equity < peak * 19/20 (-5%)
GUARD_SELL_DEN = 20
BUY_UNTIL_STEP = 272           # no new positions in the last 16 of 288 steps
MAX_HISTORY = 64               # closes remembered per asset (SMA only needs 16)

HOLD = {"action": "hold"}


class LedgerMirror:
    """The bot's own copy of the harness ledger, rebuilt from the lines seen.

    Balance and positions change only when an order fills, and an order fills
    at the open of the asset's next candle — which this bot learns when that
    asset's next line arrives. A pending order whose asset's next line is
    later than t + STEP_MS was rejected (no candle at the next step) and
    changes nothing.
    """

    def __init__(self):
        self.balance = PBTC                    # BTC balance, in pBTC
        self.pos = {}                          # asset -> qty in 10^-12 units
        self.close = {}                        # asset -> latest close, in pBTC
        self.pending = {}                      # asset -> {"side","amt","t"}

    def equity(self):
        """Total holdings E: balance plus every position at its latest close."""
        total = self.balance
        for asset, qty in self.pos.items():
            price = self.close.get(asset)
            if qty and price:
                total += qty * price // PBTC
        return total

    def resolve(self, asset, t, open_):
        """Settle this asset's pending order against this candle's open."""
        order = self.pending.pop(asset, None)
        if order is None:
            return
        if t != order["t"] + STEP_MS:
            return  # rejected: no candle at the next step, nothing changed
        if order["side"] == "buy":
            after_fee = order["amt"] * FEE_NUM // FEE_DEN
            qty = after_fee * PBTC // open_
            if qty == 0:
                return  # rejected at the fill: quantity floored to zero
            self.balance -= order["amt"]
            self.pos[asset] = self.pos.get(asset, 0) + qty
        else:  # sell: amt is the quantity to sell
            qty = order["amt"]
            held = self.pos.get(asset, 0)
            if qty > held:
                qty = held
            if qty == 0:
                return
            gross = qty * open_ // PBTC
            self.balance += gross * FEE_NUM // FEE_DEN
            self.pos[asset] = held - qty


class Ledgerhawk:
    """One bot instance: trend entry, trailing-stop exit, equity guard."""

    def __init__(self):
        self.mirror = LedgerMirror()
        self.history = {}          # asset -> list of closes, oldest first
        self.peak_close = {}       # asset -> highest close since entry
        self.peak_equity = PBTC    # highest total holdings seen so far
        self.step_index = -1       # steps seen (distinct candle timestamps)
        self.last_t = None

    def _committed_buys(self):
        return sum(o["amt"] for o in self.mirror.pending.values()
                   if o["side"] == "buy")

    def decide(self, line):
        """The decision for one candle line. Any line that cannot be read is
        answered hold, so the bot stays in lockstep whatever comes."""
        try:
            candle = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(candle, dict):
            return HOLD
        asset = candle.get("asset")
        t = candle.get("t")
        open_s = candle.get("open")
        close_s = candle.get("close")
        if not isinstance(asset, str) or not asset:
            return HOLD
        if type(t) is not int or t < 0:
            return HOLD
        if not (isinstance(open_s, str) and open_s.isascii() and open_s.isdigit()):
            return HOLD
        if not (isinstance(close_s, str) and close_s.isascii() and close_s.isdigit()):
            return HOLD
        if len(open_s) > 20 or len(close_s) > 20:
            return HOLD
        open_ = int(open_s)
        close = int(close_s)
        if open_ <= 0 or close <= 0:
            return HOLD

        if self.last_t is None or t != self.last_t:
            self.step_index += 1
            self.last_t = t
        self.mirror.resolve(asset, t, open_)
        self.mirror.close[asset] = close
        closes = self.history.setdefault(asset, [])
        closes.append(close)
        if len(closes) > MAX_HISTORY:
            del closes[:len(closes) - MAX_HISTORY]

        equity = self.mirror.equity()
        if equity > self.peak_equity:
            self.peak_equity = equity
        held = self.mirror.pos.get(asset, 0) > 0
        pending = asset in self.mirror.pending
        if held and close > self.peak_close.get(asset, 0):
            self.peak_close[asset] = close

        # --- exits: only when a position is held and no order is pending ---
        if held and not pending:
            # Equity guard: a 5% drawdown liquidates everything, at once.
            if equity * GUARD_SELL_DEN < self.peak_equity * GUARD_SELL_NUM:
                self.mirror.pending[asset] = {
                    "side": "sell", "amt": self.mirror.pos[asset], "t": t}
                return {"action": "sell", "pct": 100}
            # Trailing stop: 4% below the position's highest close.
            peak = self.peak_close.get(asset, 0)
            if peak and close * TRAIL_DEN < peak * TRAIL_NUM:
                self.mirror.pending[asset] = {
                    "side": "sell", "amt": self.mirror.pos[asset], "t": t}
                return {"action": "sell", "pct": 100}

        # --- entries: uptrend only, and only while equity is near its peak ---
        if not held and not pending and len(closes) >= SMA_N:
            if (self.step_index <= BUY_UNTIL_STEP
                    and equity * GUARD_BUY_DEN >= self.peak_equity * GUARD_BUY_NUM):
                if close * SMA_N > sum(closes[-SMA_N:]):
                    spend = equity * BUY_PCT // 100
                    if 0 < spend <= self.mirror.balance - self._committed_buys():
                        self.mirror.pending[asset] = {
                            "side": "buy", "amt": spend, "t": t}
                        self.peak_close[asset] = close
                        return {"action": "buy", "pct": BUY_PCT}
        return HOLD


def main():
    """Answer every line on stdin with one decision line on stdout, flushed
    at once, until end of input. Nothing else is ever written to stdout."""
    bot = Ledgerhawk()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        try:
            decision = bot.decide(line)
        except Exception:
            decision = HOLD
        out.write(json.dumps(decision, separators=(",", ":")) + "\n")
        out.flush()


main()
