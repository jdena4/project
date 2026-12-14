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