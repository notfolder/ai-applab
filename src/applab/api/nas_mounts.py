"""NAS のマウント API。画面からの環境と本番環境の NAS のマウントの追加と解除。"""

from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Body, Depends, Query

from applab.api.dependencies import get_current_user, get_services, require_same_origin

router = APIRouter(prefix="/api/environments/{environment_id}", dependencies=[Depends(require_same_origin)])


@router.post("/nas-mounts")
def add_environment_nas_mount(
    environment_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """環境の NAS のマウントの追加を受け付ける。環境を作り直して反映する。"""
    services.environments.load_owned_environment(user["id"], environment_id)
    services.nas_mounts.add_mount(
        environment_id, payload.get("nas_path"), payload.get("target_path"), payload.get("read_only", False)
    )
    return {"accepted": True}


@router.delete("/nas-mounts")
def remove_environment_nas_mount(
    environment_id: int,
    target_path: str = Query(default=""),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """環境の NAS のマウントの解除を受け付ける。環境を作り直して反映する。"""
    services.environments.load_owned_environment(user["id"], environment_id)
    services.nas_mounts.remove_mount(environment_id, target_path)
    return {"accepted": True}


@router.post("/production/nas-mounts")
def add_production_nas_mount(
    environment_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の NAS のマウントの追加を受け付ける。本番環境を作り直して反映する。"""
    production_id = services.productions.load_owned_production(user["id"], environment_id)
    services.nas_mounts.add_mount(
        environment_id,
        payload.get("nas_path"),
        payload.get("target_path"),
        payload.get("read_only", False),
        production_id=production_id,
    )
    return {"accepted": True}


@router.delete("/production/nas-mounts")
def remove_production_nas_mount(
    environment_id: int,
    target_path: str = Query(default=""),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の NAS のマウントの解除を受け付ける。本番環境を作り直して反映する。"""
    production_id = services.productions.load_owned_production(user["id"], environment_id)
    services.nas_mounts.remove_mount(environment_id, target_path, production_id=production_id)
    return {"accepted": True}
