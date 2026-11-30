"""利用者の管理 API。管理者による一覧、登録、無効化、有効化、パスワードの再設定、利用者の環境の一覧、持ち主の変更。"""

from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Body, Depends

from applab.api.dependencies import get_services, require_admin, require_same_origin

router = APIRouter(prefix="/api/users", dependencies=[Depends(require_same_origin)])


@router.get("")
def list_users(
    _admin: dict[str, Any] = Depends(require_admin), services: SimpleNamespace = Depends(get_services)
) -> list[dict[str, Any]]:
    """利用者の一覧を返す。"""
    result: list[dict[str, Any]] = services.users.list_users()
    return result


@router.post("")
def register_user(
    payload: dict[str, Any] = Body(default_factory=dict),
    _admin: dict[str, Any] = Depends(require_admin),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者を登録する。"""
    result: dict[str, Any] = services.users.register(
        payload.get("username"), payload.get("display_name"), payload.get("password"), payload.get("is_admin")
    )
    return result


@router.post("/{user_id}/disable")
def disable_user(
    user_id: int,
    admin: dict[str, Any] = Depends(require_admin),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者を無効にする。その人の稼働中の環境は停止する。"""
    result: dict[str, Any] = services.users.disable(admin["id"], user_id)
    return result


@router.post("/{user_id}/enable")
def enable_user(
    user_id: int,
    _admin: dict[str, Any] = Depends(require_admin),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者を有効にする。"""
    result: dict[str, Any] = services.users.enable(user_id)
    return result


@router.post("/{user_id}/reset-password")
def reset_password(
    user_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    _admin: dict[str, Any] = Depends(require_admin),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者のパスワードを再設定する。"""
    result: dict[str, Any] = services.users.reset_password(user_id, payload.get("password"))
    return result


@router.get("/{user_id}/environments")
def list_user_environments(
    user_id: int,
    _admin: dict[str, Any] = Depends(require_admin),
    services: SimpleNamespace = Depends(get_services),
) -> list[dict[str, Any]]:
    """利用者の環境の一覧（名前、本番環境の有無）を返す。"""
    result: list[dict[str, Any]] = services.users.list_environments_of(user_id)
    return result


@router.post("/{user_id}/environments/{environment_id}/transfer")
def transfer_environment_owner(
    user_id: int,
    environment_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    admin: dict[str, Any] = Depends(require_admin),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者の環境の持ち主を、入力された新しい持ち主のユーザー名の利用者に変える。"""
    result: dict[str, Any] = services.owner_transfer.transfer_environment_owner(
        admin["username"], user_id, environment_id, payload.get("username")
    )
    return result
