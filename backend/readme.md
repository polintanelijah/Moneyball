# FastAPI + Ollama backend

The API uses the loaded SQLite data and a local Chroma index to ground trade
analysis and trade ideas. Ollama runs `llama3.2:1b` by default. Set `OLLAMA_MODEL`
to use another installed model.

## Setup and run

1. Install [Ollama](https://ollama.com/) and run `ollama pull llama3.2:1b` if it is not installed.
2. From the project root, install the backend dependencies:

   ```bash
   python3 -m venv backend/.venv
   backend/.venv/bin/pip install -r backend/requirements.txt
   ```

3. Load data using the root [README](../README.md) if the database needs refreshing.
   Data loaders need `data/requirements.txt`. Index creation uses the backend dependencies.
4. Build the index:

   ```bash
   backend/.venv/bin/python -m data.build_chroma_db
   ```

   The first build downloads Chroma's default `all-MiniLM-L6-v2` embedding model.
   Subsequent builds and retrieval use the cached model locally. The builder
   accepts `--db`, `--store`, and `--year` for offline indexing. The API uses the
   current calendar year. Set `RAG_STORE_PATH` for both processes to change the
   default `data/chroma_db` directory. `CONTRACT_STORE_PATH` remains an alias.
   The old contract-only index must be rebuilt. `--source` is replaced by `--db`.
5. Keep Ollama running and start the API:

   ```bash
   cd backend
   source .venv/bin/activate
   uvicorn main:app --reload
   ```

6. In another terminal, start the frontend from the project root:

   ```bash
   npm install
   npm run dev
   ```

Open the Vite URL, choose **Get Started!**, select two teams and at least one
asset, then choose **Analyze Trade Viability**. **Trade Ideas** opens the roster
needs and suggestion flow. Expand **Sources used** to inspect retrieved evidence.

## API reference

- `GET /api/catalog` returns 32 franchises, players, and draft picks from SQLite.
  Cap hits and team cap space use the current calendar year. Missing rows return
  `null`. Picks have `{id, team, year, round, projectedPick, hillValue, johnsonValue}`.
- `GET /api/needs/{teamId}` returns `{team: {id, name}, needs: [...]}` with the five
  largest roster-depth gaps. Each need has `{position, teamCount, leagueAverage, gap}`.
  Unknown teams return 404. Depth measures roster counts, not player talent.
- `POST /api/trade` takes the existing `TradeRequest` team and player objects,
  plus optional `teamAPickIds` and `teamBPickIds` arrays. The server resolves all
  assets by ID and replaces submitted names, positions, and financial figures.
  Unknown, foreign, duplicate, empty, and same-team trades return stream errors
  before generation. Trades can contain at most 12 players. Evidence and prompt
  size limits reject oversized trades without silently removing assets.
- `POST /api/suggest` takes `{"teamId": "DET"}`. Retrieval filters to other teams
  with above-average depth at a needed position, then uses Chroma similarity to
  select up to two candidates per position across the three largest needs.
  Only the team's own picks enter the prompt. Unknown teams return 404.
- `GET /api/rag/status` returns `ready`, year, count, collection, fingerprint, and
  `indexedAt`. Missing, incomplete, or stale indexes return 503. The catalog and
  roster-needs endpoints work without an index.

Both POST endpoints stream newline-delimited JSON with `application/x-ndjson`:

```json
{"type":"sources","indexedAt":"...","sources":[{"id":"S1","documentId":"team:DET","title":"Detroit Lions","source":"...","url":"...","text":"..."}]}
{"type":"delta","content":"Analysis fragment [S1]"}
{"type":"done"}
```

Failures emit `{"type":"error","message":"..."}` instead of `done`. Partial
text and retrieved sources remain visible. Both UI flows display the evidence
independently of whether the model cites it correctly.

## RAG design

SQLite owns facts. Chroma is a derived index. An alternative was to join a
separately downloaded contract index with live SQL rows. Those sources could
describe different rosters and seasons, so this implementation uses one
fingerprinted SQL snapshot.

`rag_index.py` owns snapshot normalization, document metadata, embeddings, and
atomic index publication. `rag.py` owns asset validation, exact ID retrieval,
filtered semantic candidate ranking, and bounded prompt evidence. The API streams
evidence before model output. The prompt modules own response formatting.

The index has one document per player, team, or pick:

- Player documents contain the current season and next two seasons of cap hit,
  base salary, estimated release dead money, and contract length.
- Team documents contain cap projections and computed roster-depth needs.
- Pick documents contain seeded ownership, projected slots, and chart values.

Financial figures use whole dollars. Missing values stay unknown. Every document
has an ID, season, source, title, and source URL. Player metadata also has team,
position, and GSIS ID. Exact ID retrieval prevents namesakes from sharing
contracts. Retrieved text and metadata are checked against the snapshot.

A SHA-256 fingerprint covers the input tables, season, document contents, and
schema version. Rebuild after any loader changes the database or the calendar
year changes. Analysis emits an error without calling Ollama if the index is
missing, incomplete, or stale. Builds publish a new collection through an
atomically replaced manifest after every batch succeeds. Failed builds preserve
the previous collection. Unchanged inputs reuse the published collection.
Previous collections remain on disk; old indexes are not deleted automatically.

The pipeline excludes the old 2023 fantasy scrape. It does not infer player
performance, age, contract totals, APY, or guarantees. Release dead money is an
estimate, not trade-specific dead cap. Receiving-team charges, retained bonuses,
timing, and restructures are not modeled. The UI cap estimate is simple cap-hit
arithmetic and does not prove cap compliance. Draft ownership is seeded, slots
are projected, and future years are not discounted.

Similarity ranks evidence, not talent, affordability, or trade value. Prompts
require evidence citations and prohibit unsupported facts. Generated prose can
still violate instructions; output is not a validated executable trade.

## Verification

Run from the project root:

```bash
backend/.venv/bin/python -m unittest discover -s backend -p 'test_*.py' -q
backend/.venv/bin/python -m unittest discover -s data -p 'test_*.py' -q
npm test
npm run lint
npm run build
node .codex/skills/verify/scripts/verify.mjs all
```

RAG tests use temporary SQLite databases and real Chroma collections with a
deterministic test embedding function. They need no network or model service.
The browser verification uses the installed Ollama model and retains screenshots
and generated text under `artifacts/verify/`.
