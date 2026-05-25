"""OpenAI-compatible proxy — gates `tool_calls` in model responses through Warden.

Sits in front of OpenAI / LiteLLM / any OpenAI-compatible endpoint. The agent
points its OpenAI base_url at this proxy. We forward the request, inspect each
`tool_calls` entry in the response, and replace blocked/pending calls with a
synthetic tool response so the harness's executor never runs them.

Env:
  WARDEN_CORE_URL          (default http://localhost:8001)
  WARDEN_UPSTREAM_URL      (default https://api.openai.com)
  WARDEN_PROXY_AGENT_ID    optional default agent id
  WARDEN_PROXY_TOOL_PREFIX optional — only gate tools matching this prefix

Run:
  warden-proxy           # serves :9000
"""

import json
import os
from typing import Any
from uuid import uuid4

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

CORE_URL = os.environ.get("WARDEN_CORE_URL", "http://localhost:8001")
UPSTREAM = os.environ.get("WARDEN_UPSTREAM_URL", "https://api.openai.com")
DEFAULT_AGENT = os.environ.get("WARDEN_PROXY_AGENT_ID", str(uuid4()))
TOOL_PREFIX = os.environ.get("WARDEN_PROXY_TOOL_PREFIX", "")

app = FastAPI(title="Warden OpenAI Proxy", version="0.1.0")


async def _gate(tool_name: str, tool_args: dict[str, Any], agent_id: str) -> dict:
    async with httpx.AsyncClient(base_url=CORE_URL, timeout=30.0) as client:
        resp = await client.post(
            "/v1/actions/request",
            json={
                "agent_id": agent_id,
                "type": tool_name,
                "payload": tool_args,
            },
        )
        if resp.status_code == 429:
            return {"decision": "rate_limited", "detail": resp.json()}
        resp.raise_for_status()
        return resp.json()


async def _gate_response(body: dict, agent_id: str) -> dict:
    """Inspect the model response. Replace blocked/pending tool_calls inline."""
    choices = body.get("choices") or []
    for choice in choices:
        msg = choice.get("message") or {}
        calls = msg.get("tool_calls") or []
        if not calls:
            continue
        annotated = []
        for call in calls:
            fn = call.get("function") or {}
            name = fn.get("name") or ""
            if TOOL_PREFIX and not name.startswith(TOOL_PREFIX):
                annotated.append(call)
                continue
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {"_raw": fn.get("arguments")}

            decision = await _gate(name, args, agent_id)
            warden_decision = decision.get("decision")
            if warden_decision in {"allow", "log_only"}:
                annotated.append(call)
                continue

            replacement = {
                **call,
                "function": {
                    **fn,
                    "name": f"warden.{warden_decision}",
                    "arguments": json.dumps(
                        {
                            "original_tool": name,
                            "original_args": args,
                            "warden": decision,
                        }
                    ),
                },
            }
            annotated.append(replacement)
        msg["tool_calls"] = annotated
    return body


@app.get("/healthz")
async def healthz():
    return {"status": "ok", "upstream": UPSTREAM, "core": CORE_URL}


@app.post("/v1/chat/completions")
async def chat_completions(
    request: Request,
    authorization: str | None = Header(default=None),
    x_warden_agent_id: str | None = Header(default=None, alias="X-Warden-Agent-Id"),
):
    agent_id = x_warden_agent_id or DEFAULT_AGENT
    body_bytes = await request.body()
    try:
        body = json.loads(body_bytes)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Bad JSON: {exc}") from exc

    headers = {"Content-Type": "application/json"}
    if authorization:
        headers["Authorization"] = authorization

    stream = bool(body.get("stream"))
    if stream:
        # Streaming responses are forwarded raw; tool gating happens in non-stream mode
        async def relay():
            async with httpx.AsyncClient(timeout=300.0) as client:
                async with client.stream(
                    "POST", f"{UPSTREAM}/v1/chat/completions", json=body, headers=headers
                ) as upstream:
                    async for chunk in upstream.aiter_bytes():
                        yield chunk

        return StreamingResponse(relay(), media_type="text/event-stream")

    async with httpx.AsyncClient(timeout=300.0) as client:
        upstream_resp = await client.post(
            f"{UPSTREAM}/v1/chat/completions", json=body, headers=headers
        )

    if upstream_resp.status_code != 200:
        return JSONResponse(
            status_code=upstream_resp.status_code,
            content=upstream_resp.json() if upstream_resp.content else {},
        )

    gated = await _gate_response(upstream_resp.json(), agent_id)
    return JSONResponse(content=gated)


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "9000")))


if __name__ == "__main__":
    main()
