import sqlite3
import tempfile
import unittest
from pathlib import Path

from picks import load_picks, resolve_picks


class PicksTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.db_path = Path(self.directory.name) / "picks.db"
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "CREATE TABLE picks (pick_id TEXT PRIMARY KEY, team TEXT, year INTEGER, "
                "round INTEGER, pick_number INTEGER)"
            )
            connection.execute(
                "CREATE TABLE draft_charts (pick_number INTEGER PRIMARY KEY, "
                "jimmy_johnson_value REAL, rich_hill_value REAL, fitz_spiel_value REAL)"
            )
            connection.executemany(
                "INSERT INTO picks VALUES (?, ?, ?, ?, ?)",
                [("DET-2027-R1", "DET", 2027, 1, 16), ("DEN-2027-R7", "DEN", 2027, 7, 208)],
            )
            connection.execute("INSERT INTO draft_charts VALUES (16, 1000.0, 305.41, 200.0)")

    def test_load_picks_joins_chart_values(self):
        picks = {pick["id"]: pick for pick in load_picks(self.db_path)}
        self.assertEqual(picks["DET-2027-R1"], {
            "id": "DET-2027-R1", "team": "DET", "year": 2027, "round": 1,
            "projectedPick": 16, "hillValue": 305.41, "johnsonValue": 1000.0,
        })

    def test_missing_chart_row_gives_none(self):
        picks = {pick["id"]: pick for pick in load_picks(self.db_path)}
        self.assertIsNone(picks["DEN-2027-R7"]["hillValue"])
        self.assertIsNone(picks["DEN-2027-R7"]["johnsonValue"])

    def test_resolve_keeps_order(self):
        with sqlite3.connect(self.db_path) as connection:
            connection.execute("INSERT INTO picks VALUES ('DET-2027-R7', 'DET', 2027, 7, 208)")
        resolved = resolve_picks(["DET-2027-R7", "DET-2027-R1"], "DET", self.db_path)
        self.assertEqual([pick["id"] for pick in resolved], ["DET-2027-R7", "DET-2027-R1"])

    def test_resolve_rejects_unknown(self):
        with self.assertRaisesRegex(ValueError, "^Unknown draft pick: NOPE-2027-R1$"):
            resolve_picks(["NOPE-2027-R1"], "DET", self.db_path)

    def test_resolve_rejects_foreign(self):
        with self.assertRaisesRegex(ValueError, "^DEN-2027-R7 is not owned by DET$"):
            resolve_picks(["DEN-2027-R7"], "DET", self.db_path)

    def test_resolve_rejects_duplicate(self):
        with self.assertRaisesRegex(ValueError, "^Duplicate draft pick: DET-2027-R1$"):
            resolve_picks(["DET-2027-R1", "DET-2027-R1"], "DET", self.db_path)


if __name__ == "__main__":
    unittest.main()
