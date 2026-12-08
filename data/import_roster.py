import argparse
import csv
import sqlite3
from pathlib import Path
from urllib.request import urlopen


DATABASE_PATH = Path(__file__).with_name("moneyball.db")
ROSTER_URL = "https://github.com/nflverse/nflverse-data/releases/download/rosters/roster_2026.csv"
ROSTER_STATUSES = {"ACT", "DEV", "INA", "RES"}
TEAM_ALIASES = {"LA": "LAR"}


def read_roster(source):
    if source:
        with open(source, newline="", encoding="utf-8-sig") as file:
            return list(csv.DictReader(file))

    with urlopen(ROSTER_URL, timeout=30) as response:
        return list(csv.DictReader(line.decode("utf-8-sig") for line in response))


def import_roster(rows, db_path=DATABASE_PATH, prune=False):
    players = {}
    for row in rows:
        if row["status"] not in ROSTER_STATUSES or not row["gsis_id"]:
            continue
        team = TEAM_ALIASES.get(row["team"], row["team"])
        if not team or not row["full_name"] or not row["position"]:
            continue
        players[row["gsis_id"]] = (row["gsis_id"], row["full_name"], row["position"], team)

    if not players:
        raise ValueError("The roster contains no selectable players.")

    with sqlite3.connect(db_path) as connection:
        connection.executemany(
            """
            INSERT INTO players (player_id, name, position, team)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(player_id) DO UPDATE SET
                name=excluded.name, position=excluded.position, team=excluded.team
            """,
            players.values(),
        )
        if prune:
            # Drop players no longer on a roster (cut, retired, traded away) and their contracts.
            connection.execute("CREATE TEMP TABLE current_ids (player_id TEXT PRIMARY KEY)")
            connection.executemany("INSERT INTO current_ids VALUES (?)", ((key,) for key in players))
            connection.execute("DELETE FROM contracts WHERE player_id NOT IN (SELECT player_id FROM current_ids)")
            connection.execute("DELETE FROM players WHERE player_id NOT IN (SELECT player_id FROM current_ids)")
    return len(players)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import the 2026 nflverse roster into moneyball.db")
    parser.add_argument("--file", type=Path, help="Use a local roster CSV instead of downloading it")
    parser.add_argument("--prune", action="store_true", help="Remove players who are no longer on a roster")
    args = parser.parse_args()
    print(f"Imported {import_roster(read_roster(args.file), prune=args.prune)} players into {DATABASE_PATH}")
