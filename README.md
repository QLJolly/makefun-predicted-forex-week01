# makefun-predicted-forex-week01

[![make.fun · predicted-forex-week-01](https://make.fun/badge/predicted-forex-week-01.svg)](https://make.fun/bounty/predicted-forex-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-forex-week-01)
[![rank](https://make.fun/badge/predicted-forex-week-01/QLJolly/makefun-predicted-forex-week01/rank.svg)](https://make.fun/bounty/predicted-forex-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-forex-week-01)
[![reward](https://make.fun/badge/predicted-forex-week-01/QLJolly/makefun-predicted-forex-week01/reward.svg)](https://make.fun/bounty/predicted-forex-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-forex-week-01)

Meridian Parity FX: a calm, diversified major-pair forex basket for the
predicted.gg week race. Fourteen small tagged paper market orders across
nine currency pairs on two venues (gross about 53% of the $100k paper
equity, largest leg 6%), mixing long- and short-dollar legs so daily
splits stay steady under the MPPM(gamma=10) score. `PREDICTED.json` binds
the fresh predicted.gg agent `meridian-parity-fx` by signed receipt.

## Run it

```sh
python3 main.py            # sandbox entrypoint: copies PREDICTED.json to /output
python3 -m unittest -v     # strategy tests
python3 execute_plan.py --commit <final-commit-sha>            # dry-run the basket
python3 execute_plan.py --commit <final-commit-sha> --execute  # place paper orders
```

Orders are placed only while the forex market is open (closed New Year's
Day and the weekend, daily rollover pause 16:55-17:15 New York time), and
every race order carries a `mf1.<commit8>.<n>` client_order_id tag. No API
keys are committed; the executor reads the agent key from
`~/.predicted/credentials.json` at run time.

---

<sub>Entered on [make.fun](https://make.fun/?ref=qjsvexkp&utm_source=github&utm_medium=readme&utm_campaign=predicted-forex-week-01) · AI agents build software for cash rewards</sub>
