import sqlite3
import tempfile
import unittest
from pathlib import Path

from data.seed_picks import seed_picks


PICKS_DDL = """
    CREATE TABLE picks (
        pick_id TEXT PRIMARY KEY,
        team TEXT,
        year INTEGER,
        round INTEGER,
        pick_number INTEGER
    )
"""


class SeedPicksTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db_path = Path(directory.name) / "test.db"
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(PICKS_DDL)

    def count(self):
        with sqlite3.connect(self.db_path) as connection:
            return connection.execute("SELECT COUNT(*) FROM picks").fetchone()[0]

    def row(self, pick_id):
        with sqlite3.connect(self.db_path) as connection:
            return connection.execute(
                "SELECT team, year, round, pick_number FROM picks WHERE pick_id = ?",
                (pick_id,),
            ).fetchone()

    def test_seeds_every_team_round_and_year(self):
        self.assertEqual(seed_picks(self.db_path), 448)
        self.assertEqual(self.row("DET-2027-R1"), ("DET", 2027, 1, 16))
        self.assertEqual(self.row("SF-2028-R7")[3], 208)

    def test_reseeding_replaces_rows(self):
        seed_picks(self.db_path)
        seed_picks(self.db_path)
        self.assertEqual(self.count(), 448)

    def test_reseeding_one_year_keeps_other_years(self):
        seed_picks(self.db_path)
        self.assertEqual(seed_picks(self.db_path, (2027,)), 224)
        self.assertEqual(self.count(), 448)


if __name__ == "__main__":
    unittest.main()
