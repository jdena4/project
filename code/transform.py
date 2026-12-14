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


if __name__ == "__main__":
    # Test on EVERY downloaded contract in every league, not just a few examples.
    # get_settled_games reads from the cache, so this doesn't download anything new.
    from kalshi import get_settled_games

    for league in ["nfl", "nba", "nhl"]:
        games = get_settled_games(league)
        failed = [g["ticker"] for g in games if parse_game_ticker(g["ticker"]) is None]
        print(f"\n{league.upper()}: {len(games)} contracts, "
              f"{len(games) - len(failed)} read correctly, {len(failed)} failed")
        for ticker in failed[:10]:  # show up to 10 failures
            print("   could not read:", ticker)
        print("   example:", games[0]["ticker"], "->", parse_game_ticker(games[0]["ticker"]))