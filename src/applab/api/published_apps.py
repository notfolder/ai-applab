"""公開アプリ API。環境と本番環境の公開アプリの登録、取り下げ、開ける人の範囲の切り替え、開ける人の追加と削除。"""

from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Body, Depends

from applab.api.dependencies import get_current_user, get_services, require_same_origin

router = APIRouter(prefix="/api", dependencies=[Depends(require_same_origin)])


def _owned_app(app_id: int, user: dict[str, Any], services: SimpleNamespace) -> None:
    """公開アプリの環境（本番環境の公開アプリは組になる環境）の持ち主が、呼び出した利用者であることを確かめる。"""
    services.environments.load_owned_environment(user["id"], services.published_apps.environment_id_of(app_id))


@router.post("/environments/{environment_id}/apps")
def register_app(
    environment_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """公開アプリを登録して URL を発行する。"""
    services.environments.load_owned_environment(user["id"], environment_id)
    result: dict[str, Any] = services.published_apps.register(environment_id, payload.get("name"), payload.get("port"))
    return result


@router.post("/environments/{environment_id}/production/apps")
def register_production_app(
    environment_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の公開アプリを登録して URL を発行する。"""
    production_id = services.productions.load_owned_production(user["id"], environment_id)
    result: dict[str, Any] = services.published_apps.register(
        environment_id, payload.get("name"), payload.get("port"), production_id=production_id
    )
    return result


@router.delete("/apps/{app_id}")
def unpublish_app(
    app_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """公開を取り下げる。"""
    _owned_app(app_id, user, services)
    services.published_apps.unpublish(app_id)
    return {}


@router.put("/apps/{app_id}/visibility")
def set_visibility(
    app_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """開ける人の範囲を切り替える。"""
    _owned_app(app_id, user, services)
    result: dict[str, Any] = services.published_apps.set_visibility(app_id, payload.get("visibility"))
    return result


@router.post("/apps/{app_id}/viewers")
def add_viewer(
    app_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """開ける人を足す。"""
    _owned_app(app_id, user, services)
    result: dict[str, Any] = services.published_apps.add_viewer(app_id, payload.get("username"))
    return result


@router.delete("/apps/{app_id}/viewers/{username}")
def remove_viewer(
    app_id: int,
    username: str,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """開ける人を外す。"""
    _owned_app(app_id, user, services)
    result: dict[str, Any] = services.published_apps.remove_viewer(app_id, username)
    return result
