import json
import logging

from anyio import to_thread
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from schemas import Player, SuggestRequest, TradeRequest
from prompt import build_trade_prompt
from ollama import stream_trade
from catalog import load_catalog
from contracts import find_contracts
from needs import position_needs, trade_candidates
from picks import load_picks, resolve_picks
from suggest_prompt import SUGGEST_SYSTEM_PROMPT, build_suggestion_prompt

app = FastAPI(title="NFL GM Simulator API")


@app.get("/")
def home():
    return {"message": "NFL GM Simulator backend is running"}


@app.get("/api/catalog")
def catalog():
    return load_catalog()


def _find_team(catalog_data, team_id):
    team = next((team for team in catalog_data["teams"] if team["id"] == team_id), None)
    if team is None:
        raise HTTPException(status_code=404, detail=f"Unknown team: {team_id}")
    return team


@app.get("/api/needs/{team_id}")
async def needs(team_id: str):
    catalog_data = await to_thread.run_sync(load_catalog)
    team = _find_team(catalog_data, team_id)
    ranked = position_needs(catalog_data["players"], team_id)
    return {"team": {"id": team["id"], "name": team["name"]}, "needs": ranked[:5]}


@app.post("/api/suggest")
async def suggest(request: SuggestRequest):
    catalog_data = await to_thread.run_sync(load_catalog)
    team = _find_team(catalog_data, request.teamId)

    async def events():
        top_needs = position_needs(catalog_data["players"], team["id"])[:3]
        candidates = trade_candidates(catalog_data["players"], team["id"], [need["position"] for need in top_needs])

        try:
            all_picks = await to_thread.run_sync(load_picks)
        except Exception as exc:
            logging.exception("Draft pick lookup failed")
            yield json.dumps({"type": "error", "message": f"Draft pick lookup failed: {exc}"}) + "\n"
            return
        own_picks = [pick for pick in all_picks if pick["team"] == team["id"]]

        try:
            contracts = await to_thread.run_sync(find_contracts, [Player(**candidate) for candidate in candidates])
        except Exception as exc:
            if not isinstance(exc, FileNotFoundError):
                logging.exception("Contract lookup failed")
            yield json.dumps({"type": "error", "message": f"Contract lookup failed: {exc}"}) + "\n"
            return

        prompt = build_suggestion_prompt(team["name"], top_needs, candidates, contracts, own_picks)
        async for event in stream_trade(prompt, system=SUGGEST_SYSTEM_PROMPT):
            yield json.dumps(event) + "\n"

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/trade")
async def trade(request: TradeRequest):
    async def events():
        try:
            team_a_picks = await to_thread.run_sync(resolve_picks, request.teamAPickIds, request.teamA.id)
            team_b_picks = await to_thread.run_sync(resolve_picks, request.teamBPickIds, request.teamB.id)
        except ValueError as exc:
            yield json.dumps({"type": "error", "message": str(exc)}) + "\n"
            return
        except Exception as exc:
            logging.exception("Draft pick lookup failed")
            yield json.dumps({"type": "error", "message": f"Draft pick lookup failed: {exc}"}) + "\n"
            return

        try:
            players = request.teamAPlayers + request.teamBPlayers
            contracts = await to_thread.run_sync(find_contracts, players)
        except Exception as exc:
            if not isinstance(exc, FileNotFoundError):
                logging.exception("Contract lookup failed")
            yield json.dumps({"type": "error", "message": f"Contract lookup failed: {exc}"}) + "\n"
            return

        prompt = build_trade_prompt(request, contracts, team_a_picks, team_b_picks)
        async for event in stream_trade(prompt):
            yield json.dumps(event) + "\n"

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
