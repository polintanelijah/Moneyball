# NFL GM Simulator

The React frontend loads teams and players through the FastAPI backend, then
sends a proposed trade to a local Ollama model for analysis. The checked-in
SQLite database contains a 2026 NFL roster snapshot with player cap figures and
team cap space.

The roster came from [nflverse's 2026 season roster CSV](https://github.com/nflverse/nflverse-data/releases/download/rosters/roster_2026.csv),
retrieved November 10, 2026. It includes active, reserve, inactive, and practice
squad players, and excludes players marked cut, retired, or traded. nflverse data
is [licensed CC BY 4.0](https://github.com/nflverse/nflverse-data). To import
new roster rows, run `python3 data/import_roster.py` from the project root. The script
also accepts `--file path/to/roster.csv` for a local copy.

## Data

| Table | Contents | Source | Load with |
|---|---|---|---|
| `players` | 2,630 rostered players (active, reserve, inactive, practice squad), retrieved December 6, 2026 | nflverse roster CSV | `python3 data/import_roster.py --prune` |
| `contracts` | Per-season base salary, cap hit, estimated dead money and contract length, 2026 onward | [nflverse contracts release](https://github.com/nflverse/nflverse-data/releases/tag/contracts) (OverTheCap data, CC BY 4.0) | `python3 data/load_contracts.py` |
| `contracts` (2026 gaps) | 2026 cap figures for contracts signed in 2026 that nflverse has not broken down by season yet (rookies, new signings, practice squad) | OverTheCap team pages, December 6, 2026 (`data/otc_cap_2026.csv`) | `python3 data/load_cap_overrides.py` |
| `team_cap` | 2026 cap space and 2027 projections for all 32 teams | [OverTheCap salary cap space](https://overthecap.com/salary-cap-space), December 6, 2026 (`data/team_cap.csv`) | `python3 data/load_team_cap.py` |
| `draft_charts` | Jimmy Johnson, Rich Hill and OTC draft pick values | nflverse nfldata | `python3 data/load_draft_chart.py` |

Run the loaders in that order from the project root to rebuild the data. 95% of
rostered players have a 2026 cap hit; the rest are not listed on OverTheCap and
show as unavailable. Dead money from nflverse is an upper estimate (remaining
prorated bonus plus remaining guaranteed salary), because OTC does not separate
injury-only guarantees. The `picks` table is filled on the `moonshot` branch.

See [backend/readme.md](backend/readme.md) for setup and run instructions.
