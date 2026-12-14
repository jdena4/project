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


if __name__ == "__main__":
    # Test: build the games table for each league and check it makes sense.
    from kalshi import get_settled_games

    for league in ["nfl", "nba", "nhl"]:
        markets = get_settled_games(league)
        games = make_games_table(league, markets)
        print(f"\n{league.upper()}: {len(markets)} contracts -> {len(games)} games")
        print(f"   each game appears once: {games['ticker'].is_unique}")
        print(f"   home teams won {games['home_won'].mean():.1%} of games")
        print(games[["game_date", "away", "home", "home_won"]].head(3).to_string(index=False))