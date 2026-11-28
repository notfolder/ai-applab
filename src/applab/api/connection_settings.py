"""接続設定 API。本人の接続設定の取得と保存。"""

from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Body, Depends

from applab.api.dependencies import get_current_user, get_services, require_same_origin

router = APIRouter(prefix="/api/connection-settings", dependencies=[Depends(require_same_origin)])


@router.get("")
def get_connection_settings(
    user: dict[str, Any] = Depends(get_current_user), services: SimpleNamespace = Depends(get_services)
) -> dict[str, Any]:
    """本人の接続設定を返す。キーとトークンは末尾 4 文字だけ。"""
    result: dict[str, Any] = services.connection_settings.get(user["id"])
    return result


@router.put("")
def save_connection_settings(
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本人の接続設定を保存する。"""
    result: dict[str, Any] = services.connection_settings.save(user["id"], payload)
    return result
