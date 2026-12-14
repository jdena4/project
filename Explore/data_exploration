"""Data exploration: check what Kalshi's API gives us before building the pipeline.

Project goal: when a betting market says a team has a 70% chance to win,
does that team actually win about 70% of the time? Kalshi contracts pay $1
if a team wins, so a price of $0.62 means the market gives that team a 62%
chance. This file makes sure the data needed to answer that question exists.

What this file checks:
1. Do Kalshi's game-winner market codes exist for the NFL, NBA and NHL
   (KXNFLGAME, KXNBAGAME, KXNHLGAME)?
2. For a few finished NHL games, can we see which team the contract was for,
   whether that team won ("yes"/"no"), and when the market closed?
3. Can we get the hour-by-hour price history for a game, so we can find the
   price from just BEFORE the game started (not the final ~$1 or ~$0 price)?
4. Where does Kalshi's "historical" archive start, so we know whether older
   games have to be pulled from a separate endpoint?

Nothing is saved here. It only prints what the API sends back.
"""

from pprint import pprint

import pandas as pd
import requests

BASE = "https://external-api.kalshi.com/trade-api/v2"

# 1. Do the series exist?
print("=== 1. Series ===")
for series in ["KXNFLGAME", "KXNBAGAME", "KXNHLGAME"]:
    r = requests.get(f"{BASE}/series/{series}", timeout=30)
    print(series, r.status_code, r.json().get("series", {}).get("title"))

# 2. One page of settled NHL game markets
print("\n=== 2. Settled NHL markets ===")
r = requests.get(f"{BASE}/markets",
                 params={"series_ticker": "KXNHLGAME", "status": "settled", "limit": 4},
                 timeout=30)
print("status code:", r.status_code)
data = r.json()
markets = data.get("markets", [])
print(len(markets), "markets, next cursor present:", bool(data.get("cursor")))
for m in markets:
    print(m.get("ticker"), "| result:", m.get("result"),
          "| close:", m.get("close_time"), "| settled:", m.get("settlement_ts"))
print("\nAll fields on one market:")
print(sorted(markets[0].keys()) if markets else "none")

# 3. Hourly candles for the first market
print("\n=== 3. Candles ===")
if markets:
    m = markets[0]
    end = int(pd.Timestamp(m.get("settlement_ts") or m["close_time"]).timestamp())
    r = requests.get(f"{BASE}/series/KXNHLGAME/markets/{m['ticker']}/candlesticks",
                     params={"start_ts": end - 24 * 3600, "end_ts": end,
                             "period_interval": 60},
                     timeout=30)
    print("status code:", r.status_code)
    candles = r.json().get("candlesticks", [])
    print(len(candles), "candles; the last one:")
    pprint(candles[-1] if candles else r.json())

# 4. Where does "live" data end and "historical" begin?
print("\n=== 4. Historical cutoff ===")
pprint(requests.get(f"{BASE}/historical/cutoff", timeout=30).json())
# 6. Do NBA and NFL games look the same as NHL games?
print("\n=== 6. Other leagues ===")
for series in ["KXNBAGAME", "KXNFLGAME"]:
    r = requests.get(f"{BASE}/markets",
                     params={"series_ticker": series, "status": "settled", "limit": 4},
                     timeout=30)
    print(f"\n{series} (status code {r.status_code})")
    for m in r.json().get("markets", []):
        print(m.get("ticker"), "| result:", m.get("result"), "| close:", m.get("close_time"))