import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from chromadb.api.types import EmbeddingFunction
from chromadb.utils.embedding_functions import register_embedding_function

import main
import rag
from catalog import load_catalog
from prompt import build_trade_prompt
from rag import Retriever, check_prompt
from rag_index import MANIFEST, build_index, load_snapshot, open_index
from schemas import TradeRequest
from suggest_prompt import build_suggestion_prompt
from suggest_prompt import SUGGEST_SYSTEM_PROMPT


@register_embedding_function
class TestEmbedding(EmbeddingFunction):
    """Exercise real Chroma persistence and filters without downloading a model."""

    def __init__(self):
        pass

    def __call__(self, input):
        return [[float(value) / 255 for value in hashlib.sha256(text.encode()).digest()] for text in input]

    @staticmethod
    def name():
        return "moneyball_test"

    def get_config(self):
        return {}

    @staticmethod
    def build_from_config(config):
        return TestEmbedding()


class RagFixture:
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "source.db"
        self.store = Path(self.temp.name) / "index"
        with sqlite3.connect(self.db) as conn:
            conn.executescript("""
                CREATE TABLE players (player_id TEXT PRIMARY KEY, name TEXT, position TEXT, team TEXT);
                CREATE TABLE contracts (player_id TEXT, year INTEGER, base_salary REAL, cap_hit REAL,
                                        dead_money REAL, contract_length INTEGER);
                CREATE TABLE team_cap (team TEXT, year INTEGER, cap_space REAL, effective_cap_space REAL, dead_money REAL);
                CREATE TABLE picks (pick_id TEXT PRIMARY KEY, team TEXT, year INTEGER, round INTEGER, pick_number INTEGER);
                CREATE TABLE draft_charts (pick_number INTEGER, rich_hill_value REAL, jimmy_johnson_value REAL);
                INSERT INTO players VALUES ('a', 'Same Name', 'WR', 'DET'), ('b', 'Same Name', 'WR', 'DEN'),
                                           ('c', 'Other WR', 'WR', 'DEN'), ('d', 'Third WR', 'WR', 'DEN'),
                                           ('e', 'Detroit QB', 'QB', 'DET'), ('f', 'Denver QB', 'QB', 'DEN');
                INSERT INTO contracts VALUES ('a', 2026, 1000000, 2000000, 3000000, 3),
                                             ('a', 2027, 4000000, 5000000, 0, 3),
                                             ('b', 2026, 500000, 700000, NULL, NULL);
                INSERT INTO team_cap VALUES ('DET', 2026, 10000000, 9000000, 500000),
                                            ('DET', 2027, 20000000, 19000000, 0),
                                            ('DEN', 2026, -1000000, -2000000, 0);
                INSERT INTO picks VALUES ('DET-2027-R1', 'DET', 2027, 1, 16), ('DEN-2027-R1', 'DEN', 2027, 1, 16);
                INSERT INTO draft_charts VALUES (16, 305.41, 1000);
            """)
        self.manifest = build_index(self.db, self.store, 2026, TestEmbedding())

    def retriever(self):
        return Retriever(self.db, self.store, 2026)

    def request(self, **changes):
        data = {
            "teamA": {"id": "DET", "name": "FORGED TEAM", "capSpace": 999},
            "teamB": {"id": "DEN", "name": "FORGED TEAM", "capSpace": 999},
            "teamAPlayers": [{"id": "a", "name": "FORGED PLAYER", "position": "QB", "team": "DEN", "capHit": 999}],
            "teamBPlayers": [{"id": "b", "name": "FORGED PLAYER", "position": "QB", "team": "DET", "capHit": 999}],
            "teamAPickIds": ["DET-2027-R1"], "teamBPickIds": [],
        }
        return TradeRequest(**(data | changes))


