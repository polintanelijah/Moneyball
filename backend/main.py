import json
import logging

from anyio import to_thread
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from schemas import SuggestRequest, TradeRequest
from prompt import build_trade_prompt, trade_recap
from ollama import stream_trade
from catalog import load_catalog
from needs import position_needs
from rag import Retriever, check_prompt
from suggest_prompt import SUGGEST_SYSTEM_PROMPT, build_suggestion_prompt

app = FastAPI(title="NFL GM Simulator API")


@app.get("/")
def home():
    return {"message": "NFL GM Simulator backend is running"}


@app.get("/api/catalog")
def catalog():
    return load_catalog()


@app.get("/api/rag/status")
def rag_status():
    try:
        retriever = Retriever()
        return {"ready": True, **retriever.manifest}
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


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
        try:
            team_data, top_needs, candidates, own_picks, evidence = await to_thread.run_sync(
                lambda: Retriever().suggestions(team["id"])
            )
            prompt = check_prompt(build_suggestion_prompt(
                team_data["name"], top_needs, candidates, evidence.text, own_picks
            ))
        except ValueError as exc:
            yield json.dumps({"type": "error", "message": str(exc)}) + "\n"
            return
        except Exception:
            logging.exception("RAG suggestion retrieval failed")
            yield json.dumps({"type": "error", "message": "Could not retrieve trade evidence. Check the RAG index and server logs."}) + "\n"
            return
        yield json.dumps(evidence.event()) + "\n"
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
            resolved, team_a_picks, team_b_picks, evidence = await to_thread.run_sync(
                lambda: Retriever().trade(request)
            )
            prompt = check_prompt(build_trade_prompt(resolved, evidence.text, team_a_picks, team_b_picks))
        except ValueError as exc:
            yield json.dumps({"type": "error", "message": str(exc)}) + "\n"
            return
        except Exception:
            logging.exception("RAG trade retrieval failed")
            yield json.dumps({"type": "error", "message": "Could not retrieve trade evidence. Check the RAG index and server logs."}) + "\n"
            return
        yield json.dumps(evidence.event()) + "\n"
        yield json.dumps({"type": "delta", "content": trade_recap(resolved, team_a_picks, team_b_picks)}) + "\n"
        async for event in stream_trade(prompt):
            yield json.dumps(event) + "\n"

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
