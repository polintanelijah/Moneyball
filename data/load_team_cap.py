"""Load team salary cap space into moneyball.db.

team_cap.csv was copied from OverTheCap's salary cap space page
(https://overthecap.com/salary-cap-space) on December 6, 2026, and checked
row by row against the live page. 2027 figures are OTC projections.

Usage (from the project root):
  python data/load_team_cap.py
"""

import csv
import sqlite3
from pathlib import Path


DATABASE_PATH = Path(__file__).with_name("moneyball.db")
SOURCE = Path(__file__).with_name("team_cap.csv")
COLUMNS = ("team", "year", "salary_cap", "cap_space", "effective_cap_space", "active_cap_spending", "dead_money")


def load_team_cap(source=SOURCE, db_path=DATABASE_PATH):
    with open(source, newline="", encoding="utf-8") as file:
        rows = [tuple(row[column] for column in COLUMNS) for row in csv.DictReader(file)]

    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS team_cap (
                team TEXT, year INTEGER, salary_cap REAL, cap_space REAL,
                effective_cap_space REAL, active_cap_spending REAL, dead_money REAL,
                PRIMARY KEY (team, year)
            )
            """
        )
        connection.executemany(
            f"INSERT OR REPLACE INTO team_cap ({', '.join(COLUMNS)}) VALUES ({', '.join('?' * len(COLUMNS))})",
            rows,
        )
    return len(rows)


if __name__ == "__main__":
    print(f"Loaded {load_team_cap()} team cap rows from {SOURCE.name}")
