# Edit trade and view cap

Users add players on either side, see whether cap figures are available, and remove assets before submitting.

## Sub-features

- `trade-add-a`: send a player from Detroit.
- `trade-add-b`: send a player from Denver.
- `trade-cap`: both projected cap figures say unavailable while cap data is missing.
- `trade-remove`: removing a player updates both sides again.
- `trade-enabled`: Analyze becomes available once an asset is present.
- `trade-pick-add`: send a draft pick from Detroit and see its points in the draft value total.
- `trade-pick-reset`: switching Team A to another franchise clears its draft picks.
- `trade-clear`: Clear Trade empties both teams, players and draft picks, and disables Analyze.

## How to get to it (user POV)

Select Detroit and Denver, then choose players from **Add Player to Trade** and picks from **Add Draft Pick**. Use the remove button beside a selected asset to revise the trade.

## Driving it with Chrome CDP

Preconditions: both teams are selected in the verification-owned Chrome page.

- Run `node .codex/skills/verify/scripts/verify.mjs all`.
- The driver opens each player search list and clicks its first player with mouse input. It checks both projected cap figures say `Unavailable`. See `03-player-a.png` and `04-two-sided-trade.png`.
- It then chooses the first option in `#team-a-pick` (Detroit's 2027 Round 1 pick), waits for its card and remove button, checks the panel reads `Draft value: sends 305 pts`, and captures `05-draft-pick.png` (`trade-pick-add`).
- It removes the Detroit player, checks the asset disappears, and captures `06-removed-player.png`. It then switches Team A to Seattle, checks the roster changes and the Detroit pick card is gone with the draft total back at `sends 0 pts`, and captures `07-seattle-roster.png` (`trade-pick-reset`). It then adds a Seattle pick, clicks `#clear-trade`, checks both team boxes are empty, the pick and players are gone and Analyze is disabled, and captures `08-cleared-trade.png` (`trade-clear`).

## Gotchas

- The database has no contract rows or team cap space figures. The UI must not display invented dollar amounts.
- The pick dropdown lists picks sorted by team, year, round, so its first real option is the 2027 Round 1 pick (305 pts). Picks are seeded with `python3 data/seed_picks.py`; the checked-in database already has them.
- The player search box clears and the pick dropdown resets to its blank option after an addition; confirm the selected cards and cap figures, not the control values.
