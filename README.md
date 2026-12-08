# NFL GM Simulator

The React frontend loads teams and players through the FastAPI backend, then
sends a proposed trade to a local Ollama model for analysis. The checked-in
SQLite database contains a 2026 NFL roster snapshot. It includes player cap
figures and team cap space (see Data below).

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
Trade Ideas** retrieves players from teams with surplus depth using a local
semantic index. The model receives those candidates, the chosen team's own
picks, and retrieved financial evidence. Both analysis pages display **Sources used**.

- `GET /api/needs/{teamId}` returns the team and its five position needs.
- `POST /api/suggest` with `{"teamId": "DET"}` streams the suggestions.

## Data

| Table | Contents | Source | Load with |
|---|---|---|---|
| `players` | 2,630 rostered players (active, reserve, inactive, practice squad), retrieved December 6, 2026 | nflverse roster CSV | `python3 data/import_roster.py --prune` |
| `contracts` | Per-season base salary, cap hit, estimated dead money and contract length, 2026 onward | [nflverse contracts release](https://github.com/nflverse/nflverse-data/releases/tag/contracts) (OverTheCap data, CC BY 4.0) | `python3 data/load_contracts.py` |
| `contracts` (2026 gaps) | 2026 cap figures for contracts signed in 2026 that nflverse has not broken down by season yet (rookies, new signings, practice squad) | OverTheCap team pages, December 6, 2026 (`data/otc_cap_2026.csv`) | `python3 data/load_cap_overrides.py` |
| `team_cap` | 2026 cap space and 2027 projections for all 32 teams | [OverTheCap salary cap space](https://overthecap.com/salary-cap-space), December 6, 2026 (`data/team_cap.csv`) | `python3 data/load_team_cap.py` |
| `picks` | 448 draft picks owned by each team | see `data/seed_picks.py` | `python3 data/seed_picks.py` |
| `draft_charts` | Jimmy Johnson, Rich Hill and OTC draft pick values | nflverse nfldata | `python3 data/load_draft_chart.py` |

Run the loaders in that order from the project root to rebuild the data, then
rebuild the RAG index:

```bash
backend/.venv/bin/python -m data.build_chroma_db
```

The index covers rosters, player contract seasons, team cap projections, depth
needs, and draft values. Analysis refuses stale or missing indexes. Check
`GET /api/rag/status` for readiness and the indexed document count. 95% of
rostered players have a 2026 cap hit; the rest are not listed on OverTheCap and
show as unavailable. Dead money from nflverse is an upper estimate (remaining
prorated bonus plus remaining guaranteed salary), because OTC does not separate
injury-only guarantees.

See [backend/readme.md](backend/readme.md) for setup and run instructions.
