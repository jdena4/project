"""Extract step: download finished games from Kalshi.

Kalshi's market data is public, so no API key is needed.
Every answer is saved in cache/kalshi/ by get_json (see http_cache.py).
"""

import os

import pandas as pd

from http_cache import get_json

BASE_URL = "https://external-api.kalshi.com/trade-api/v2"
CACHE_DIR = os.path.join("cache", "kalshi")

# Kalshi's code for each league's "who wins this game" markets
SERIES = {
    "nfl": "KXNFLGAME",
    "nba": "KXNBAGAME",
    "nhl": "KXNHLGAME",
}

# First day of each league's 2026-27 regular season.
# Using these instead of one date for all leagues means we get every
# regular-season game and skip preseason games.
SEASON_START = {
    "nfl": "2026-09-09",
    "nba": "2026-10-20",
    "nhl": "2026-09-29",
}

MAX_PAGES = 50  # safety stop so a mistake can't make us download forever


def get_all_pages(url, params, name):
    """Download every page of results and return all the markets in one list.

    Kalshi sends up to 1,000 markets per page. When there are more, its answer
    includes a "cursor" (a bookmark). We send the cursor back to get the next
    page, and stop when no cursor comes back.
    """
    markets = []
    cursor = ""
    for page in range(1, MAX_PAGES + 1):
        params["cursor"] = cursor
        cache_path = os.path.join(CACHE_DIR, f"{name}_page{page}.json")
        data = get_json(url, params=params, cache_path=cache_path)
        markets.extend(data.get("markets", []))
        cursor = data.get("cursor", "")
        if not cursor:
            break
    return markets


def get_settled_games(league, since=None):
    """Return every finished game-winner market for a league since `since`.

    If no date is given, use the start of that league's regular season.
    Checks both places Kalshi stores games: recent games, and older games
    that were moved to the "historical" section.
    """
    if since is None:
        since = SEASON_START[league]

    series = SERIES[league]
    since_ts = int(pd.Timestamp(since, tz="UTC").timestamp())  # date -> seconds

    # 1. Recent games
    recent = get_all_pages(
        f"{BASE_URL}/markets",
        {"series_ticker": series, "status": "settled",
         "min_close_ts": since_ts, "limit": 1000},
        name=f"{league}_recent",
    )
    for m in recent:
        m["source"] = "recent"

    # 2. Older games in the historical section
    try:
        older = get_all_pages(
            f"{BASE_URL}/historical/markets",
            {"series_ticker": series, "limit": 1000},
            name=f"{league}_historical",
        )
    except Exception as error:
        print(f"  could not get historical {league} games: {error}")
        older = []
    for m in older:
        m["source"] = "historical"

    # 3. Combine and keep only the games we want.
    # Using a dictionary keyed by ticker means a game that shows up in both
    # places is only kept once.
    games = {}
    for m in older + recent:
        if (m.get("ticker", "").startswith(series)
                and m.get("result") in ("yes", "no")
                and m.get("close_time", "") >= since):
            games[m["ticker"]] = m
    return list(games.values())

def get_price_history(league, market):
    """Return the hour-by-hour prices ("candles") for one contract.

    Covers the 24 hours before the market closed (the game ended), which
    includes the price from before the game started.
    Older games keep their prices in the historical section, so we ask
    whichever section the game came from.
    """
    ticker = market["ticker"]
    end_ts = int(pd.Timestamp(market["close_time"]).timestamp())
    start_ts = end_ts - 24 * 60 * 60  # 24 hours earlier, in seconds

    if market["source"] == "historical":
        url = f"{BASE_URL}/historical/markets/{ticker}/candlesticks"
    else:
        url = f"{BASE_URL}/series/{SERIES[league]}/markets/{ticker}/candlesticks"

    cache_path = os.path.join(CACHE_DIR, "prices", f"{ticker}.json")
    data = get_json(url,
                    params={"start_ts": start_ts, "end_ts": end_ts,
                            "period_interval": 60},  # 60 = one candle per hour
                    cache_path=cache_path)
    candles = data.get("candlesticks", [])

    # The historical section labels prices "close" instead of "close_dollars".
    # Copy them over to the same label so the rest of the pipeline only
    # ever has to look for "close_dollars".
    for candle in candles:
        for part in ["price", "yes_bid", "yes_ask"]:
            values = candle.get(part) or {}
            if "close_dollars" not in values and "close" in values:
                values["close_dollars"] = values["close"]
    return candles

if __name__ == "__main__":
    # Quick test: for each league, get the price history for one recent
    # and one historical game.
    for league in ["nfl", "nba", "nhl"]:
        games = get_settled_games(league)
        for source in ["recent", "historical"]:
            game = next((g for g in games if g["source"] == source), None)
            if game is None:
                print(f"\n{league.upper()} {source.upper()}: no games in this section, skipping")
                continue
            candles = get_price_history(league, game)
            print(f"\n{league.upper()} {source.upper()}: {game['ticker']} (result: {game['result']})")
            print(f"  {len(candles)} hourly prices. The last 5 hours:")
            for c in candles[-5:]:
                hour = (pd.Timestamp(c["end_period_ts"], unit="s", tz="UTC")
                        .tz_convert("America/New_York").strftime("%b %d %I:%M %p ET"))
                print(f"    {hour}   price: {c['price'].get('close_dollars')}")