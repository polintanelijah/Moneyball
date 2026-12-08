def pick_line(pick):
    if pick["hillValue"] is None:
        worth = "value unavailable"
    else:
        jj = pick["johnsonValue"]
        jj_text = "unavailable" if jj is None else str(round(jj))
        worth = f"{round(pick['hillValue'])} pts (Jimmy Johnson {jj_text})"
    return f"- {pick['year']} Round {pick['round']} (proj. #{pick['projectedPick']}) — {worth}"


def trade_recap(trade, team_a_picks=(), team_b_picks=()):
    def acquired(players, picks):
        assets = [f"{player.name} ({player.position})" for player in players]
        assets += [f"{pick['year']} Round {pick['round']} (proj. #{pick['projectedPick']})" for pick in picks]
        return ", ".join(assets) or "nothing"
    return (
        "### Trade Recap\n"
        f"- **{trade.teamA.name} Acquire**: {acquired(trade.teamBPlayers, team_b_picks)}\n"
        f"- **{trade.teamB.name} Acquire**: {acquired(trade.teamAPlayers, team_a_picks)}\n\n"
    )


def build_trade_prompt(trade, evidence="", team_a_picks=(), team_b_picks=()):

    def money(value):
        return f"${value:,.0f}" if value is not None else "unknown"

    def side_assets(players, picks, sender, receiver):
        lines = [
            f"  - {p.name} ({p.position}, cap hit {money(p.capHit)}) — moving FROM {sender} TO {receiver}"
            for p in players
        ]
        lines += [f"  {pick_line(pick)} — moving FROM {sender} TO {receiver}" for pick in picks]
        return "\n".join(lines) or "  - nothing"

    def pick_total(picks):
        return round(sum(pick["hillValue"] or 0 for pick in picks))

    team_a_assets = side_assets(trade.teamAPlayers, team_a_picks, trade.teamA.name, trade.teamB.name)
    team_b_assets = side_assets(trade.teamBPlayers, team_b_picks, trade.teamB.name, trade.teamA.name)

    recap = trade_recap(trade, team_a_picks, team_b_picks)
    one_sided = not (trade.teamAPlayers or team_a_picks) or not (trade.teamBPlayers or team_b_picks)
    balance_rule = (
        "This is a one-way gift. One team receives nothing. You MUST use REJECTED in both decisions. "
        "Do not call it balanced or claim both teams acquire assets."
        if one_sided else "Assess balance using the supplied evidence; talent and performance are unknown."
    )
    pick_value_block = ""
    if team_a_picks or team_b_picks:
        pick_value_block = f"""DRAFT PICK VALUE (Rich Hill chart):
- {trade.teamA.name} draft value sent: {pick_total(team_a_picks)} pts
- {trade.teamB.name} draft value sent: {pick_total(team_b_picks)} pts
- Pick slots are projected mid-slot within each round because the draft order is not known yet, and 2028 picks are more uncertain.

"""

    return f"""
You are an NFL general manager assistant.

Analyze this proposed trade.

CONFIRMED ACQUISITIONS (already displayed to the user; use these exact directions):
{recap}
{balance_rule}

TRADE DETAILS (read directions carefully):
1. {trade.teamA.name} SENDS to {trade.teamB.name} (so {trade.teamB.name} RECEIVES):
{team_a_assets}

2. {trade.teamB.name} SENDS to {trade.teamA.name} (so {trade.teamA.name} RECEIVES):
{team_b_assets}

Current cap space and financial status:

{trade.teamA.name}: {money(trade.teamA.capSpace)}
{trade.teamB.name}: {money(trade.teamB.capSpace)}

{pick_value_block}{evidence}

Analyze:

1. Player value
2. Positional value and draft capital
3. Salary cap impact
4. Benefits for each team
5. Risks for each team

Do not invent contract numbers or statistics that were not provided.

The application already displayed the Trade Recap above. Do not repeat or change it.
Begin your response with Executive Verdict and use the headings below.

### Executive Verdict
- **VERDICT: [Choose EXACTLY ONE: ACCEPTABLE | REJECTED]**
- **Summary**: Based strictly on the Trade Recap above, provide a 1-2 sentence quick summary declaring whether this trade is balanced, realistic, or heavily favors one side, to justify the decision of ACCEPTABLE or REJECTED.

### Salary Cap Impact
- **{trade.teamA.name}**: Current cap space [amount + source]; outgoing cap hit(s): [player(s) and cap hit + source, or none]; incoming cap hit(s): [player(s) and cap hit + source, or none]. Exact post-trade charges are unknown.
- **{trade.teamB.name}**: Current cap space [amount + source]; outgoing cap hit(s): [player(s) and cap hit + source, or none]; incoming cap hit(s): [player(s) and cap hit + source, or none]. Exact post-trade charges are unknown.

### Player & Positional Value
- **{trade.teamA.name} acquiring players**: [For each player {trade.teamA.name} acquires, state Player Name (Pos) + source and {trade.teamA.name}'s current roster count, league average, and gap at that position + source. If no players acquired or count not in evidence, state none or unknown. Talent, age, experience, and starter status are unknown.]
- **{trade.teamB.name} acquiring players**: [For each player {trade.teamB.name} acquires, state Player Name (Pos) + source and {trade.teamB.name}'s current roster count, league average, and gap at that position + source. If no players acquired or count not in evidence, state none or unknown. Talent, age, experience, and starter status are unknown.]

### Benefits & Risks
- **{trade.teamA.name} Benefits**: [Benefits of the assets {trade.teamA.name} acquires]
- **{trade.teamA.name} Risks**: [Risks of the assets {trade.teamA.name} acquires or gives up]
- **{trade.teamB.name} Benefits**: [Benefits of the assets {trade.teamB.name} acquires]
- **{trade.teamB.name} Risks**: [Risks of the assets {trade.teamB.name} acquires or gives up]

### Final Conclusion
- **FINAL DECISION: [Choose exactly ONE: ACCEPTABLE | REJECTED]**
- **Conclusion**: Then, provide a 3 sentence summary on final thoughts.

RULES:
- Follow the exact trade directions in TRADE DETAILS; never flip which team is sending or receiving a player or draft pick.
- Your Executive Verdict, Salary Cap Impact, Benefits & Risks, and Final Conclusion must match the exact asset ownership in Trade Recap.
- Do not invent contract numbers or statistics that were not provided.
- Keep bullet points concise and easy to skim.
- Use bold text for team names and key player names.
- Do not skip any of the sections outlined above.
- Must make final decision, either ACCEPTABLE or REJECTED.
- {balance_rule}
- Do not describe an asset as acquired by a team that receives nothing in CONFIRMED ACQUISITIONS.
- Cite evidence labels [S1], [S2], etc. for every cap amount, draft value, or roster count.
"""