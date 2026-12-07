import json
import sqlite3
import unittest
from unittest.mock import Mock, patch

import httpx

import main
import ollama


class TradeStreamTests(unittest.IsolatedAsyncioTestCase):
    async def test_ollama_chunks_are_forwarded_before_completion(self):
        requests = []

        def respond(request):
            requests.append(request)
            return httpx.Response(
                200,
                content=(
                    b'{"message":{"content":"Hello"},"done":false}\n'
                    b'{"message":{"content":" world"},"done":false}\n'
                    b'{"done":true}\n'
                ),
            )

        client_type = httpx.AsyncClient
        transport = httpx.MockTransport(respond)
        with patch.object(ollama.httpx, "AsyncClient", side_effect=lambda **kwargs: client_type(transport=transport, **kwargs)):
            stream = ollama.stream_trade("Test prompt")
            self.assertEqual(await anext(stream), {"type": "delta", "content": "Hello"})
            self.assertEqual(await anext(stream), {"type": "delta", "content": " world"})
            self.assertEqual(await anext(stream), {"type": "done"})
            with self.assertRaises(StopAsyncIteration):
                await anext(stream)

        self.assertTrue(json.loads(requests[0].content)["stream"])

    async def test_ollama_http_error_becomes_stream_error(self):
        client_type = httpx.AsyncClient
        transport = httpx.MockTransport(lambda request: httpx.Response(404, json={"error": "model not found"}))
        with patch.object(ollama.httpx, "AsyncClient", side_effect=lambda **kwargs: client_type(transport=transport, **kwargs)):
            events = [event async for event in ollama.stream_trade("Test prompt")]
        self.assertEqual(events, [{"type": "error", "message": "model not found"}])

    async def _events_with_transport_error(self, error_type):
        client_type = httpx.AsyncClient

        def fail(request):
            raise error_type("simulated", request=request)

        transport = httpx.MockTransport(fail)
        with patch.object(ollama.httpx, "AsyncClient", side_effect=lambda **kwargs: client_type(transport=transport, **kwargs)):
            return [event async for event in ollama.stream_trade("Test prompt")]

    async def test_slow_model_timeout_is_not_reported_as_unreachable(self):
        events = await self._events_with_transport_error(httpx.ReadTimeout)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["type"], "error")
        self.assertNotIn("Could not reach", events[0]["message"])
        self.assertIn("took too long", events[0]["message"])

    async def test_connection_refused_is_reported_as_unreachable(self):
        events = await self._events_with_transport_error(httpx.ConnectError)
        self.assertEqual(events, [{"type": "error", "message": "Could not reach Ollama. Make sure Ollama is running."}])

    async def test_client_waits_long_enough_for_a_cold_model_load(self):
        # A cold load plus prompt evaluation took over 120s on a 16 GB laptop.
        captured = {}
        client_type = httpx.AsyncClient
        transport = httpx.MockTransport(lambda request: httpx.Response(200, text='{"message":{"content":""},"done":true}\n'))

        def make_client(**kwargs):
            captured.update(kwargs)
            return client_type(transport=transport, **kwargs)

        with patch.object(ollama.httpx, "AsyncClient", side_effect=make_client):
            [event async for event in ollama.stream_trade("Test prompt")]
        timeout = httpx.Timeout(captured["timeout"])
        self.assertGreaterEqual(timeout.read, 300)
        self.assertLessEqual(timeout.connect, 10)

    async def test_trade_endpoint_returns_ndjson_events(self):
        async def fake_stream(prompt):
            self.assertIn("Detroit Lions", prompt)
            yield {"type": "delta", "content": "Accept"}
            yield {"type": "done"}

        request = {
            "teamA": {"id": "DET", "name": "Detroit Lions", "capSpace": 10000000},
            "teamB": {"id": "DEN", "name": "Denver Broncos", "capSpace": 8000000},
            "teamAPlayers": [{"id": "1", "name": "Player A", "team": "DET", "position": "WR", "capHit": 1000000}],
            "teamBPlayers": [],
        }
        with patch.object(main, "find_contracts", return_value=[]), patch.object(main, "stream_trade", fake_stream):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as client:
                response = await client.post("/api/trade", json=request)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("application/x-ndjson"))
        self.assertEqual(
            [json.loads(line) for line in response.text.splitlines()],
            [{"type": "delta", "content": "Accept"}, {"type": "done"}],
        )

    async def test_trade_prompt_uses_retrieved_contract_without_treating_apy_as_cap_hit(self):
        async def fake_stream(prompt):
            self.assertIn("Total value: $12.00 million", prompt)
            self.assertIn("APY is not the current-year cap hit", prompt)
            yield {"type": "done"}

        request = {
            "teamA": {"id": "DET", "name": "Detroit Lions", "capSpace": None},
            "teamB": {"id": "DEN", "name": "Denver Broncos", "capSpace": None},
            "teamAPlayers": [{"id": "1", "name": "Player A", "team": "DET", "position": "WR", "capHit": None}],
            "teamBPlayers": [],
        }
        with patch.object(main, "find_contracts", return_value=["Player: Player A. Total value: $12.00 million."]), patch.object(main, "stream_trade", fake_stream):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as client:
                response = await client.post("/api/trade", json=request)

        self.assertEqual([json.loads(line) for line in response.text.splitlines()], [{"type": "done"}])

    async def test_missing_contract_store_returns_stream_error(self):
        request = {
            "teamA": {"id": "DET", "name": "Detroit Lions", "capSpace": None},
            "teamB": {"id": "DEN", "name": "Denver Broncos", "capSpace": None},
            "teamAPlayers": [], "teamBPlayers": [],
        }
        with patch.object(main, "find_contracts", side_effect=FileNotFoundError("store missing")), patch.object(main, "stream_trade") as stream:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as client:
                response = await client.post("/api/trade", json=request)

        self.assertEqual(json.loads(response.text), {"type": "error", "message": "Contract lookup failed: store missing"})
        stream.assert_not_called()

    async def _post_trade(self, request, resolve, contracts=None, stream=None):
        captured = {}

        async def fake_stream(prompt):
            captured["prompt"] = prompt
            yield {"type": "done"}

        with patch.object(main, "resolve_picks", resolve), \
                patch.object(main, "find_contracts", contracts or (lambda players: [])), \
                patch.object(main, "stream_trade", stream or fake_stream):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as client:
                response = await client.post("/api/trade", json=request)
        return response, captured

    def _pick_request(self, **overrides):
        request = {
            "teamA": {"id": "DET", "name": "Detroit Lions", "capSpace": None},
            "teamB": {"id": "DEN", "name": "Denver Broncos", "capSpace": None},
            "teamAPlayers": [], "teamBPlayers": [],
            "teamAPickIds": ["DET-2027-R1"], "teamBPickIds": [],
        }
        request.update(overrides)
        return request

    @staticmethod
    def _fake_resolve(ids, team):
        if team == "DET" and ids:
            return [{"id": "DET-2027-R1", "team": "DET", "year": 2027, "round": 1,
                     "projectedPick": 16, "hillValue": 305.41, "johnsonValue": 1000.0}]
        return []

    async def test_prompt_lists_picks_and_side_totals(self):
        request = self._pick_request(
            teamAPlayers=[{"id": "1", "name": "Player A", "team": "DET", "position": "WR", "capHit": None}],
        )
        response, captured = await self._post_trade(request, self._fake_resolve)

        self.assertEqual([json.loads(line) for line in response.text.splitlines()], [{"type": "done"}])
        prompt = captured["prompt"]
        self.assertIn("2027 Round 1 (proj. #16) — 305 pts (Jimmy Johnson 1000)", prompt)
        self.assertIn("Detroit Lions draft value sent: 305 pts", prompt)
        self.assertIn("Denver Broncos draft value sent: 0 pts", prompt)
        self.assertIn("projected mid-slot", prompt)

    async def test_picks_only_trade_says_nothing_for_empty_side(self):
        _, captured = await self._post_trade(self._pick_request(), self._fake_resolve)
        self.assertIn(
            "Denver Broncos SENDS to Detroit Lions (so Detroit Lions RECEIVES):\n  - nothing",
            captured["prompt"],
        )

    async def test_prompt_marks_player_and_pick_trade_directions(self):
        request = self._pick_request(
            teamAPlayers=[{"id": "1", "name": "Player A", "team": "DET", "position": "WR", "capHit": 5000000}],
            teamBPlayers=[{"id": "2", "name": "Player B", "team": "DEN", "position": "CB", "capHit": 3000000}],
            teamBPickIds=["DEN-2027-R1"],
        )

        def resolve(ids, team):
            if ids:
                return [{"id": ids[0], "team": team, "year": 2027, "round": 1,
                         "projectedPick": 16, "hillValue": 305.41, "johnsonValue": 1000.0}]
            return []

        _, captured = await self._post_trade(request, resolve)
        prompt = captured["prompt"]
        self.assertIn("1. Detroit Lions SENDS to Denver Broncos (so Denver Broncos RECEIVES):", prompt)
        self.assertIn("Player A (WR, cap hit $5,000,000) — moving FROM Detroit Lions TO Denver Broncos", prompt)
        self.assertIn("2. Denver Broncos SENDS to Detroit Lions (so Detroit Lions RECEIVES):", prompt)
        self.assertIn("Player B (CB, cap hit $3,000,000) — moving FROM Denver Broncos TO Detroit Lions", prompt)

    async def test_invalid_pick_returns_error_without_model_call(self):
        def resolve(ids, team):
            raise ValueError("Unknown draft pick: X")

        contracts = Mock(return_value=[])
        stream = Mock()
        response, _ = await self._post_trade(self._pick_request(teamAPickIds=["X"]), resolve, contracts, stream)

        self.assertEqual(json.loads(response.text), {"type": "error", "message": "Unknown draft pick: X"})
        stream.assert_not_called()
        contracts.assert_not_called()

    async def test_resolve_called_with_sending_team(self):
        calls = []

        def resolve(ids, team):
            calls.append((ids, team))
            return []

        request = self._pick_request(teamAPickIds=["DET-2027-R1"], teamBPickIds=["DEN-2028-R2"])
        await self._post_trade(request, resolve)
        self.assertEqual(calls, [(["DET-2027-R1"], "DET"), (["DEN-2028-R2"], "DEN")])

    async def test_unexpected_pick_lookup_failure_returns_stream_error(self):
        def resolve(ids, team):
            raise sqlite3.OperationalError("no such table: picks")

        contracts = Mock(return_value=[])
        stream = Mock()
        with self.assertLogs(level="ERROR"):
            response, _ = await self._post_trade(self._pick_request(), resolve, contracts, stream)

        self.assertEqual(
            [json.loads(line) for line in response.text.splitlines()],
            [{"type": "error", "message": "Draft pick lookup failed: no such table: picks"}],
        )
        contracts.assert_not_called()
        stream.assert_not_called()

    async def test_prompt_handles_pick_with_null_values(self):
        def resolve(ids, team):
            if team == "DET":
                return [
                    {"id": "DET-2027-R1", "team": "DET", "year": 2027, "round": 1,
                     "projectedPick": 16, "hillValue": 305.41, "johnsonValue": 1000.0},
                    {"id": "DET-2028-R7", "team": "DET", "year": 2028, "round": 7,
                     "projectedPick": 16, "hillValue": None, "johnsonValue": None},
                ]
            return []

        request = self._pick_request(teamAPickIds=["DET-2027-R1", "DET-2028-R7"])
        _, captured = await self._post_trade(request, resolve)
        prompt = captured["prompt"]
        self.assertIn("2028 Round 7 (proj. #16) — value unavailable", prompt)
        self.assertIn("Detroit Lions draft value sent: 305 pts", prompt)

    async def test_players_only_prompt_omits_draft_pick_value_block(self):
        request = self._pick_request(
            teamAPlayers=[{"id": "1", "name": "Player A", "team": "DET", "position": "WR", "capHit": None}],
            teamAPickIds=[],
        )
        _, captured = await self._post_trade(request, lambda ids, team: [])
        self.assertNotIn("DRAFT PICK VALUE", captured["prompt"])
        self.assertIn("Positional value and draft capital", captured["prompt"])

    async def test_real_pick_database_values_reach_prompt(self):
        captured = {}

        async def fake_stream(prompt):
            captured["prompt"] = prompt
            yield {"type": "done"}

        with patch.object(main, "find_contracts", return_value=[]), patch.object(main, "stream_trade", fake_stream):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as client:
                response = await client.post("/api/trade", json=self._pick_request())

        self.assertEqual([json.loads(line) for line in response.text.splitlines()], [{"type": "done"}])
        self.assertIn("2027 Round 1 (proj. #16) — 305 pts", captured["prompt"])


if __name__ == "__main__":
    unittest.main()