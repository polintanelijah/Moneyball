import os
import json

import httpx

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
# Ollama sends nothing until the first token, and a cold model load plus
# prompt evaluation can take minutes on a laptop.
OLLAMA_TIMEOUT = httpx.Timeout(300.0, connect=10.0)


TRADE_SYSTEM_PROMPT = (
    "You are an NFL trade analysis assistant. "
    "Factor in salary cap implications when possible and evaluate "
    "player value based on supplied positional and financial evidence. "
    "Do not infer talent, starter status, age, statistics, or exact trade cap charges. "
    "Cite supplied evidence labels for factual claims. "
    "In TRADE DETAILS, item 1 lists what Team A sends and Team B acquires; "
    "item 2 lists what Team B sends and Team A acquires. "
    "Never put both players on the same team, and do not call a trade "
    "acceptable if the asset value is clearly lopsided."
)


async def stream_trade(prompt: str, system: str = TRADE_SYSTEM_PROMPT):
    payload = {
        "model": OLLAMA_MODEL,
        "stream": True,
        "messages": [
            {
                "role": "system",
                "content": system,
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        "options": {
            "temperature": 0.0,
            "num_ctx": 8192,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            async with client.stream("POST", f"{OLLAMA_URL}/api/chat", json=payload) as response:
                if response.is_error:
                    await response.aread()
                    response.raise_for_status()

                async for line in response.aiter_lines():
                    if not line:
                        continue

                    event = json.loads(line)
                    if not isinstance(event, dict):
                        raise ValueError("Invalid Ollama response")
                    if event.get("error"):
                        yield {"type": "error", "message": str(event["error"])}
                        return

                    message = event.get("message") or {}
                    if not isinstance(message, dict):
                        raise ValueError("Invalid Ollama response")
                    content = message.get("content", "")
                    if not isinstance(content, str):
                        raise ValueError("Invalid Ollama response")
                    if content:
                        yield {"type": "delta", "content": content}
                    if event.get("done"):
                        yield {"type": "done"}
                        return

                yield {"type": "error", "message": "Ollama ended the response before completing the analysis."}
    except httpx.HTTPStatusError as exc:
        detail = "Ollama could not analyze the trade."
        try:
            body = exc.response.json()
            if isinstance(body, dict):
                detail = body.get("error", detail)
        except ValueError:
            pass
        yield {"type": "error", "message": detail}
    except httpx.ReadTimeout:
        yield {"type": "error", "message": "Ollama took too long to respond. The model may still be loading; try again."}
    except httpx.RequestError:
        yield {"type": "error", "message": "Could not reach Ollama. Make sure Ollama is running."}
    except (ValueError, TypeError):
        yield {"type": "error", "message": "Ollama returned an invalid streaming response."}
