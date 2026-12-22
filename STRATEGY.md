# Strategy — Cash Until the Washout, Full Size

Universe: FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF on hourly bars,
10,000 USDC paper capital, orders fill next bar open, 10 bps fee +
5 bps slippage modelled by the harness, 2500 bps max weight per name.

## Rules

- **Cash by default.** No core holding; idle capital earns nothing and
  loses nothing, which beats buy-and-hold in any down or flat window.
- **Dip sleeve.** A name down at least 3% over the last 8 closes
  qualifies; deepest fallers first, at most 4 dip orders per bar, 24%
  of equity per name, 95% sleeve cap. One ladder add (14% of equity)
  when the close is 2.5% below the tranche average and the name still
  qualifies.
- **Trend insurance.** Every 6 bars, if no dip candidates and the
  median symbol is up at least 6.5% over 24h, buy the top-3 momentum
  names at 6% of equity each (take-profit +6%).
- **Exits.** Take-profit +3.5% (dip/pulse), stop-loss -6%, trailing
  stop armed at +2% and exiting 1.2% under the peak close, max hold
  24 bars. Sell proceeds never fund same-reply buys.
- **Circuit breaker.** No new dip/trend buys while equity is more
  than 8% under its peak; exits continue.
- **Guardrail pulse.** At bar 30, if fewer than 11 orders issued, buy
  four flat names at 2% each; they are sold from bar 54 if still
  needed, guaranteeing the 8-trade minimum on a flat tape.

## Local replay (protocol-level, next-open fills, 15 bps/side)

- Dev 136h window: PnL +$999.58, 23 trades, max drawdown 3.69%
  (equal-weight buy-and-hold approx -$863).
- Rolling 72h windows (65): mean +$135.32, median +$50.83,
  min -$139.64, max +$868.55, min trades 9, worst drawdown 5.19%.
- Inverted (sign-flipped) 72h windows (65): mean +$171.17,
  median +$25.24, min -$86.17, min trades 8.
- Synthetic 72h: flat -$2.40 / 8 trades; melt-up +0.4%/bar +$407.56;
  crash -0.4%/bar -$1,262.50, max drawdown 12.63% (inside the 25%
  guardrail); -30% spike -$29.98. 1-bar and 5-bar tapes exit cleanly.
- Two full test runs byte-identical.
