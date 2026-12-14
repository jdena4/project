"""Transform step: turn Kalshi's raw data into clean tables with pandas."""

import pandas as pd


def parse_game_ticker(ticker):
    """Split a Kalshi game ID into its parts.

    "KXNHLGAME-26DEC13TBSTL-TB" ->
        {"game_date": 2026-12-13, "away": "TB", "home": "STL", "team": "TB"}

    The two teams are listed away team first, then home team.
    The last part is the team this contract pays out on.
    Team codes can be 2 or 3 letters, so we use that last part to find
    where one team ends and the other begins.
    Returns None if the ID doesn't fit this pattern.
    """
    parts = ticker.split("-")
    if len(parts) != 3:
        return None
    league_code, game_code, team = parts

    game_date = pd.to_datetime(game_code[:7], format="%y%b%d")  # "26DEC13"
    teams = game_code[7:]                                       # "TBSTL"

    if teams.startswith(team):    # this contract's team is listed first: away
        away = team
        home = teams[len(team):]
    elif teams.endswith(team):    # this contract's team is listed last: home
        home = team
        away = teams[:-len(team)]
    else:
        return None

    return {"game_date": game_date, "away": away, "home": home, "team": team}

def make_games_table(league, markets):
    """Turn a list of Kalshi contracts into a table with ONE row per game.

    Each game has two contracts (one per team). We keep only the home
    team's contract so no game is counted twice.
    """
    rows = []
    for m in markets:
        info = parse_game_ticker(m["ticker"])
        if info is None:          # skip any ID we couldn't read
            continue
        info["league"] = league
        info["ticker"] = m["ticker"]
        info["source"] = m["source"]          # "recent" or "historical"
        info["result"] = m["result"]          # "yes" or "no"
        info["close_time"] = m["close_time"]  # when the game ended
        rows.append(info)

    games = pd.DataFrame(rows)

    # Keep only the home team's contract (one row per game).
    games = games[games["team"] == games["home"]].copy()

    # 1 if the home team won, 0 if they lost.
    games["home_won"] = (games["result"] == "yes").astype(int)

    # Turn the close time from text into a real date and time.
    games["close_time"] = pd.to_datetime(games["close_time"], format="ISO8601")

    return games.reset_index(drop=True)

# How many hours before the market closed (game ended) to read the price.
# Game length plus about an hour of cushion (see dev log).
HOURS_BEFORE_CLOSE = {"nfl": 4.5, "nba": 3.5, "nhl": 3.5}


def to_number(value):
    """Turn a Kalshi price like "0.4600" into the number 0.46 (None if missing)."""
    if value is None or value == "":
        return None
    return float(value)


def pregame_price(candles, close_time, league):
    """Return (price, spread) from the last hourly price before the game started.

    price  = halfway between the best buy offer (bid) and best sell offer (ask)
    spread = ask - bid (what it costs to trade)
    Returns (None, None) if no usable price is found.
    """
    cutoff = close_time - pd.Timedelta(hours=HOURS_BEFORE_CLOSE[league])
    cutoff_ts = cutoff.timestamp()  # the time in seconds, to compare with the candles

    # Only candles that ended before the cutoff, newest first
    before = [c for c in candles if c["end_period_ts"] <= cutoff_ts]
    before = sorted(before, key=lambda c: c["end_period_ts"], reverse=True)

    for candle in before:
        bid = to_number((candle.get("yes_bid") or {}).get("close_dollars"))
        ask = to_number((candle.get("yes_ask") or {}).get("close_dollars"))
        # Skip hours with a missing or nonsense quote
        if bid is not None and ask is not None and 0 < bid <= ask < 1:
            return round((bid + ask) / 2, 4), round(ask - bid, 4)
    return None, None

if __name__ == "__main__":
    # Test: pre-game price for 3 games in each league.
    from kalshi import get_settled_games, get_price_history

    for league in ["nfl", "nba", "nhl"]:
        games = make_games_table(league, get_settled_games(league))
        print(f"\n{league.upper()}")
        for game in games.head(3).to_dict("records"):
            candles = get_price_history(league, game)
            price, spread = pregame_price(candles, game["close_time"], league)
            cutoff = (game["close_time"] - pd.Timedelta(hours=HOURS_BEFORE_CLOSE[league])
                      ).tz_convert("America/New_York").strftime("%b %d %I:%M %p ET")
            print(f"   {game['away']} at {game['home']}: price before {cutoff} = {price}, "
                  f"spread = {spread}, home won = {game['home_won']}")