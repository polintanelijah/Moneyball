"""Build an immutable, locally embedded index from the simulator's SQL data."""

import hashlib
import json
import math
import os
import sqlite3
import tempfile
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path

from catalog import DATABASE_PATH, TEAM_NAMES
from needs import position_needs

STORE_PATH = Path(os.getenv("RAG_STORE_PATH", os.getenv("CONTRACT_STORE_PATH", DATABASE_PATH.with_name("chroma_db"))))
SCHEMA_VERSION = 1
MANIFEST = "rag_manifest.json"
REBUILD = "Run backend/.venv/bin/python -m data.build_chroma_db from the project root."
CONTRACT_URL = "https://github.com/nflverse/nflverse-data/releases/tag/contracts"
CAP_URL = "https://overthecap.com/salary-cap-space"
CHART_URL = "https://github.com/nflverse/nfldata"


def money(value):
    return f"${value:,.0f}" if value is not None and math.isfinite(value) else "unknown"


@dataclass(frozen=True)
class Document:
    id: str
    text: str
    metadata: dict


@dataclass
class Snapshot:
    year: int
    catalog: dict
    documents: dict[str, Document]
    fingerprint: str


def load_snapshot(db_path=DATABASE_PATH, year=None):
    year = year or date.today().year
    with sqlite3.connect(f"file:{Path(db_path).resolve()}?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("BEGIN")
        tables = {
            table: [dict(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY rowid")]
            for table in ("players", "contracts", "picks", "draft_charts")
        }
        has_cap = conn.execute("SELECT 1 FROM sqlite_master WHERE name='team_cap' AND type='table'").fetchone()
        caps = [dict(row) for row in conn.execute("SELECT * FROM team_cap ORDER BY team, year")] if has_cap else []

    contracts = {(row["player_id"], row["year"]): row for row in tables["contracts"]}
    cap_rows = {(row["team"], row["year"]): row for row in caps}
    charts = {row["pick_number"]: row for row in tables["draft_charts"]}
    players = [
        {"id": row["player_id"], "name": row["name"], "position": row["position"], "team": row["team"],
         "capHit": contracts.get((row["player_id"], year), {}).get("cap_hit")}
        for row in tables["players"] if row["team"] in TEAM_NAMES
    ]
    players.sort(key=lambda player: (player["name"], player["id"]))
    if not players:
        raise ValueError("The roster is empty; import roster data before building RAG.")
    teams = [{"id": code, "name": name, "capSpace": cap_rows.get((code, year), {}).get("cap_space")}
             for code, name in TEAM_NAMES.items()]
    teams.sort(key=lambda team: team["name"])
    picks = [
        {"id": row["pick_id"], "team": row["team"], "year": row["year"], "round": row["round"],
         "projectedPick": row["pick_number"],
         "hillValue": charts.get(row["pick_number"], {}).get("rich_hill_value"),
         "johnsonValue": charts.get(row["pick_number"], {}).get("jimmy_johnson_value")}
        for row in tables["picks"] if row["team"] in TEAM_NAMES
    ]
    picks.sort(key=lambda pick: (pick["team"], pick["year"], pick["round"], pick["id"]))
    documents = {}

    def add(doc_id, text, kind, title, source, url, **metadata):
        documents[doc_id] = Document(doc_id, text, {
            "kind": kind, "title": title, "source": source, "url": url, "season": year, **metadata,
        })

    for player in players:
        lines = [f"{player['name']} ({player['position']}), roster team {player['team']}, player ID {player['id']}."]
        for season in range(year, year + 3):
            row = contracts.get((player["id"], season), {})
            lines.append(
                f"{season}: cap hit {money(row.get('cap_hit'))}; base salary {money(row.get('base_salary'))}; "
                f"estimated release dead money {money(row.get('dead_money'))}; "
                f"contract length {row.get('contract_length') or 'unknown'} years."
            )
        add(f"player:{player['id']}", "\n".join(lines), "player", player["name"],
            "moneyball.db:players (nflverse); contracts (nflverse/OverTheCap, including OTC overrides)",
            CONTRACT_URL, player_id=player["id"], team=player["team"], position=player["position"])

    for team in teams:
        lines = [f"{team['name']} ({team['id']})."]
        for season in range(year, year + 3):
            row = cap_rows.get((team["id"], season), {})
            lines.append(f"{season}{' projection' if season > year else ''}: cap space {money(row.get('cap_space'))}; "
                         f"effective cap space {money(row.get('effective_cap_space'))}; "
                         f"dead money {money(row.get('dead_money'))}.")
        lines.append("Roster depth needs (counts include reserve and practice squad; depth is not talent):")
        lines.extend(f"{need['position']}: count {need['teamCount']}, league average {need['leagueAverage']}, gap {need['gap']}."
                     for need in position_needs(players, team["id"])[:5])
        add(f"team:{team['id']}", "\n".join(lines), "team", team["name"],
            "moneyball.db:team_cap (OverTheCap); roster depth computed from players (nflverse)", CAP_URL, team=team["id"])

    for pick in picks:
        add(f"pick:{pick['id']}",
            f"{pick['id']}: owned by {pick['team']}; {pick['year']} round {pick['round']}; "
            f"projected slot #{pick['projectedPick']}; Rich Hill {pick['hillValue']} points; "
            f"Jimmy Johnson {pick['johnsonValue']} points. Ownership is seeded, not real traded-pick tracking. "
            "Slots are projected mid-round; future years are not discounted.",
            "pick", pick["id"], "moneyball.db:picks (simulator seed); draft_charts (nflverse nfldata)",
            CHART_URL, team=pick["team"], draft_year=pick["year"])

    payload = {"schema": SCHEMA_VERSION, "year": year, "tables": tables, "team_cap": caps,
               "documents": [{"id": doc.id, "text": doc.text, "metadata": doc.metadata}
                             for doc in sorted(documents.values(), key=lambda doc: doc.id)]}
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False).encode()).hexdigest()
    return Snapshot(year, {"teams": teams, "players": players, "picks": picks}, documents, fingerprint)


@lru_cache(maxsize=4)
def vector_client(store_path):
    import chromadb
    from chromadb.config import Settings
    return chromadb.PersistentClient(path=str(store_path), settings=Settings(anonymized_telemetry=False))


def open_index(snapshot, store_path=STORE_PATH):
    path = Path(store_path)
    try:
        manifest = json.loads((path / MANIFEST).read_text())
    except (OSError, ValueError) as exc:
        raise ValueError(f"RAG index is missing or unreadable. {REBUILD}") from exc
    if (not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA_VERSION
            or manifest.get("fingerprint") != snapshot.fingerprint or manifest.get("year") != snapshot.year):
        raise ValueError(f"RAG index is stale for the current database or season. {REBUILD}")
    try:
        collection = vector_client(str(path.resolve())).get_collection(manifest["collection"])
        if collection.count() != len(snapshot.documents):
            raise ValueError("Incomplete collection")
    except Exception as exc:
        raise ValueError(f"RAG index is incomplete. {REBUILD}") from exc
    return collection, manifest


def build_index(db_path=DATABASE_PATH, store_path=STORE_PATH, year=None, embedding_function=None):
    snapshot = load_snapshot(db_path, year)
    path = Path(store_path)
    path.mkdir(parents=True, exist_ok=True)
    try:
        _, manifest = open_index(snapshot, path)
        return manifest
    except ValueError:
        pass
    client = vector_client(str(path.resolve()))
    name = f"moneyball_{snapshot.fingerprint[:16]}_{uuid.uuid4().hex[:8]}"
    kwargs = {"embedding_function": embedding_function} if embedding_function is not None else {}
    collection = client.create_collection(name, metadata={"hnsw:space": "cosine"}, **kwargs)
    try:
        docs = list(snapshot.documents.values())
        for start in range(0, len(docs), 100):
            batch = docs[start:start + 100]
            collection.add(ids=[doc.id for doc in batch], documents=[doc.text for doc in batch],
                           metadatas=[doc.metadata for doc in batch])
        if collection.count() != len(docs):
            raise ValueError("RAG build did not index every document")
        manifest = {"schema": SCHEMA_VERSION, "year": snapshot.year, "fingerprint": snapshot.fingerprint,
                    "collection": name, "count": len(docs), "indexedAt": datetime.now(timezone.utc).isoformat()}
        with tempfile.NamedTemporaryFile(mode="w", dir=path, prefix="manifest-", suffix=".tmp", delete=False) as file:
            temp_path = Path(file.name)
            json.dump(manifest, file)
        try:
            os.replace(temp_path, path / MANIFEST)
        finally:
            temp_path.unlink(missing_ok=True)
        return manifest
    except BaseException:
        client.delete_collection(name)
        raise
