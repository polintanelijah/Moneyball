import sqlite3
from pathlib import Path

from catalog import DATABASE_PATH


def _query(db_path, where="", params=()):
    with sqlite3.connect(f"file:{Path(db_path).resolve()}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        return connection.execute(
            f"""
            SELECT p.pick_id, p.team, p.year, p.round, p.pick_number,
                   d.rich_hill_value, d.jimmy_johnson_value
            FROM picks AS p
            LEFT JOIN draft_charts AS d USING (pick_number)
            {where}
            ORDER BY p.team, p.year, p.round
            """,
            params,
        ).fetchall()


def _to_item(row):
    return {
        "id": row["pick_id"],
        "team": row["team"],
        "year": row["year"],
        "round": row["round"],
        "projectedPick": row["pick_number"],
        "hillValue": row["rich_hill_value"],
        "johnsonValue": row["jimmy_johnson_value"],
    }


def load_picks(db_path=DATABASE_PATH):
    return [_to_item(row) for row in _query(db_path)]


def resolve_picks(ids, team, db_path=DATABASE_PATH):
    seen = set()
    for pick_id in ids:
        if pick_id in seen:
            raise ValueError(f"Duplicate draft pick: {pick_id}")
        seen.add(pick_id)
    if not ids:
        return []

    placeholders = ",".join("?" * len(ids))
    found = {
        row["pick_id"]: _to_item(row)
        for row in _query(db_path, f"WHERE p.pick_id IN ({placeholders})", tuple(ids))
    }
    for pick_id in ids:
        if pick_id not in found:
            raise ValueError(f"Unknown draft pick: {pick_id}")
    for pick_id in ids:
        if found[pick_id]["team"] != team:
            raise ValueError(f"{pick_id} is not owned by {team}")
    return [found[pick_id] for pick_id in ids]
