import json
import unittest
from unittest.mock import patch

import httpx

import main
import ollama
import suggest_prompt

PLAYERS = [
    {"id": f"{team}-{pos}{n}", "name": f"{team} Player {pos}{n}", "team": team, "position": pos, "capHit": None}
    for team, counts in {"DET": {"QB": 1, "WR": 1}, "DEN": {"QB": 3, "WR": 5}, "KC": {"QB": 3, "WR": 5}}.items()
    for pos, count in counts.items()
    for n in range(count)
]
CATALOG = {
    "teams": [{"id": "DET", "name": "Detroit Lions", "capSpace": 1}, {"id": "DEN", "name": "Denver Broncos", "capSpace": 2}],
    "players": PLAYERS,
    "picks": [],
}
PICKS = [
    {"id": "DET-2027-R1", "team": "DET", "year": 2027, "round": 1, "projectedPick": 16,
     "hillValue": 305.41, "johnsonValue": 1000.0},
    {"id": "DEN-2027-R1", "team": "DEN", "year": 2027, "round": 1, "projectedPick": 17,
     "hillValue": 300.0, "johnsonValue": 950.0},
]


class SuggestTests(unittest.IsolatedAsyncioTestCase):
    async def _request(self, method, url, **kwargs):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://test") as client:
            return await client.request(method, url, **kwargs)

    async def test_needs_endpoint_returns_five_ranked_needs(self):
        response = await self._request("GET", "/api/needs/DET")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["team"]["id"], "DET")
        self.assertTrue(body["team"]["name"])
        self.assertEqual(len(body["needs"]), 5)
        gaps = [need["gap"] for need in body["needs"]]
        self.assertEqual(gaps, sorted(gaps, reverse=True))

    async def test_unknown_team_is_404(self):
        self.assertEqual((await self._request("GET", "/api/needs/ZZZ")).status_code, 404)
        self.assertEqual((await self._request("POST", "/api/suggest", json={"teamId": "ZZZ"})).status_code, 404)

    async def _suggest(self, contracts=None, players=None):
        captured = {}

        async def fake_stream(prompt, system=None):
            captured["prompt"] = prompt
            captured["system"] = system
            yield {"type": "done"}

        catalog = dict(CATALOG, players=PLAYERS if players is None else players, picks=PICKS)
        with patch.object(main, "load_catalog", return_value=catalog), \
                patch.object(main, "find_contracts", contracts or (lambda players: [f"Player: {p.name}." for p in players])), \
                patch.object(main, "stream_trade", fake_stream):
            response = await self._request("POST", "/api/suggest", json={"teamId": "DET"})
        return response, captured

    async def test_suggest_prompt_lists_candidates_picks_and_rule(self):
        response, captured = await self._suggest()
        self.assertEqual([json.loads(l) for l in response.text.splitlines()], [{"type": "done"}])
        prompt = captured["prompt"]
        self.assertIn("Only suggest players from the CANDIDATES list", prompt)
        self.assertIn("2027 Round 1 (proj. #16) — 305 pts (Jimmy Johnson 1000)", prompt)
        self.assertNotIn("proj. #17", prompt)
        self.assertIn("Detroit Lions", prompt)
        self.assertIn("DEN Player WR0, WR, DEN. Contract record: Player: DEN Player WR0.", prompt)
        self.assertIn("### Trade Idea 3", prompt)
        self.assertEqual(captured["system"], suggest_prompt.SUGGEST_SYSTEM_PROMPT)

    async def test_empty_candidates_prompt_says_none_available(self):
        prompt = suggest_prompt.build_suggestion_prompt(
            "Detroit Lions", [{"position": "QB", "teamCount": 1, "leagueAverage": 2.0, "gap": 1.0}], [], [], []
        )
        self.assertIn("No candidate players were found", prompt)
        self.assertIn("No trade can be suggested: say so plainly and do not write Trade Idea sections.", prompt)
        self.assertNotIn("### Trade Idea", prompt)
        self.assertIn("QB: team has 1, league average 2.0, gap 1.0", prompt)

    async def test_missing_contract_store_returns_stream_error(self):
        def missing(players):
            raise FileNotFoundError("store missing")

        response, _ = await self._suggest(contracts=missing)
        self.assertEqual(json.loads(response.text), {"type": "error", "message": "Contract lookup failed: store missing"})

    async def test_stream_trade_default_system_prompt_unchanged(self):
        requests = []

        def respond(request):
            requests.append(json.loads(request.content))
            return httpx.Response(200, content=b'{"done":true}\n')

        client_type = httpx.AsyncClient
        transport = httpx.MockTransport(respond)
        with patch.object(ollama.httpx, "AsyncClient", side_effect=lambda **kw: client_type(transport=transport, **kw)):
            [e async for e in ollama.stream_trade("p")]
            [e async for e in ollama.stream_trade("p", system="custom")]
        self.assertEqual(requests[0]["messages"][0]["content"], (
            "You are an NFL trade analysis assistant. "
            "Factor in salary cap implications when possible and evaluate "
            "real-world player value based on positional importance, "
            "starter vs. depth role, contract value, and age/longevity. "
            "Keep track of which team sends which players and which team "
            "receives them, and do not call a trade acceptable if the "
            "asset value is clearly lopsided."
        ))
        self.assertEqual(requests[1]["messages"][0]["content"], "custom")


if __name__ == "__main__":
    unittest.main()
