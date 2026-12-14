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


if __name__ == "__main__":
    # Quick test: run this file by itself to see how many games we get per league.
    for league in ["nfl", "nba", "nhl"]:
        games = get_settled_games(league)
        recent = sum(1 for g in games if g["source"] == "recent")
        print(f"\n{league.upper()} contracts since season start: {len(games)} "
              f"({recent} recent, {len(games) - recent} historical)")
        print("  Earliest:", min(g["close_time"] for g in games))
        print("  Latest:  ", max(g["close_time"] for g in games))