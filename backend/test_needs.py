import unittest

from needs import position_needs, trade_candidates

TEAMS = [f"T{index:02d}" for index in range(31)] + ["DET"]


def player(team, position, name):
    return {
        "id": f"{team}-{name}",
        "name": name,
        "team": team,
        "position": position,
        "capHit": 1.0,
    }


def base_league():
    """Every team has one QB and one TE, except DET which has a QB and no TE."""
    players = []
    for team in TEAMS:
        players.append(player(team, "QB", f"{team} QB"))
        if team != "DET":
            players.append(player(team, "TE", f"{team} TE"))
    return players


class PositionNeedsTests(unittest.TestCase):
    def test_team_missing_a_position_ranks_it_first(self):
        needs = position_needs(base_league(), "DET")
        self.assertEqual(
            needs[0],
            {"position": "TE", "teamCount": 0, "leagueAverage": 1.0, "gap": 1.0},
        )

    def test_every_league_position_is_listed(self):
        players = base_league() + [player("T00", "K", "Kicker")]
        needs = position_needs(players, "DET")
        self.assertEqual({item["position"] for item in needs}, {"QB", "TE", "K"})
        kicker = next(item for item in needs if item["position"] == "K")
        self.assertEqual(kicker["teamCount"], 0)
        self.assertEqual(kicker["leagueAverage"], 0.0)
        self.assertEqual(kicker["gap"], 0.0)

    def test_ties_break_by_position_name(self):
        players = base_league() + [player("T00", "K", "Kicker")]
        needs = position_needs(players, "T00")
        self.assertEqual([item["position"] for item in needs], ["QB", "TE", "K"])


class TradeCandidatesTests(unittest.TestCase):
    def league_with_te_surplus(self):
        players = base_league()
        # T00 has 3 TE (surplus 2 more), T01 has 2 TE, T02 has 2 TE.
        players += [player("T00", "TE", "Zed"), player("T00", "TE", "Abe")]
        players += [player("T01", "TE", "Mo")]
        players += [player("T02", "TE", "Al")]
        return players

    def test_candidates_come_only_from_surplus_teams_and_exclude_own_team(self):
        players = self.league_with_te_surplus()
        result = trade_candidates(players, "T00", ["TE"])
        teams = {item["team"] for item in result}
        self.assertEqual(teams, {"T01", "T02"})
        self.assertTrue(all(item["position"] == "TE" for item in result))
        self.assertEqual({item["name"] for item in result}, {"T01 TE", "Mo", "T02 TE", "Al"})

    def test_candidates_capped_per_position(self):
        players = self.league_with_te_surplus()
        result = trade_candidates(players, "DET", ["TE"], per_position=2)
        self.assertEqual(len(result), 2)

    def test_candidates_order_biggest_surplus_then_name(self):
        players = self.league_with_te_surplus()
        result = trade_candidates(players, "DET", ["TE"], per_position=7)
        self.assertEqual(
            [item["name"] for item in result],
            ["Abe", "T00 TE", "Zed", "Al", "Mo", "T01 TE", "T02 TE"],
        )

    def test_no_surplus_team_returns_empty_list(self):
        # Every team has exactly one QB, so nobody is above the league average.
        result = trade_candidates(base_league(), "DET", ["QB"])
        self.assertEqual(result, [])

    def test_team_just_above_unrounded_average_is_a_candidate(self):
        # 31 TE across 32 teams: the true average is 0.97, which displays as 1.0.
        # Teams with one TE are above the true average, so they have surplus.
        result = trade_candidates(base_league(), "DET", ["TE"], per_position=4)
        self.assertEqual(len(result), 4)
        self.assertTrue(all(item["position"] == "TE" for item in result))
        self.assertNotIn("DET", {item["team"] for item in result})

    def test_positions_are_grouped_in_given_order(self):
        players = self.league_with_te_surplus() + [
            player("T05", "QB", "Backup QB")
        ]
        result = trade_candidates(players, "DET", ["TE", "QB"], per_position=1)
        self.assertEqual([item["position"] for item in result], ["TE", "QB"])

    def test_candidates_are_catalog_player_dicts(self):
        players = self.league_with_te_surplus()
        result = trade_candidates(players, "DET", ["TE"], per_position=1)
        self.assertEqual(
            result[0],
            {"id": "T00-Abe", "name": "Abe", "team": "T00", "position": "TE", "capHit": 1.0},
        )


if __name__ == "__main__":
    unittest.main()
