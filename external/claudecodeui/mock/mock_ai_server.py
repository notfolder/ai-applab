"""模擬の AI サーバー。AI の API の会話の要求に、決まった文章の返事を、逐次の形式とまとめての形式で返す。"""

import json
from typing import Any, Iterator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

REPLY = "こんにちは。どのような業務のアプリを作りたいですか。困っていることを教えてください。"

app = FastAPI()
received: list[dict[str, Any]] = []


def _event(name: str, data: dict[str, Any]) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _stream(model: str) -> Iterator[str]:
    message = {
        "id": "msg_mock",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 1},
    }
    yield _event("message_start", {"type": "message_start", "message": message})
    yield _event(
        "content_block_start",
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
    )
    yield _event(
        "content_block_delta",
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": REPLY}},
    )
    yield _event("content_block_stop", {"type": "content_block_stop", "index": 0})
    yield _event(
        "message_delta",
        {
            "type": "message_delta",
            "delta": {"stop_reason": "end_turn", "stop_sequence": None},
            "usage": {"output_tokens": 20},
        },
    )
    yield _event("message_stop", {"type": "message_stop"})


@app.post("/v1/messages")
async def messages(request: Request) -> Any:
    """会話の要求に、決まった文章の返事を返す。"""
    body = await request.json()
    model = str(body.get("model", "mock-model"))
    received.append(
        {
            "model": model,
            "stream": bool(body.get("stream")),
            "has_key": bool(request.headers.get("authorization") or request.headers.get("x-api-key")),
        }
    )
    if body.get("stream"):
        return StreamingResponse(_stream(model), media_type="text/event-stream")
    return {
        "id": "msg_mock",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [{"type": "text", "text": REPLY}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 20},
    }


@app.post("/v1/messages/count_tokens")
async def count_tokens() -> dict[str, int]:
    """トークンの数の問い合わせに、決まった値を返す。"""
    return {"input_tokens": 10}


@app.get("/__mock/requests")
async def requests_seen() -> list[dict[str, Any]]:
    """テストが、届いた会話の要求を確かめるための一覧。"""
    return received


@app.api_route("/{path:path}", methods=["GET", "POST"])
async def anything(path: str) -> JSONResponse:
    """そのほかの要求には、空の応答を返す。"""
    return JSONResponse({})
