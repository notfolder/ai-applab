"""API の共通の部品。ログインの確認、管理者の確認、送り元の確認、エラーの応答への変換。"""

import logging
from types import SimpleNamespace
from typing import Any

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from applab.errors import DomainError, forbidden, unauthenticated
from applab.security import SESSION_COOKIE

logger = logging.getLogger("applab.api")


def get_services(request: Request) -> SimpleNamespace:
    """基盤の起動のときに組み立てた、業務の処理の一式を返す。"""
    services: SimpleNamespace = request.app.state.services
    return services


def get_current_user(request: Request, services: SimpleNamespace = Depends(get_services)) -> dict[str, Any]:
    """ログインのクッキーの署名と有効期限を確かめ、利用者が有効かどうかを DB で確かめる。

    Returns:
        ログインしている利用者。

    Raises:
        DomainError: ログインのクッキーが無いか無効なとき（401）。
    """
    user_id = services.session_manager.verify(request.cookies.get(SESSION_COOKIE))
    user = services.users.get_active(user_id)
    if user is None:
        raise unauthenticated()
    return dict(user)


def require_admin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """呼び出した利用者が管理者であることを確かめる。

    Raises:
        DomainError: 管理者でないとき（403）。
    """
    if user["role"] != "admin":
        logger.info("権限の無い操作を断りました: 利用者 %d（管理者の操作）", user["id"])
        raise forbidden("この操作をする権限がありません")
    return user


def require_same_origin(request: Request, services: SimpleNamespace = Depends(get_services)) -> None:
    """状態を変える API の通信の ``Origin`` ヘッダーが、基盤の画面の URL であることを確かめる。

    Raises:
        DomainError: ``Origin`` ヘッダーがあり、基盤の画面の URL と違うとき（403）。
    """
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") != services.settings.base_url:
        raise forbidden("この操作をする権限がありません")


def register_error_handlers(app: FastAPI) -> None:
    """業務上のエラーと想定していないエラーを、共通のエラーの形の応答に変える。"""

    @app.exception_handler(DomainError)
    async def _domain_error(_request: Request, error: DomainError) -> JSONResponse:
        return JSONResponse(status_code=error.status, content=error.to_dict())

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=400, content={"code": "invalid", "message": "入力の形式が正しくありません", "field": None}
        )

    @app.exception_handler(Exception)
    async def _unexpected(_request: Request, error: Exception) -> JSONResponse:
        logger.error("想定していないエラー: %s", type(error).__name__, exc_info=error)
        return JSONResponse(
            status_code=500, content={"code": "error", "message": "エラーが発生しました", "field": None}
        )
