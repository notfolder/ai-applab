"""模擬の AI サーバー。AI の API の会話の要求に、決まった文章の返事を、逐次の形式とまとめての形式で返す。

会話の要求の最後の利用者の発言に ``/workspace/<名前>/.env`` の形のパスがあれば、返事の文章を、最初に見つけた
パスへの Markdown のリンク（``[.env](/workspace/<名前>/.env)``）にする。
"""

import json
import re
from typing import Any, Iterator, Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

REPLY = "こんにちは。どのような業務のアプリを作りたいですか。困っていることを教えてください。"
DOTENV_PATH = re.compile(r"/workspace/[A-Za-z0-9._-]+/\.env(?![A-Za-z0-9._-])")

app = FastAPI()
received: list[dict[str, Any]] = []


def _event(name: str, data: dict[str, Any]) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _texts(content: Any) -> list[str]:
    """発言の中身（文字列か、ブロックの一覧）から、文章の部分を取り出す。"""
    if isinstance(content, str):
        return [content]
    texts: list[str] = []
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                texts.append(block["text"])
    return texts


def dotenv_path_in_last_user_message(body: dict[str, Any]) -> Optional[str]:
    """会話の要求の最後の利用者の発言にある、最初の ``/workspace/<名前>/.env`` のパスを返す。無ければ None。"""
    messages = body.get("messages")
    if not isinstance(messages, list):
        return None
    for message in reversed(messages):
        if isinstance(message, dict) and message.get("role") == "user":
            for text in _texts(message.get("content")):
                found = DOTENV_PATH.search(text)
                if found:
                    return found.group(0)
            return None
    return None


def reply_for(body: dict[str, Any]) -> str:
    """返事の文章。パスがあればリンクの返事、無ければ決まった文章。"""
    path = dotenv_path_in_last_user_message(body)
    return f"[.env]({path})" if path else REPLY


def _stream(model: str, reply: str) -> Iterator[str]:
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
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": reply}},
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
    """会話の要求に、決まった文章の返事（パスがあればリンクの返事）を返す。"""
    body = await request.json()
    model = str(body.get("model", "mock-model"))
    reply = reply_for(body)
    received.append(
        {
            "model": model,
            "stream": bool(body.get("stream")),
            "has_key": bool(request.headers.get("authorization") or request.headers.get("x-api-key")),
        }
    )
    if body.get("stream"):
        return StreamingResponse(_stream(model, reply), media_type="text/event-stream")
    return {
        "id": "msg_mock",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [{"type": "text", "text": reply}],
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
