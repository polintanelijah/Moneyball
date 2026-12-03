# Trade ideas

Users see where a team is thin compared with the league and can ask for trade ideas that fill those gaps.

## Sub-features

- `ideas-open`: the header's Trade Ideas button opens the page.
- `ideas-needs`: choosing a team shows a five-row table of roster depth against the league average, with the gap per position.
- `ideas-state-kept`: going back returns to the trade builder with Team A still selected.
- `ideas-suggest`: Get Trade Ideas streams suggestions with a Streaming, Complete or Error status (live model only, not driven by the helper).

## How to get to it (user POV)

From the trade builder, choose **Trade Ideas** in the header, pick a team in the dropdown, read the needs table, then choose **Get Trade Ideas**. **Back to Simulator** returns to the builder.

## Driving it with Chrome CDP

Preconditions: the managed API and UI are healthy. No Ollama is needed for the steps below.

- Run `node .codex/skills/verify/scripts/verify.mjs catalog` (or `all`).
- After `08-cleared-trade.png`, the driver chooses Detroit Lions as Team A, clicks `#toggle-trade-ideas`, selects Detroit in `#ideas-team`, and waits for `#needs-table` to have five body rows.
- It captures `09-trade-ideas.png`, clicks `#ideas-back`, and checks `#team-a-team` still reads `Detroit Lions`. It then clicks `#clear-trade` so later steps start clean.

## Gotchas

- The driver never calls `POST /api/suggest`, so `#get-ideas`, `#ideas-status` and `#ideas-output` are not exercised by the helper. Check them by hand with Ollama running.
- Need measures roster depth against the league average, not player quality.
- Changing the team aborts any running suggestion and clears its output.
