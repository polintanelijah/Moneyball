# NFL GM Simulator

The React frontend loads teams and players through the FastAPI backend, then
sends a proposed trade to a local Ollama model for analysis. The checked-in
SQLite database contains a 2026 NFL roster snapshot. Salary cap data is not
included, so the app marks cap figures as unavailable instead of estimating them.

The roster came from [nflverse's 2026 season roster CSV](https://github.com/nflverse/nflverse-data/releases/download/rosters/roster_2026.csv),
retrieved November 10, 2026. It includes active, reserve, inactive, and practice
squad players, and excludes players marked cut, retired, or traded. nflverse data
is [licensed CC BY 4.0](https://github.com/nflverse/nflverse-data). To import
new roster rows, run `python3 data/import_roster.py` from the project root. The script
also accepts `--file path/to/roster.csv` for a local copy.

## Draft picks

Each team owns its own 2027 and 2028 picks in rounds 1-7 (448 rows); real-life
traded picks are not tracked. The checked-in database is already seeded. To
reseed the `picks` table, run `python3 data/seed_picks.py` from the
project root.

- Order isn't known yet, so each pick sits mid-round:
  `projected_pick = (round - 1) * 32 + 16` (round 1 is #16, round 7 is #208).
  The UI always labels it "proj."
- The main value is the Rich Hill chart, shown as whole "pts" (#16 = 305 pts).
  The Jimmy Johnson chart appears in the model prompt only, as a second reference.
- Future years are not discounted; the prompt notes that 2028 is more uncertain.
- Pick ids look like `DET-2027-R1`.

## Trade Ideas

The **Trade Ideas** page (header button) lets you pick a team and see its roster
need at five positions: the team's player count against the league average, and
the gap between them. Need is based on roster depth, not player quality. **Get
Trade Ideas** then asks the model for suggestions, and the prompt limits them to real
players from other teams and the chosen team's own draft picks (the page only
lists those as candidates).

- `GET /api/needs/{teamId}` returns the team and its five position needs.
- `POST /api/suggest` with `{"teamId": "DET"}` streams the suggestions.

See [backend/readme.md](backend/readme.md) for setup and run instructions.