class RagTests(RagFixture, unittest.TestCase):
    def test_snapshot_matches_the_public_catalog(self):
        self.assertEqual(load_snapshot(self.db, 2026).catalog, load_catalog(self.db, 2026))

    def test_exact_identity_and_server_numbers_reach_prompt(self):
        resolved, a_picks, b_picks, evidence = self.retriever().trade(self.request())
        prompt = check_prompt(build_trade_prompt(resolved, evidence.text, a_picks, b_picks))
        self.assertNotIn("FORGED", prompt)
        self.assertEqual(resolved.teamA.capSpace, 10000000)
        self.assertEqual(resolved.teamAPlayers[0].capHit, 2000000)
        self.assertIn("Same Name (WR, cap hit $2,000,000) — moving FROM Detroit Lions TO Denver Broncos", prompt)
        self.assertIn("Same Name (WR, cap hit $700,000) — moving FROM Denver Broncos TO Detroit Lions", prompt)
        self.assertIn("2027 Round 1 (proj. #16) — 305 pts (Jimmy Johnson 1000)", prompt)
        self.assertIn("Detroit Lions draft value sent: 305 pts", prompt)
        self.assertIn("Denver Broncos draft value sent: 0 pts", prompt)
        self.assertIn("2027: cap hit $5,000,000", prompt)
        self.assertIn("2027 projection: cap space $20,000,000", prompt)
        self.assertIn("estimated release dead money $0", prompt)
        self.assertIn("2028: cap hit unknown", prompt)
        self.assertIn("APY is not the current-year cap hit", prompt)
        self.assertIn("NOT trade-specific dead cap", prompt)
        self.assertEqual(len(evidence.sources), 5)
        self.assertEqual({source['documentId'] for source in evidence.sources},
                         {'team:DET', 'team:DEN', 'player:a', 'player:b', 'pick:DET-2027-R1'})

    def test_invalid_assets_are_rejected(self):
        base = self.request()
        cases = [
            ({"teamB": base.teamA}, "different teams"),
            ({"teamA": base.teamA.model_copy(update={"id": "ZZZ"})}, "Unknown team"),
            ({"teamAPlayers": [base.teamAPlayers[0]] * 2}, "Duplicate player"),
            ({"teamAPlayers": base.teamBPlayers}, "not on DET"),
            ({"teamAPlayers": [base.teamAPlayers[0].model_copy(update={"id": "missing"})]}, "not on DET"),
            ({"teamAPickIds": ["DET-2027-R1"] * 2}, "Duplicate draft pick"),
            ({"teamAPickIds": ["DEN-2027-R1"]}, "not owned by DET"),
            ({"teamAPickIds": ["missing"]}, "Unknown draft pick"),
            ({"teamAPlayers": [], "teamBPlayers": [], "teamAPickIds": []}, "at least one"),
        ]
        retriever = self.retriever()
        for changes, message in cases:
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, message):
                retriever.trade(base.model_copy(update=changes))

    def test_pick_only_trade_preserves_direction(self):
        resolved, picks, other, evidence = self.retriever().trade(self.request(teamAPlayers=[], teamBPlayers=[]))
        prompt = build_trade_prompt(resolved, evidence.text, picks, other)
        self.assertIn("Denver Broncos SENDS to Detroit Lions (so Detroit Lions RECEIVES):\n  - nothing", prompt)
        self.assertIn("2027 Round 1", prompt)

    def test_semantic_search_is_filtered_to_surplus_at_needed_positions(self):
        team, needs, candidates, picks, evidence = self.retriever().suggestions("DET")
        self.assertEqual(len(candidates), 2)
        self.assertTrue(all(player['team'] == 'DEN' and player['position'] == 'WR' for player in candidates))
        self.assertEqual([pick['id'] for pick in picks], ['DET-2027-R1'])
        prompt = check_prompt(build_suggestion_prompt(team['name'], needs, candidates, evidence.text, picks))
        self.assertIn("Only suggest players from the CANDIDATES list", prompt)
        self.assertNotIn("Salary cap data is unavailable", prompt)
        self.assertNotIn("DEN-2027-R1", prompt)
        self.assertIn("### Trade Idea 3", prompt)
        self.assertIn("cap space $10,000,000", prompt)

    def test_no_surplus_has_no_candidates_and_does_not_invent_ideas(self):
        team, needs, candidates, picks, evidence = self.retriever().suggestions("DEN")
        self.assertEqual(candidates, [])
        prompt = build_suggestion_prompt(team['name'], needs, candidates, evidence.text, picks)
        self.assertIn("No candidate players were found", prompt)
        self.assertIn("No trade can be suggested", prompt)
        self.assertNotIn("### Trade Idea", prompt)

    def test_rebuild_is_idempotent_and_changed_data_or_season_is_stale(self):
        self.assertEqual(build_index(self.db, self.store, 2026, TestEmbedding()), self.manifest)
        with self.assertRaisesRegex(ValueError, "stale"):
            open_index(load_snapshot(self.db, 2027), self.store)
        with sqlite3.connect(self.db) as conn:
            conn.execute("UPDATE contracts SET cap_hit=1 WHERE player_id='a'")
        with self.assertRaisesRegex(ValueError, "stale"):
            self.retriever()
        rebuilt = build_index(self.db, self.store, 2026, TestEmbedding())
        self.assertNotEqual(rebuilt['collection'], self.manifest['collection'])
        self.assertIn("cap hit $1;", self.retriever().evidence(['player:a']).text)

    def test_failed_rebuild_preserves_published_index(self):
        before = (self.store / MANIFEST).read_text()
        snapshot = load_snapshot(self.db, 2026)
        with sqlite3.connect(self.db) as conn:
            conn.execute("DELETE FROM players WHERE player_id='a'")
        with patch('chromadb.api.models.Collection.Collection.add', side_effect=RuntimeError('embedding failed')):
            with self.assertRaisesRegex(RuntimeError, 'embedding failed'):
                build_index(self.db, self.store, 2026, TestEmbedding())
        self.assertEqual((self.store / MANIFEST).read_text(), before)
        self.assertEqual(open_index(snapshot, self.store)[0].count(), self.manifest['count'])

    def test_missing_or_tampered_evidence_cannot_reach_generation(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            Retriever(self.db, self.store / 'absent', 2026)
        retriever = self.retriever()
        retriever.collection.update(ids=['player:a'], documents=['Wrong contract'], embeddings=[[0.1] * 32])
        with self.assertRaisesRegex(ValueError, 'differs'):
            retriever.trade(self.request())
        retriever.collection.delete(ids=['player:a'])
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            self.retriever()

    def test_context_and_prompt_budgets_reject_instead_of_dropping_assets(self):
        with patch.object(rag, 'MAX_CONTEXT_CHARS', 10), self.assertRaisesRegex(ValueError, 'budget'):
            self.retriever().trade(self.request())
        with self.assertRaisesRegex(ValueError, 'budget'):
            check_prompt('x' * (rag.MAX_PROMPT_CHARS + 1))


class RagApiTests(RagFixture, unittest.IsolatedAsyncioTestCase):
    async def post(self, url, data):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url='http://test') as client:
            return await client.post(url, json=data)

    async def test_both_endpoints_deliver_evidence_before_model_deltas(self):
        captured = []

        async def model(prompt, **kwargs):
            captured.append((prompt, kwargs))
            yield {'type': 'delta', 'content': 'Grounded answer [S1]'}
            yield {'type': 'done'}

        with patch.object(main, 'Retriever', self.retriever), patch.object(main, 'stream_trade', model):
            for url, data in [('/api/trade', self.request().model_dump()), ('/api/suggest', {'teamId': 'DET'})]:
                response = await self.post(url, data)
                self.assertEqual(response.status_code, 200)
                self.assertIn('application/x-ndjson', response.headers['content-type'])
                events = [json.loads(line) for line in response.text.splitlines()]
                expected = ['sources', 'delta', 'delta', 'done'] if url == '/api/trade' else ['sources', 'delta', 'done']
                self.assertEqual([event['type'] for event in events], expected)
                if url == '/api/trade':
                    self.assertIn('### Trade Recap', events[1]['content'])
                self.assertTrue(events[0]['sources'])
                self.assertTrue(all(source['text'] in captured[-1][0] for source in events[0]['sources']))
                self.assertNotIn('FORGED', captured[-1][0])
        self.assertEqual(captured[0][1], {})
        self.assertEqual(captured[1][1], {'system': SUGGEST_SYSTEM_PROMPT})

    async def test_invalid_and_stale_requests_do_not_call_model(self):
        with patch.object(main, 'Retriever', self.retriever), patch.object(main, 'stream_trade') as model:
            response = await self.post('/api/trade', self.request(teamAPickIds=['missing']).model_dump())
            self.assertEqual(json.loads(response.text)['type'], 'error')
            with sqlite3.connect(self.db) as conn:
                conn.execute("UPDATE players SET team='KC' WHERE player_id='a'")
            for url, data in [('/api/trade', self.request().model_dump()), ('/api/suggest', {'teamId': 'DET'})]:
                response = await self.post(url, data)
                event = json.loads(response.text)
                self.assertEqual(event['type'], 'error')
                self.assertIn('stale', event['message'])
            model.assert_not_called()

    async def test_status_and_unknown_team(self):
        with patch.object(main, 'Retriever', self.retriever):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url='http://test') as client:
                response = await client.get('/api/rag/status')
                self.assertEqual(response.json()['fingerprint'], self.manifest['fingerprint'])
                self.assertTrue(response.json()['ready'])
                self.assertEqual((await client.get('/api/needs/ZZZ')).status_code, 404)
                self.assertEqual((await client.post('/api/suggest', json={'teamId': 'ZZZ'})).status_code, 404)
            with sqlite3.connect(self.db) as conn:
                conn.execute("UPDATE team_cap SET cap_space=1")
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url='http://test') as client:
                self.assertEqual((await client.get('/api/rag/status')).status_code, 503)


if __name__ == '__main__':
    unittest.main()
