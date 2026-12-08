"""Add 2026 cap figures that the nflverse contract release does not break down yet.

Contracts signed in 2026 (rookies, new signings, practice squad) have no
season-by-season rows in historical_contracts.parquet. otc_cap_2026.csv holds
their 2026 figures copied from OverTheCap team pages (overthecap.com/salary-cap/<team>)
on December 6, 2026: active roster, practice squad, injured reserve and NFI lists.
Active-roster rows include base salary and OTC's pre-June 1 dead money; the
reserve and practice squad lists only publish the cap number.

Rows are only added for players who have no contract row for that year, so run
this after data/load_contracts.py.

Usage (from the project root):
  python data/load_cap_overrides.py
"""

import csv
import sqlite3
from pathlib import Path


DATABASE_PATH = Path(__file__).with_name("moneyball.db")
SOURCE = Path(__file__).with_name("otc_cap_2026.csv")


def amount(value):
    return float(value) if value not in ("", None) else None


def load_overrides(source=SOURCE, db_path=DATABASE_PATH):
    with open(source, newline="", encoding="utf-8") as file:
        rows = [
            (row["player_id"], int(row["year"]), amount(row["base_salary"]),
             amount(row["cap_hit"]), amount(row["dead_money"]))
            for row in csv.DictReader(file)
        ]

    with sqlite3.connect(db_path) as connection:
        before = connection.total_changes
        connection.executemany(
            """
            INSERT INTO contracts (player_id, year, base_salary, cap_hit, dead_money, contract_length)
            SELECT ?1, ?2, ?3, ?4, ?5, NULL
            WHERE EXISTS (SELECT 1 FROM players WHERE player_id = ?1)
              AND NOT EXISTS (SELECT 1 FROM contracts WHERE player_id = ?1 AND year = ?2)
            """,
            rows,
        )
        return connection.total_changes - before


if __name__ == "__main__":
    print(f"Added {load_overrides()} cap figures from {SOURCE.name}")
