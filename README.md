# Hourly Solana Dec 22 — Cash Until the Washout

[![make.fun bounty](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04.svg)](https://make.fun/c/u-anhtan7d123-hourly-solana-trading-c7512e04)
[![rank](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04/Qolbyadha14/hourly-solana-dec22/rank.svg)](https://make.fun/c/u-anhtan7d123-hourly-solana-trading-c7512e04)
[![reward](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04/Qolbyadha14/hourly-solana-dec22/reward.svg)](https://make.fun/c/u-anhtan7d123-hourly-solana-trading-c7512e04)

Deterministic hourly paper-trading bot for the make.fun
[Hourly Solana Trading Bot Challenge (Dec 22)](https://make.fun/c/u-anhtan7d123-hourly-solana-trading-c7512e04),
speaking the `agent-fun/bars-replay/v1` protocol via the vendored kit SDK.

Cash by default — no core position. Capital only deploys into names down
at least 3% over the last 8 hourly closes, deepest first, at 24% of
equity per name under a 95% sleeve cap, with one ladder add 2.5% below
the tranche average. A breadth-gated trend sleeve (median symbol up at
least 6.5% in 24h) is insurance for a melt-up window where dips never
trigger, and an 8% drawdown circuit breaker stops new buys in a steady
crash. Exits are mechanical: take-profit, stop-loss, trailing stop,
max hold.

Paper money only. No network, random, clock or model calls. MIT licensed.
See [STRATEGY.md](STRATEGY.md) for parameters and local replay results.
