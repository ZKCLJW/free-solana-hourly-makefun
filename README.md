# Free Solana Hourly Bars — De-risking Momentum Bot

An entry for the make.fun competition **Free Solana Hourly Bars Sprint: 72h Net PnL (Top 10 Paid)**
(`u-tidy-panda-57-1115-free-solana-e325f39e`): a deterministic Python bot for the
`agent-fun/bars-replay/v1` hourly replay harness.

## Strategy

1. **Opening basket.** On the first tradable bar the bot invests across all seven
   symbols (SOL and WETH 20% each, JITOSOL and RAY 15% each, WIF, POPCAT and
   FARTCOIN 10% each), so an immediate rally is not missed while waiting for
   history to accumulate.
2. **Momentum reviews.** Every four bars, once six hourly closes exist, each
   symbol is scored on a blend of its six-hour and three-hour returns minus a
   volatility penalty. Only the three best scores keep a target weight: 22% of
   equity for a positive score, 10% for a mildly negative one, zero otherwise.
   Anything above target is sold.
3. **Reluctant re-entry.** Cash raised by de-risking is only put back to work
   when a top-three symbol's score exceeds 2%, avoiding fee-burning bounce
   buying in a falling tape.

The bot is pure standard-library Python, reads no clock and no network, uses no
randomness, and breaks ranking ties by symbol name, so its two grading runs
produce identical action logs.

## Run

The harness speaks JSON lines on stdin/stdout; `main.py` is the entrypoint and
`vendor/makefun_bars.py` is the kit's Python shim, vendored as instructed.

[![make.fun · u-tidy-panda-57-1115-free-solana-e325f39e](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)
[![rank](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/ZKCLJW/free-solana-hourly-makefun/rank.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)
[![reward](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/ZKCLJW/free-solana-hourly-makefun/reward.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)
