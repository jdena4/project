# Dev Log

## December 14 — Exploring the Kalshi data

**What I was trying to do:**
Before building anything, I wanted to see what data Kalshi gives me, so I wrote a test script (explore/data_exploration.py) that asks Kalshi's website for data and prints what comes back.

**What I found:**
1. Kalshi has a separate group of "who will win this game" markets for each league: NFL, NBA, and NHL. All three exist.
2. Every game has two contracts, one for each team. For example, Tampa Bay vs. St. Louis has a "Tampa Bay wins" contract and a "St. Louis wins" contract. If I keep both, I count every game twice, so my pipeline will keep only one contract per game.
3. Kalshi gives the price for every hour leading up to the end of the game. In the last hour, Tampa Bay's price jumped from 38 cents to 97 cents because the game was being played and Tampa Bay was winning. So I need the price from BEFORE the game starts, not the price at the end.
4. Games that ended before October 15 are stored in a separate "historical" section of Kalshi's data, so my pipeline has to check both places to get the whole season.

**What didn't work (dead end):**
I hoped one of Kalshi's fields, called "occurrence_datetime", was the time the game started. It wasn't. It said 11:00 PM Eastern, but the market had already closed at 10:49 PM when the game ended. So that field is when Kalshi expected the game to END, not start.

**What I decided:**
Kalshi doesn't tell me when a game starts, so I'll estimate it by going back from the time the market closed (when the game ended). Each league gets its own amount of time because games last different lengths:
- NHL: games last about 2.5 hours, so I'll use the price from 3.5 hours before close.
- NBA: games last about 2.5 hours, so I'll use the price from 3.5 hours before close.
- NFL: games last about 3 hours, so I'll use the price from 4.5 hours before close.
Each one adds about an extra hour of cushion in case a game runs long.

**Checked NBA and NFL:**
I added a section to my test script that pulls finished NBA and NFL games. They work the same way as NHL games: each game has two contracts (one per team) with opposite results, and the game ID has the same format (league, date, the two teams, then the team the contract is for).
One difference to remember: team codes can be 2 letters (like GB and KC) or 3 letters (like BUF and SAS), so my code can't assume every team code is 3 letters long.
I also checked my time estimates on real games. Kansas City at Cincinnati ended at 4:11 PM, so 4.5 hours earlier is 11:41 AM, before the 1:00 PM kickoff. The estimates work.

## Building the cache (code/http_cache.py)

**What I was trying to do:**
My pipeline will ask Kalshi for data hundreds of times (once for each game). I wanted one function that every download goes through, so I wrote get_json in code/http_cache.py.

**What it does:**
1. Saves every answer from the API to a file in the cache folder. The next time I run the pipeline, it reads the saved file instead of asking Kalshi again. The first run is slow, but every run after that takes seconds, which matters for my 3-minute demo video.
2. Handles errors. If Kalshi is slow or says "too many requests," it waits and tries again (up to 3 times) instead of crashing.

**Why:**
Without saving the answers, every test run would download everything again. That's slow, and Kalshi could block me for sending too many requests.

## Downloading the list of finished games (code/kalshi.py, part 1)

**What I was trying to do:**
Download every finished NHL game since October 1 from Kalshi.

**How it works:**
- Kalshi sends at most 1,000 contracts per answer (a "page"). If there are more, it sends a bookmark (a "cursor") that I send back to get the next page. My code keeps asking until there's no cursor.
- It checks both places Kalshi keeps games (recent and historical), combines them, and keeps only contracts that have a result and ended after October 1.

**What I found:**
- 1,050 NHL contracts = 525 games (two contracts per game). 956 came from the recent section and 94 from the historical section, so checking both places matters.
- The historical section had 4 pages (3,404 contracts). I checked: every one was an NHL game, from April 2025 to October 14, 2026. So the "NHL only" request worked. It's just that the archive includes all of last season.
- The earliest game ended September 30 at 10:44 PM Eastern. Kalshi's times are in UTC (5 hours ahead of Eastern), which is why it shows as October 1. These late-September games are probably preseason.

**Ideas for later:**
- Last season's games are available too. Using them would roughly triple my data.
- Decide whether to drop preseason games.
## Using each league's real season start date

**Problem:**
My code used October 1 as the start date for every league. Checking the actual 2026-27 schedules showed that was wrong for all three:
- NFL started September 9, so I was missing the first 4 weeks of games.
- NBA preseason started October 3, but the regular season started October 20, so I was including about 2.5 weeks of preseason games.
- NHL started September 29, so I was missing opening night.

