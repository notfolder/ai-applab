"""関門の判定 API（Caddy 専用）。公開アプリと環境の画面への通信ごとの判定と、環境の画面に入るためのページ。"""

import json
from types import SimpleNamespace
from typing import Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from applab.api.dependencies import get_services
from applab.errors import DomainError
from applab.security import SESSION_COOKIE
from applab.services.gate import ENTERED_SECONDS, GateDecision

router = APIRouter(prefix="/gate")

PORT_HEADER = "x-applab-port"


def _port(request: Request) -> int:
    """Caddy が受けたポート番号を、Caddy が付けたヘッダーから読む。"""
    try:
        return int(request.headers.get(PORT_HEADER, ""))
    except ValueError:
        return 0


def _uri(request: Request) -> str:
    return request.headers.get("x-forwarded-uri") or "/"


def _script_string(value: str) -> str:
    """値を、HTML の中のスクリプトに書ける JSON の文字列にする（`<`、`>`、`&` も符号化する）。"""
    return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _respond(decision: GateDecision) -> Response:
    """判定の結果を応答にする。断るときは、文言をそのまま利用者に見せる。"""
    return PlainTextResponse(decision.message, status_code=decision.status, headers=decision.headers)


@router.get("/app")
def gate_app(request: Request, services: SimpleNamespace = Depends(get_services)) -> Response:
    """公開アプリへの通信を通してよいかを判定する。"""
    return _respond(
        services.gate.decide_app_access(_port(request), request.cookies.get(SESSION_COOKIE), _uri(request))
    )


@router.get("/env")
def gate_environment(request: Request, services: SimpleNamespace = Depends(get_services)) -> Response:
    """環境の画面への通信を通してよいかを判定する。"""
    origin: Optional[str] = request.headers.get("origin")
    return _respond(
        services.gate.decide_environment_access(
            _port(request), request.cookies.get(SESSION_COOKIE), origin, _uri(request)
        )
    )


@router.get("/env-enter")
def gate_environment_enter(request: Request, services: SimpleNamespace = Depends(get_services)) -> Response:
    """環境の画面に入るためのページを返す。

    claudecodeui の画面のトークンをブラウザーの保存領域に入れ、「入った」ことを示すクッキーを付けて、
    移り先へ移る。移り先は、初めて入ったときは最初の会話の画面、それ以外は環境の画面の先頭。
    """
    try:
        token, cookie_name, destination = services.gate.prepare_enter_page(
            _port(request), request.cookies.get(SESSION_COOKIE)
        )
    except DomainError as error:
        return PlainTextResponse(error.message, status_code=error.status)
    page = (
        "<!doctype html><html lang=\"ja\"><head><meta charset=\"utf-8\"><title>環境を開いています</title></head>"
        "<body><script>"
        f"localStorage.setItem('auth-token', {_script_string(token)});"
        f"location.replace({_script_string(destination)});"
        "</script></body></html>"
    )
    response = HTMLResponse(page, headers={"Cache-Control": "no-store"})
    response.set_cookie(
        cookie_name,
        "1",
        max_age=ENTERED_SECONDS,
        httponly=True,
        samesite="lax",
        secure=services.settings.tls_enabled,
        path="/",
    )
    return response
