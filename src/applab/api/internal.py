"""NAS のマウントの依頼 API（環境の中のコマンド専用）。一覧、追加、解除。"""

from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Request

from applab.api.dependencies import get_services
from applab.errors import unauthenticated

router = APIRouter(prefix="/internal")

TOKEN_HEADER = "x-applab-env-token"


def _environment_id(request: Request, services: SimpleNamespace) -> int:
    """環境の合言葉を確かめて、その環境の番号を返す。合言葉で、その環境だけを操作できる。"""
    environment = services.environments.find_by_token(request.headers.get(TOKEN_HEADER))
    if environment is None:
        raise unauthenticated("環境の合言葉が違います")
    return int(environment["id"])


@router.get("/nas-mounts")
def list_nas_mounts(request: Request, services: SimpleNamespace = Depends(get_services)) -> list[dict[str, Any]]:
    """登録済みの NAS のマウントの一覧を返す。"""
    result: list[dict[str, Any]] = services.nas_mounts.list_mounts(_environment_id(request, services))
    return result


@router.post("/nas-mounts")
def add_nas_mount(
    request: Request,
    payload: dict[str, Any] = Body(default_factory=dict),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """NAS のマウントの追加を受け付ける。環境を作り直して反映する。"""
    services.nas_mounts.add_mount(
        _environment_id(request, services),
        payload.get("nas_path"),
        payload.get("target_path"),
        payload.get("read_only", False),
    )
    return {"accepted": True}


@router.delete("/nas-mounts")
def remove_nas_mount(
    request: Request,
    target_path: str = Query(default=""),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """NAS のマウントの解除を受け付ける。環境を作り直して反映する。"""
    services.nas_mounts.remove_mount(_environment_id(request, services), target_path)
    return {"accepted": True}
