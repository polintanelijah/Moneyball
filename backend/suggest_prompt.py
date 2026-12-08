from prompt import pick_line
from rag_index import money

SUGGEST_SYSTEM_PROMPT = (
    "You are an NFL general manager assistant. You propose realistic trade ideas "
    "for one team using only the players and draft picks you are given. "
    "A positional need means a thin roster at that position compared with the "
    "league average, not a lack of talent. Never invent statistics or contract numbers."
)


def build_suggestion_prompt(team_name, needs, candidates, evidence, own_picks):
    need_lines = "\n".join(
        f"- {need['position']}: team has {need['teamCount']}, league average {need['leagueAverage']}, gap {need['gap']}"
        for need in needs
    ) or "No positional needs were identified."

    if candidates:
        candidate_lines = "\n".join(
            f"- {player['name']}, {player['position']}, {player['team']}; current cap hit {money(player['capHit'])}"
            for player in candidates
        )
        ideas = """### Trade Idea 1
- **Target**: [a player from CANDIDATES]
- **Offer**: [draft picks from the list above]
- **Why**: [1-2 sentences]

### Trade Idea 2
- **Target**:
- **Offer**:
- **Why**:

### Trade Idea 3
- **Target**:
- **Offer**:
- **Why**:

"""
        empty_rule = ""
    else:
        candidate_lines = "No candidate players were found"
        ideas = ""
        empty_rule = "- No trade can be suggested: say so plainly and do not write Trade Idea sections.\n"

    pick_lines = "\n".join(pick_line(pick) for pick in own_picks) or "No draft picks are available."

    return f"""
You are an NFL general manager assistant.

Suggest up to 3 realistic trades for the {team_name}.

POSITIONS OF NEED (roster depth compared with the league average; "need" means depth, not talent):
{need_lines}

CANDIDATES (players on other teams at those positions):
{candidate_lines}

Candidates come from other teams with above-average depth at the needed position.
Semantic similarity ranks retrieved records, not talent, affordability, or trade value.

{evidence}

{team_name} DRAFT PICKS AVAILABLE TO OFFER:
{pick_lines}

Format your response using the exact markdown headings below:

### Positions of Need
- [Summarize the biggest roster gaps using the numbers above]

{ideas}### Caveats
- [Risks and unknowns, including estimated dead money and trade-specific cap charges]

RULES:
- Only suggest players from the CANDIDATES list.
- Only offer draft picks from the {team_name} list above.
{empty_rule}- Do not invent statistics or contract numbers that were not provided.
- Keep bullet points concise and easy to skim.
"""
