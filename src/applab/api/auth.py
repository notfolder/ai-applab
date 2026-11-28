"""認証 API。ログイン、ログアウト、自分の情報の取得、自分のパスワードの変更。"""

from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Body, Depends, Response

from applab.api.dependencies import get_current_user, get_services, require_same_origin
from applab.security import SESSION_COOKIE

router = APIRouter(prefix="/api/auth", dependencies=[Depends(require_same_origin)])


@router.post("/login")
def login(
    response: Response,
    payload: dict[str, Any] = Body(default_factory=dict),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """ユーザー名とパスワードでログインし、ログインのクッキーを返す。"""
    user = services.users.authenticate(payload.get("username"), payload.get("password"))
    response.set_cookie(
        SESSION_COOKIE,
        services.session_manager.issue(user["id"]),
        max_age=services.session_manager.lifetime_seconds,
        httponly=True,
        samesite="lax",
        secure=services.settings.tls_enabled,
        path="/",
    )
    return {"username": user["username"], "display_name": user["display_name"], "role": user["role"]}


@router.post("/logout")
def logout(response: Response) -> dict[str, Any]:
    """ログインのクッキーを消す。"""
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {}


@router.get("/me")
def me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """ログインしている自分の情報を返す。"""
    return {"id": user["id"], "username": user["username"], "display_name": user["display_name"], "role": user["role"]}


@router.put("/password")
def change_password(
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """自分のパスワードを変える。"""
    services.users.change_password(user["id"], payload.get("current_password"), payload.get("new_password"))
    return {}
