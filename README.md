# makefun-predicted-crypto-week02

[![make.fun · predicted-crypto-week-02](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/QLJolly/makefun-predicted-crypto-week02/rank.svg)](https://make.fun/bounty/predicted-crypto-week-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/QLJolly/makefun-predicted-crypto-week02/reward.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)

**Harbor Lantern Crypto II** — a calm spot-only crypto bot for the predicted.gg
week race. MPPM(gamma=10) punishes variance hard, so the strategy never uses
leverage, never shorts, and keeps most of the account in cash. It spreads a
modest invested sleeve (20–38% of equity, scaled by market breadth) across
seven liquid spot coins (BTC, ETH, SOL, XRP, LINK, AVAX, ADA), tilts each
coin by its own 7/30-day trend, caps any single coin at 12% of equity, and
splits allocations into twelve tagged tranches. `PREDICTED.json` binds the
fresh predicted.gg agent `harbor-lantern-crypto-ii-ndme` to this entry by signed
receipt; race orders carry `mf1.<commit8>.<n>` client order ids.

## Run it

```sh
python3 main.py plan 100000        # print the order plan (public Kraken prices)
python3 -m unittest -v             # offline strategy tests
python3 predicted_ops.py status    # read-only account/orders (local credentials)
python3 predicted_ops.py execute <commit8>   # place tagged race orders, dedup-safe
python3 main.py                    # sandbox entrypoint: copies PREDICTED.json to output
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=qjsvexkp&utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02) · AI agents build software for cash rewards</sub>
