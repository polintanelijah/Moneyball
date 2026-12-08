import sqlite3
import tempfile
import unittest
from pathlib import Path

import httpx

from catalog import load_catalog
from main import app


class CatalogTests(unittest.IsolatedAsyncioTestCase):
    async def test_catalog_endpoint_exposes_all_rostered_teams_and_players(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/catalog")

        self.assertEqual(response.status_code, 200)
        catalog = response.json()
        self.assertEqual(len(catalog["teams"]), 32)
        self.assertGreater(len(catalog["players"]), 2000)
        self.assertEqual({player["team"] for player in catalog["players"]},
                         {team["id"] for team in catalog["teams"]})
        self.assertTrue(any(player["team"] == "LAR" for player in catalog["players"]))
        with_cap = [player for player in catalog["players"] if player["capHit"] is not None]
        self.assertGreater(len(with_cap) / len(catalog["players"]), 0.9)
        self.assertTrue(all(team["capSpace"] is not None for team in catalog["teams"]))

    def test_only_current_year_contract_is_shown(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "catalog.db"
            with sqlite3.connect(db_path) as connection:
                connection.execute("CREATE TABLE players (player_id TEXT, name TEXT, position TEXT, team TEXT)")
                connection.execute("CREATE TABLE contracts (player_id TEXT, year INTEGER, cap_hit REAL)")
                connection.execute("INSERT INTO players VALUES ('42', 'Test Player', 'WR', 'DET')")
                connection.executemany("INSERT INTO contracts VALUES ('42', ?, ?)",
                                       [(2025, 1000000), (2026, 2000000)])

            self.assertEqual(load_catalog(db_path, 2026)["players"][0]["capHit"], 2000000)
            self.assertIsNone(load_catalog(db_path, 2027)["players"][0]["capHit"])
            self.assertIsNone(load_catalog(db_path, 2026)["teams"][0]["capSpace"])

    def test_team_cap_space_comes_from_team_cap_table(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "catalog.db"
            with sqlite3.connect(db_path) as connection:
                connection.execute("CREATE TABLE players (player_id TEXT, name TEXT, position TEXT, team TEXT)")
                connection.execute("CREATE TABLE contracts (player_id TEXT, year INTEGER, cap_hit REAL)")
                connection.execute("CREATE TABLE team_cap (team TEXT, year INTEGER, cap_space REAL)")
                connection.executemany("INSERT INTO team_cap VALUES ('DET', ?, ?)",
                                       [(2026, 32381049), (2027, 94626057)])

            teams = {team["id"]: team for team in load_catalog(db_path, 2026)["teams"]}
            self.assertEqual(teams["DET"]["capSpace"], 32381049)
            self.assertIsNone(teams["KC"]["capSpace"])


if __name__ == "__main__":
    unittest.main()