**Correction:** earlier in this log I guessed the late-September NHL games were preseason. That was wrong. They were real regular-season games.

**Fix:**
I added a SEASON_START dictionary with each league's first regular-season day, and the code now uses it automatically.

**Result:**
- NFL: 412 contracts = 206 games (gained 48 September games)
- NBA: 740 contracts = 370 games (dropped 67 preseason games)
- NHL: 1,060 contracts = 530 games (gained 5 opening-night games)
- Total: 1,106 games

## Downloading each game's hourly prices (code/kalshi.py, part 2)

**What I was trying to do:**
For every game, download Kalshi's hour-by-hour prices for the 24 hours before the market closed. Later I'll pick the price from before the game started.

**How it works:**
I added a get_price_history function. It figures out the time window (the 24 hours before the market closed) and asks the right section of Kalshi (recent or historical) depending on where the game came from. Every answer is saved in the cache.

**Problem I found (AI was wrong):**
I tested it on one recent and one historical game from each league. Recent games showed prices, but historical games showed "None" for every hour. I opened one saved historical file and found the historical section uses a different label for the price: "close" instead of "close_dollars". The starter code Claude gave me assumed both sections used the same label.

**Fix:**
Right after downloading, my code copies "close" over to "close_dollars" when it's missing. That way the rest of my pipeline only has to look for one label. After the fix, historical games showed real prices (for example, New Orleans was $0.53 before their game and fell to $0.01 as they lost).

## Reading the game ID (code/transform.py, piece 1)

**What I was trying to do:**
Each contract's ID (like KXNHLGAME-26DEC13TBSTL-TB) has the league, date, both teams, and the team the contract pays out on. I need to pull those apart so I can tell which team is home and keep only one contract per game.

**How it works:**
The parse_game_ticker function splits the ID at the dashes, turns "26DEC13" into a real date, and uses the team at the end of the ID to work out where one team code ends and the other begins. If the two teams start with that team, it's the away team. If they end with it, it's the home team.

**Why not just cut it in half?**
Team codes can be 2 or 3 letters (TB vs. STL), so cutting in the middle would break. Using the last part of the ID avoids that.

**Tested on:**
First, 6 hand-picked IDs (2-letter and 3-letter teams, FLA vs. LA which share letters, and a bad ID that correctly returned None). Then I tested it on EVERY contract I downloaded: NFL 412, NBA 740, NHL 1,060. All 2,212 were read correctly, 0 failed.

## Building the games table (code/transform.py, piece 2)

**What I was trying to do:**
Turn the list of contracts into a pandas table with one row per game, so each game is counted once.

**How it works:**
The make_games_table function reads every contract's ID with parse_game_ticker, adds the league, result and close time, and builds a DataFrame. Then it keeps only the rows where the contract's team is the home team, which drops the mirror-image away contract. It adds a home_won column: 1 if the home team won, 0 if they lost.

**Bug caught before running (AI was wrong again):**
The first version Claude gave me turned the close time into a date with pd.to_datetime(), which would have crashed on my data. Kalshi writes times two ways, some with fractions of a second (03:10:00.123456Z) and some without (03:49:36Z). pandas guesses the format from the first one and fails on the other. Fix: pd.to_datetime(..., format="ISO8601"), which accepts both.

**Result:**
- NFL: 412 contracts -> 206 games, home teams won 52.4%
- NBA: 740 contracts -> 370 games, home teams won 50.8%
- NHL: 1,060 contracts -> 530 games, home teams won 51.7%
Every game appears once in all three leagues. Home teams winning a little over half the time makes sense, so the home/away logic is working.

## Finding the price before each game (code/transform.py, piece 3)

**What I was trying to do:**
For each game, find what the market thought BEFORE the game started. This is the core number for my project.

**How it works:**
The pregame_price function:
1. Works out a cutoff time: the market close time minus 3.5 hours (NBA, NHL) or 4.5 hours (NFL).
2. Looks at the hourly prices from before that cutoff and takes the latest one.
3. Uses the midpoint between the bid (best offer to buy) and the ask (best offer to sell) as the price. I used the midpoint instead of the last trade price because if nobody traded that hour, the last trade could be old. The bid and ask are always current.
4. Also saves the spread (ask minus bid), which is what it costs to trade on Kalshi. I'll compare it to what sportsbooks charge later.

