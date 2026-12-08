"""Fill the contracts table with per-season cap figures from nflverse/OverTheCap.

Source: nflverse historical_contracts.parquet (OverTheCap data, CC BY 4.0).
Each active contract carries a season-by-season breakdown (season_history) in
millions of dollars. This script stores one row per player per season from
--from-year onward, converted to whole dollars, for players already in the
players table (matched on gsis_id).

Columns written:
  base_salary      base salary for that season
  cap_hit          OTC cap number for that season
  dead_money       estimated dead cap if released before June 1 of that season:
                   remaining prorated bonus (that season onward) plus remaining
                   guaranteed salary (that season onward). OTC does not separate
                   injury-only guarantees, so treat this as an upper estimate.
  contract_length  total years of the active contract

Contracts signed in 2026 that OTC has not broken down by season yet have no
season rows here; data/load_cap_overrides.py fills those from OTC team pages.

Usage (from the project root):
  python data/load_contracts.py
  python data/load_contracts.py --source path/to/historical_contracts.parquet
"""

import argparse
import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd


DATABASE_PATH = Path(__file__).with_name("moneyball.db")
SOURCE = "https://github.com/nflverse/nflverse-data/releases/download/contracts/historical_contracts.parquet"

OTC_TEAMS = {
    "Cardinals": "ARI", "Falcons": "ATL", "Ravens": "BAL", "Bills": "BUF", "Panthers": "CAR",
    "Bears": "CHI", "Bengals": "CIN", "Browns": "CLE", "Cowboys": "DAL", "Broncos": "DEN",
    "Lions": "DET", "Packers": "GB", "Texans": "HOU", "Colts": "IND", "Jaguars": "JAX",
    "Chiefs": "KC", "Chargers": "LAC", "Rams": "LAR", "Raiders": "LV", "Dolphins": "MIA",
    "Vikings": "MIN", "Patriots": "NE", "Saints": "NO", "Giants": "NYG", "Jets": "NYJ",
    "Eagles": "PHI", "Steelers": "PIT", "Seahawks": "SEA", "49ers": "SF", "Buccaneers": "TB",
    "Titans": "TEN", "Commanders": "WAS",
}


def number(value):
    value = pd.to_numeric(value, errors="coerce")
    return 0.0 if pd.isna(value) else float(value)


def dollars(millions):
    return round(millions * 1_000_000)


def contract_rows(contract, from_year):
    seasons = sorted(
        (s for s in contract.season_history if str(s.get("year") or "").isdigit()),
        key=lambda s: int(s["year"]),
    )
    rows = []
    for index, season in enumerate(seasons):
        year = int(season["year"])
        if year < from_year or pd.isna(pd.to_numeric(season.get("cap_number"), errors="coerce")):
            continue
        remaining = seasons[index:]
        dead = sum(number(s.get("prorated_bonus")) + number(s.get("guaranteed_salary")) for s in remaining)
        rows.append((
            contract.gsis_id,
            year,
            dollars(number(season.get("base_salary"))),
            dollars(number(season.get("cap_number"))),
            dollars(dead),
            int(contract.years) if pd.notna(contract.years) else None,
        ))
    return rows


def load_contracts(source=SOURCE, db_path=DATABASE_PATH, from_year=None):
    from_year = from_year or date.today().year
    frame = pd.read_parquet(source)
    frame = frame.loc[frame["is_active"].eq(True) & frame["gsis_id"].notna()]

    with sqlite3.connect(db_path) as connection:
        roster = dict(connection.execute("SELECT player_id, team FROM players"))
        frame = frame.loc[frame["gsis_id"].isin(roster)].copy()
        # A few players have two active rows (e.g. waived and re-signed). Prefer the
        # contract with the player's current roster team, then the most recent one.
        frame["team_match"] = frame["team"].map(OTC_TEAMS).eq(frame["gsis_id"].map(roster))
        frame = frame.sort_values(["team_match", "year_signed"]).drop_duplicates("gsis_id", keep="last")

        rows = [row for contract in frame.itertuples(index=False) for row in contract_rows(contract, from_year)]
        connection.execute("DELETE FROM contracts WHERE year >= ?", (from_year,))
        connection.executemany(
            "INSERT INTO contracts (player_id, year, base_salary, cap_hit, dead_money, contract_length) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )
    return len(rows), len({row[0] for row in rows if row[1] == from_year})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load per-season contract figures into moneyball.db")
    parser.add_argument("--source", default=SOURCE, help="Contract Parquet file or URL")
    parser.add_argument("--from-year", type=int, help="First season to store (default: current year)")
    args = parser.parse_args()
    total, current = load_contracts(args.source, from_year=args.from_year)
    print(f"Stored {total} contract-season rows; {current} players have a {args.from_year or date.today().year} cap hit")
