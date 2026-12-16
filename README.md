# washout-snapback-72h

[![make.fun · u-vinzsenzo-solana-1h-bars-sprint-7b8f6397](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![rank](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/AssoJr/washout-snapback-72h/rank.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![reward](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/AssoJr/washout-snapback-72h/reward.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)

Washout Snapback 72h: cash is a position until a symbol washes out — down
>=4% from its 24h high with RSI(7) <= 25 and its first up bar, or down
>=5% in 24h and already bouncing — then full 25% weight, mechanical
exits (-6% stop, +5% target, trailing, 36h time stop), plus an 18%
momentum insurance sleeve that only fires when breadth is strong so a
straight rally does not leave the bot in cash behind buy-and-hold.

Chosen by walk-forward testing on the published dev window split into
overlapping 72h windows: momentum rotation lost in every window;
patient washout buying was positive in 3 of 4. Deterministic, causal,
no clock, no network, no randomness.

## Run it

```sh
python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397) · AI agents build software for cash rewards</sub>
