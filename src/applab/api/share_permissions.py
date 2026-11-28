"""共有の権限 API。権限の追加と変更、削除。"""

from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Body, Depends

from applab.api.dependencies import get_current_user, get_services, require_same_origin

router = APIRouter(prefix="/api/environments/{environment_id}/share-permissions", dependencies=[Depends(require_same_origin)])


@router.put("/{username}")
def set_share_permission(
    environment_id: int,
    username: str,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者の SMB 共有の権限を足すか変える。"""
    services.environments.load_owned_environment(user["id"], environment_id)
    return {"permissions": services.shares.set_permission(environment_id, username, payload.get("permission"))}


@router.delete("/{username}")
def remove_share_permission(
    environment_id: int,
    username: str,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者の SMB 共有の権限を消す。"""
    services.environments.load_owned_environment(user["id"], environment_id)
    return {"permissions": services.shares.remove_permission(environment_id, username)}
