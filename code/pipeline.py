"""Run the whole pipeline: extract -> transform -> load.

    python code/pipeline.py

Output: cache/processed/games.parquet, one row per game with the home team's
pre-game price, the spread, and whether the home team won.
"""

import os

import pandas as pd

from kalshi import get_settled_games, get_price_history
from transform import make_games_table, pregame_price

OUTPUT_DIR = os.path.join("cache", "processed")
LEAGUES = ["nfl", "nba", "nhl"]


def build_league(league):
    """Extract and transform every finished game for one league."""
    # Extract: the list of finished games
    games = make_games_table(league, get_settled_games(league))
    print(f"[{league.upper()}] {len(games)} games. Getting prices...")

    prices, spreads = [], []
    for i, game in enumerate(games.to_dict("records"), start=1):
        try:
            # Extract: this game's hourly prices (saved in the cache)
            candles = get_price_history(league, game)
            # Transform: the price from before the game started
            price, spread = pregame_price(candles, game["close_time"], league)
        except Exception as error:   # one bad game shouldn't stop the whole run
            print(f"   skipped {game['ticker']}: {error}")
            price, spread = None, None
        prices.append(price)
        spreads.append(spread)
        if i % 100 == 0:
            print(f"   {i}/{len(games)} done")

    games["pregame_price"] = prices
    games["spread"] = spreads

    missing = games["pregame_price"].isna().sum()
    print(f"[{league.upper()}] done. {missing} games had no usable pre-game price.")
    return games.dropna(subset=["pregame_price"])


def main():
    all_games = pd.concat([build_league(league) for league in LEAGUES],
                          ignore_index=True)

    # Load: save the finished table for the dashboard
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, "games.parquet")
    all_games.to_parquet(path, index=False)
    print(f"\nSaved {len(all_games)} games to {path}")
    print(all_games.groupby("league")[["pregame_price", "home_won"]].mean().round(3))


if __name__ == "__main__":
    main()