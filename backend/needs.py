from collections import Counter


def _league_averages(players):
    num_teams = len({player["team"] for player in players})
    league_counts = Counter(player["position"] for player in players)
    return {position: count / num_teams for position, count in league_counts.items()}


def position_needs(players, team):
    averages = {position: round(average, 1) for position, average in _league_averages(players).items()}
    team_counts = Counter(
        player["position"] for player in players if player["team"] == team
    )
    needs = [
        {
            "position": position,
            "teamCount": team_counts[position],
            "leagueAverage": average,
            "gap": round(average - team_counts[position], 1),
        }
        for position, average in averages.items()
    ]
    return sorted(needs, key=lambda item: (-item["gap"], item["position"]))


def trade_candidates(players, team, positions, per_position=4):
    averages = _league_averages(players)
    counts = Counter((player["team"], player["position"]) for player in players)
    candidates = []
    for position in positions:
        surplus_pool = []
        for player in players:
            if player["position"] != position or player["team"] == team:
                continue
            surplus = counts[(player["team"], position)] - averages[position]
            if surplus > 0:
                surplus_pool.append((-surplus, player["name"], player))
        surplus_pool.sort(key=lambda entry: entry[:2])
        candidates.extend(entry[2] for entry in surplus_pool[:per_position])
    return candidates
