"""Dashboard: is Kalshi accurate at pricing NFL, NBA and NHL games?

    streamlit run code/app.py

Reads cache/processed/games.parquet, made by code/pipeline.py.
The page reads top to bottom like a short story:
  1. The short answer
  2. Kalshi said vs. what actually happened
  3. The home-team bias, league by league
  4. What if you bet on it?
  5. Biggest upsets
  6. (Advanced) calibration chart and Brier scores
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from transform import brier_score, calibration_table

# Colors: one for what Kalshi predicted, one for what actually happened
KALSHI_COLOR = "#f47230"   # orange
ACTUAL_COLOR = "#257de0"   # blue

# A "close game" = Kalshi gave the home team between a 30% and 60% chance
CLOSE_LOW, CLOSE_HIGH = 0.30, 0.60
MIN_GAMES = 10  # hide price ranges with fewer games than this (too few to judge)


# ------------------------------------------------------------------ data


@st.cache_data
def load_games():
    """Read the table saved by pipeline.py (cached so it only loads once)."""
    return pd.read_parquet("cache/processed/games.parquet")


def favorite_won_rate(games):
    """How often the team Kalshi favored (price above 50%) actually won."""
    home_favored = games["pregame_price"] >= 0.5
    favorite_won = home_favored == (games["home_won"] == 1)
    return favorite_won.mean()


def price_ranges(games):
    """Group games into 10%-wide price ranges: Kalshi's average vs. actual win rate."""
    edges = [i / 10 for i in range(11)]
    labels = [f"{i * 10}-{i * 10 + 10}%" for i in range(10)]
    df = games.copy()
    df["range"] = pd.cut(df["pregame_price"], bins=edges, labels=labels, include_lowest=True)
    table = (df.groupby("range", observed=True)
               .agg(games=("home_won", "size"),
                    kalshi_said=("pregame_price", "mean"),
                    actually_won=("home_won", "mean"))
               .reset_index())
    return table


def close_games(games):
    """Games where Kalshi gave the home team between a 30% and 60% chance."""
    return games[games["pregame_price"].between(CLOSE_LOW, CLOSE_HIGH)]


def bet_result(games, side):
    """Profit per $100 if you bought a $1 contract on `side` in every game.

    You buy at Kalshi's asking price: the pre-game price plus half the spread.
    A contract pays $1 if your team wins, $0 if it loses.
    """
    if side == "home":
        cost = games["pregame_price"] + games["spread"] / 2
        won = games["home_won"]
    else:
        cost = (1 - games["pregame_price"]) + games["spread"] / 2
        won = 1 - games["home_won"]
    profit = (won - cost).sum()
    return 100 * profit / cost.sum()


def biggest_upsets(games, n=10):
    """Games where the favorite lost, starting with the biggest favorites."""
    df = games.copy()
    df["home_favored"] = df["pregame_price"] >= 0.5
    df["favorite"] = df["home"].where(df["home_favored"], df["away"])
    df["favorite_chance"] = df["pregame_price"].where(df["home_favored"],
                                                      1 - df["pregame_price"])
    df["winner"] = df["home"].where(df["home_won"] == 1, df["away"])
    upsets = df[df["favorite"] != df["winner"]]
    upsets = upsets.sort_values("favorite_chance", ascending=False).head(n)
    return pd.DataFrame({
        "League": upsets["league"].str.upper(),
        "Date": upsets["game_date"].dt.strftime("%b %d"),
        "Game": upsets["away"] + " at " + upsets["home"],
        "Favorite": upsets["favorite"],
        "Kalshi's chance for the favorite": upsets["favorite_chance"],
        "Winner": upsets["winner"],
    })


def two_bar_chart(categories, kalshi, actual, x_title, height=420):
    """Side-by-side bars: what Kalshi said (orange) vs. what happened (blue)."""
    fig = go.Figure()
    fig.add_trace(go.Bar(x=categories, y=kalshi, name="Kalshi said",
                         marker_color=KALSHI_COLOR,
                         hovertemplate="Kalshi said %{y:.1%}<extra></extra>"))
    fig.add_trace(go.Bar(x=categories, y=actual, name="Home team actually won",
                         marker_color=ACTUAL_COLOR,
                         hovertemplate="Actually won %{y:.1%}<extra></extra>"))
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.05,
                      yaxis_tickformat=".0%", yaxis_title="Home team's chance to win",
                      xaxis_title=x_title, height=height,
                      legend=dict(orientation="h", y=1.1))
    return fig


# ------------------------------------------------------------------ page

st.set_page_config(page_title="Is Kalshi accurate?", layout="wide")
st.title("Is Kalshi accurate at pricing sports games?")
st.write(
    "Kalshi is a legal prediction market. A contract pays **\\$1 if a team wins**, so its "
    "price works like a probability: a contract at **\\$0.62** means the market gives that "
    "team about a **62% chance**. I collected Kalshi's price from **before** every NFL, NBA "
    "and NHL game this season and checked it against who actually won."
)

all_games = load_games()
leagues = st.sidebar.multiselect("Leagues", ["nfl", "nba", "nhl"],
                                 default=["nfl", "nba", "nhl"], format_func=str.upper)
games = all_games[all_games["league"].isin(leagues)]
if games.empty:
    st.info("Pick at least one league in the sidebar.")
    st.stop()

