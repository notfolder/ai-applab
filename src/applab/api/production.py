"""本番環境 API。作成、詳細、削除、リリース、前の版に戻す、再起動、停止、再開、本番の ``.env``、上限、起動を待つ時間。"""

from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Body, Depends

from applab.api.dependencies import get_current_user, get_services, require_same_origin

router = APIRouter(prefix="/api/environments/{environment_id}/production", dependencies=[Depends(require_same_origin)])


@router.post("")
def create_production(
    environment_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の作成を受け付ける。リモートの既定のブランチに push 済みかを確かめてから作る。"""
    result: dict[str, Any] = services.productions.create_production(user["id"], environment_id)
    return result


@router.get("")
def get_production(
    environment_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の詳細を返す。リモートの既定のブランチの名前（``default_branch``）を含む。"""
    result: dict[str, Any] = services.productions.get_detail(user["id"], environment_id)
    return result


@router.delete("")
def delete_production(
    environment_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """確認のために入力された環境の名前を確かめて、本番環境の削除を受け付ける。"""
    services.productions.delete_production(user["id"], environment_id, payload.get("name"))
    return {}


@router.post("/release")
def release_production(
    environment_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """リリースを受け付ける。コミットが空ならリモートの既定のブランチの最新。"""
    result: dict[str, Any] = services.productions.release_production(user["id"], environment_id, payload.get("commit"))
    return result


@router.post("/rollback")
def rollback_production(
    environment_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """前の版に戻すことを受け付ける。"""
    result: dict[str, Any] = services.productions.rollback_production(user["id"], environment_id)
    return result


@router.post("/restart")
def restart_production(
    environment_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """再起動を受け付ける。サービスの名前が空ならすべて。"""
    result: dict[str, Any] = services.productions.restart_production(user["id"], environment_id, payload.get("service"))
    return result


@router.post("/stop")
def stop_production(
    environment_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の停止を受け付ける。"""
    result: dict[str, Any] = services.productions.stop_production(user["id"], environment_id)
    return result


@router.post("/resume")
def resume_production(
    environment_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の再開を受け付ける。"""
    result: dict[str, Any] = services.productions.resume_production(user["id"], environment_id)
    return result


@router.put("/dotenv/{name}")
def set_dotenv_item(
    environment_id: int,
    name: str,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番の .env の項目の追加と変更を受け付ける。"""
    result: dict[str, Any] = services.productions.set_dotenv_item(
        user["id"], environment_id, name, payload.get("value"), payload.get("is_secret") is True
    )
    return result


@router.delete("/dotenv/{name}")
def delete_dotenv_item(
    environment_id: int,
    name: str,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番の .env の項目の削除を受け付ける。"""
    result: dict[str, Any] = services.productions.delete_dotenv_item(user["id"], environment_id, name)
    return result


@router.put("/limits")
def set_limits(
    environment_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の上限の変更を受け付ける。"""
    result: dict[str, Any] = services.productions.set_limits(
        user["id"], environment_id, payload.get("memory"), payload.get("cpus")
    )
    return result


@router.put("/startup-wait")
def set_startup_wait(
    environment_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """起動を待つ時間を変える。"""
    result: dict[str, Any] = services.productions.set_startup_wait(user["id"], environment_id, payload.get("minutes"))
    return result