**Checked on 3 games per league:**
- All cutoff times were before the games started (for example, Chicago at Green Bay used the price from before 11:37 AM, ahead of the 1:00 PM kickoff).
- Prices looked like real odds ($0.22 to $0.695), not end-of-game prices like $0.01 or $0.99.
- Spreads were only 1 to 2 cents.

**Small fix:**
The spread first printed as 0.010000000000000009 instead of 0.01. Computers store decimals in binary, so some subtraction comes out slightly off. I rounded the price and spread to 4 decimal places, which matches how Kalshi lists prices.

## Running the full pipeline (code/pipeline.py)

**What I was trying to do:**
Run every step on every game and save one finished table for the dashboard.

**How it works:**
For each league, pipeline.py gets the list of finished games, downloads each game's hourly prices, finds the pre-game price and spread, and stacks all three leagues into one table with pd.concat. It saves the table as cache/processed/games.parquet (a fast table file format). A try/except around each game means one bad game would be skipped instead of crashing the whole run.

**What happened:**
- The first run took about 10 minutes because it downloaded prices for about 1,100 games.
- Kalshi sent about 30 "429 Too Many Requests" errors (I was asking too fast). My retry code in http_cache.py waited and tried again, and every one worked on the second try. No games were skipped.
- Result: 1,106 games saved, 0 missing a pre-game price.

**First finding:**
| League | Avg. home pre-game price | Home team actually won |
| NBA | 53.7% | 50.8% |
| NFL | 54.7% | 52.4% |
| NHL | 53.3% | 51.7% |
In all three leagues Kalshi priced home teams about 2-3 points higher than how often they actually won. That might mean the market overrates home teams a little. I'll check it properly with a calibration chart.

**Idea for later:**
Add a short pause between downloads so Kalshi doesn't send 429 errors in the first place.

## Checking if the market is accurate (code/transform.py, piece 4)

**What I was trying to do:**
Answer my main question: when Kalshi says a team has an X% chance, does it win about X% of the time?

**How it works:**
- calibration_table puts every game into a bucket by its pre-game price (0-10%, 10-20%, ... 90-100%) using pd.cut. Then groupby finds, for each bucket, the average price (what the market predicted) and how often the home team actually won.
- brier_score averages (price - result) squared over all games. Lower is better. Always guessing 50% would score 0.25.

**Results (1,106 games):**
1. Mostly accurate. Games priced around 25% were won 26.5% of the time, around 64% were won 65%, around 75% were won 74%.
2. Biggest misses were close games. In the 30-60% buckets (636 games), the home team won about 4-5 points less often than its price said. This matches what I saw in the pipeline summary: Kalshi seems to slightly overrate home teams in close games. With only part of one season, this is a hint, not proof.
3. The 0-10% and 90-100% buckets only have 1 and 7 games, so they're too small to judge.
4. Brier scores: NBA 0.209, NFL 0.209, NHL 0.228, all better than a coin flip (0.25). Hockey is hardest to predict, which makes sense because it's low-scoring and one lucky goal can decide a game.

## Designing the dashboard to be easier to understand

**Problem:**
My first dashboard had one technical chart (a calibration dot chart) and a table. Looking at it, I felt it was confusing and didn't show much. Someone who has never seen a calibration chart wouldn't know what they were looking at.

**What I changed:**
I asked Claude to rebuild app.py so the page reads top to bottom like a short story:
1. The short answer: one sentence with the main finding, plus three simple numbers (games analyzed, how often Kalshi's favorite won, and how much better than a coin flip it was).
2. Kalshi said vs. what actually happened: orange and blue bars side by side for each price range, which is easier to read than the dot chart.
3. The home-team bias, league by league: close games only (home team priced 30-60%), one pair of bars per league.
4. What if you bet on it? Profit or loss from always betting the home team or always betting the away team in close games, at Kalshi's real asking price.
5. Biggest upsets: the top 10 games where Kalshi's favorite lost.
6. Advanced section (folded away): the original dot chart and Brier scores by league.

**New findings shown on the page:**
- Kalshi's favorite won 64% of games (NBA 66%, NFL 66%, NHL 62%).
- In close games, home teams won less often than Kalshi's price said in all three leagues: NBA 46.7% predicted vs. 41.4% actual, NFL 44.7% vs. 40.9%, NHL 49.1% vs. 44.6%.
- Betting the away team in every close game would have returned +7.8%; betting the home team, -10.6%.

**Caveats (for my gap analysis):**
I picked the "close games" range after seeing the results, Kalshi's fees aren't included, and this is only part of one season. So the betting result shows the bias is big enough to matter, not that it would keep working.