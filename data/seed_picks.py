import sqlite3
from pathlib import Path


DATABASE_PATH = Path(__file__).with_name("moneyball.db")
TEAMS = (
    "ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET",
    "GB", "HOU", "IND", "JAX", "KC", "LAC", "LAR", "LV", "MIA", "MIN", "NE", "NO",
    "NYG", "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WAS",
)
ROUNDS = range(1, 8)


def seed_picks(db_path=DATABASE_PATH, years=(2027, 2028)):
    # The draft order is not known yet, so every pick sits mid-round.
    rows = [
        (f"{team}-{year}-R{round_}", team, year, round_, (round_ - 1) * 32 + 16)
        for year in years
        for round_ in ROUNDS
        for team in TEAMS
    ]
    placeholders = ", ".join("?" for _ in years)

    with sqlite3.connect(db_path) as connection:
        connection.execute(f"DELETE FROM picks WHERE year IN ({placeholders})", years)
        connection.executemany(
            "INSERT INTO picks (pick_id, team, year, round, pick_number) VALUES (?, ?, ?, ?, ?)",
            rows,
        )
    return len(rows)


if __name__ == "__main__":
    print(f"Seeded {seed_picks()} draft picks into {DATABASE_PATH}")