# ---- 1. The short answer
close = close_games(games)
close_gap = close["home_won"].mean() - close["pregame_price"].mean()
by_league_gap = (close.groupby("league")["home_won"].mean()
                 - close.groupby("league")["pregame_price"].mean())
every_league = len(by_league_gap) > 1 and (by_league_gap < 0).all()

st.header("1. The short answer")
st.success(
    f"**Mostly yes.** Across {len(games):,} games, the team Kalshi favored won "
    f"**{favorite_won_rate(games):.0%}** of the time. But in **close games**, home teams won "
    f"**{abs(close_gap) * 100:.1f} points {'less' if close_gap < 0 else 'more'} often** than "
    f"Kalshi's price said"
    + (", and that happened in **every league**." if every_league else ".")
)
col1, col2, col3 = st.columns(3)
col1.metric("Games analyzed", f"{len(games):,}")
col2.metric("Kalshi's favorite won", f"{favorite_won_rate(games):.0%}")
skill = 1 - brier_score(games) / 0.25
col3.metric("Better than a coin flip by", f"{skill:.0%}",
            help="Based on the Brier score (average of (price - result) squared). "
                 f"Kalshi scored {brier_score(games):.3f}; always guessing 50% scores 0.250.")

# ---- 2. Kalshi said vs. what actually happened
st.header("2. Kalshi said vs. what actually happened")
st.write("Games are grouped by Kalshi's pre-game price for the home team. If Kalshi is "
         "accurate, the orange and blue bars in each group are the same height.")
ranges = price_ranges(games)
shown = ranges[ranges["games"] >= MIN_GAMES]
st.plotly_chart(two_bar_chart(shown["range"].astype(str), shown["kalshi_said"],
                              shown["actually_won"], "Kalshi's pre-game price for the home team"))
st.caption(f"Groups with fewer than {MIN_GAMES} games are hidden because they're too small to judge. "
           "Number of games per group: "
           + ", ".join(f"{r} = {g}" for r, g in zip(shown["range"].astype(str), shown["games"])))

# ---- 3. The home-team bias, league by league
st.header("3. The home-team bias, league by league")
st.write(f"Looking only at **close games** (Kalshi gave the home team a "
         f"{CLOSE_LOW:.0%}-{CLOSE_HIGH:.0%} chance). Where the blue bar is lower than the "
         "orange one, home teams won less often than Kalshi expected.")
league_table = (close.groupby("league")
                     .agg(games=("home_won", "size"),
                          kalshi_said=("pregame_price", "mean"),
                          actually_won=("home_won", "mean"))
                     .reset_index())
league_names = league_table["league"].str.upper() + " (" + league_table["games"].astype(str) + " games)"
st.plotly_chart(two_bar_chart(league_names, league_table["kalshi_said"],
                              league_table["actually_won"], "League (close games only)",
                              height=380))

# ---- 4. What if you bet on it?
st.header("4. What if you bet on it?")
st.write("Suppose you bought a \\$1 Kalshi contract in **every close game**, at Kalshi's real "
         "asking price. A contract pays \\$1 if your team wins.")
col1, col2 = st.columns(2)
home_return, away_return = bet_result(close, "home"), bet_result(close, "away")
col1.metric("Always bet the HOME team", f"{home_return:+.1f}%",
            help="Profit or loss per $100 spent.")
col2.metric("Always bet the AWAY team", f"{away_return:+.1f}%",
            help="Profit or loss per $100 spent.")
st.warning(
    "**Be careful with this.** I chose the \"close games\" rule *after* seeing the results, "
    "Kalshi's trading fees aren't included, and this is only part of one season. "
    "It shows the bias is big enough to matter in money terms, not that it will keep working."
)

# ---- 5. Biggest upsets
st.header("5. Biggest upsets")
st.write("Games where Kalshi's favorite lost, starting with the biggest favorites.")
st.dataframe(biggest_upsets(games).style.format({"Kalshi's chance for the favorite": "{:.1%}"}),
             hide_index=True)

# ---- 6. Advanced
with st.expander("Advanced: calibration chart and Brier score by league"):
    table = calibration_table(games, 10)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Perfectly accurate",
                             line=dict(dash="dash", color="gray")))
    fig.add_trace(go.Scatter(
        x=table["predicted"], y=table["actual"], mode="markers+lines", name="Kalshi",
        marker=dict(size=8 + 30 * table["games"] / table["games"].max(), color=ACTUAL_COLOR),
        line=dict(color=ACTUAL_COLOR, width=2), text=table["games"],
        hovertemplate="Kalshi said %{x:.0%}<br>Home team won %{y:.0%}"
                      "<br>%{text} games<extra></extra>"))
    fig.update_layout(xaxis_title="Kalshi's pre-game price for the home team",
                      yaxis_title="How often the home team actually won",
                      xaxis_tickformat=".0%", yaxis_tickformat=".0%", height=450)
    st.plotly_chart(fig)
    st.write("**Brier score** (lower is better; always guessing 50% = 0.250):")
    brier = pd.DataFrame({
        "League": [lg.upper() for lg in leagues],
        "Brier score": [brier_score(games[games["league"] == lg]) for lg in leagues],
    })
    st.dataframe(brier.style.format({"Brier score": "{:.3f}"}), hide_index=True)