# Is Kalshi Accurate at Pricing Sports Games?

When a betting market says a team has a 70% chance to win, does that team actually win about 70% of the time? This project answers that for Kalshi, a legal prediction market where a contract pays $1 if a team wins, so its price works like a probability. The pipeline downloads every finished NFL, NBA and NHL game from the 2026-27 season through Kalshi's public API, finds each game's price from before the game started, compares it with who actually won, and shows the results in a Streamlit dashboard. It is meant for sports bettors and anyone interested in how accurate trading markets are.

**Main finding (1,106 games):** Kalshi's prices are mostly accurate. The favorite won 64% of the time, and its prediction error (Brier score 0.219) is about 13% lower than guessing 50-50. But in close games (home team priced 30-60%), home teams won about 43% of the time when Kalshi said about 48%, and this happened in all three leagues.

## How to run it

1. Open this repository in a GitHub Codespace, or clone it and choose **Reopen in Container** in VS Code (needs Docker Desktop). It uses the course's `mafudge/ist356` image.
2. Install the extra packages (also done automatically when the container is created):
   ```bash
   pip install -r requirements.txt
   ```
3. Run the pipeline from the repository root:
   ```bash
   python code/pipeline.py
   ```
   The first run downloads prices for about 1,100 games and takes around 10 minutes. Every API answer is saved in `cache/kalshi/`, so later runs finish in seconds. The output is `cache/processed/games.parquet`.
4. Start the dashboard:
   ```bash
   streamlit run code/app.py
   ```
   Inside the course dev container, open **http://localhost:38501** (the container's port 8501 is mapped to 38501 on your computer).

`cache/processed/games.parquet` is included in the repository, so the dashboard also works without running the pipeline first.

## Project layout

| File | What it does |
| --- | --- |
| `explore/data_exploration.py` | First look at the Kalshi API before building anything |
| `code/http_cache.py` | `get_json`: downloads JSON with a timeout, retries on errors, and saves every answer to the cache |
| `code/kalshi.py` | **Extract:** finished games from Kalshi's recent and historical sections, and each game's hourly prices |
| `code/transform.py` | **Transform:** reads game IDs, builds one row per game, finds the pre-game price, calibration table and Brier score |
| `code/pipeline.py` | Runs extract → transform → saves the finished table as a parquet file |
| `code/app.py` | **Dashboard:** short answer, Kalshi vs. reality chart, bias by league, betting test, biggest upsets |
| `DEVLOG.md` | Step-by-step notes on what I tried, what didn't work, and why I changed things |

## Data sources

- **Kalshi Trade API v2** (public market data, no API key needed): https://docs.kalshi.com
  - `GET /markets`: recent settled game-winner markets (series `KXNFLGAME`, `KXNBAGAME`, `KXNHLGAME`)
  - `GET /historical/markets`: older markets moved to Kalshi's archive (before Oct 15, 2026)
  - Market candlesticks: hourly bid, ask and price for each contract, from both sections
- Regular-season start dates (NFL Sept 9, NBA Oct 20, NHL Sept 29, 2026) were taken from the leagues' published 2026-27 schedules.

## AI use statement

I used Claude (Anthropic) throughout this project:
- **Brainstorming:** Claude suggested project ideas, and I chose prediction markets because of my finance and sports interests.
- **Code:** Claude wrote starter versions of each function. I typed them in one step at a time, ran and tested each one on real data, and committed after each step (see the commit history and DEVLOG.md). Claude also rebuilt the dashboard (`app.py`) when my first version was confusing.


**Where the AI was wrong and how I fixed it:**
- Claude's `get_price_history` assumed both of Kalshi's sections label prices `close_dollars`. When I tested it, every historical game showed `None`. I opened a saved file, found the historical section uses `close`, and added code to copy `close` to `close_dollars` right after downloading.
- Claude's first `make_games_table` read times with plain `pd.to_datetime`, which crashes when some times have fractions of a second and others don't. I fixed it with `format="ISO8601"`.
- Claude first said the late-September NHL games were preseason. Checking the real schedule showed they were regular-season games, so I corrected my dev log.

## Videos

- Video 1 (Overview & Demo): https://1drv.ms/v/c/ac349cafefde550c/IQCN_R0DnFxETpG9ug9HKllCAeWe2UfPHsvfOGMOUT0Ph9o?e=ktiFuD
- Video 2 (Reflection): https://1drv.ms/v/c/ac349cafefde550c/IQDqoEReicGgRobdPyFg4IZAAabxN-4iS1cI5LhJ_ZTfOZ4?e=iN77FV