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