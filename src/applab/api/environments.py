"""環境 API。連絡の一覧、セットの一覧、環境の一覧・作成（ブラウザが希望する言語を受け取る）・詳細・停止・再開、削除の前の確認、削除。"""

from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Body, Depends, Request

from applab.api.dependencies import get_current_user, get_services, require_same_origin
from applab.services.ui_language import choose_ui_language

router = APIRouter(prefix="/api", dependencies=[Depends(require_same_origin)])


@router.get("/announcements")
def list_announcements(
    _user: dict[str, Any] = Depends(get_current_user), services: SimpleNamespace = Depends(get_services)
) -> dict[str, Any]:
    """基盤からの連絡の一覧を返す。"""
    return {"announcements": list(services.settings.announcements)}


@router.get("/skill-sets")
def list_skill_sets(
    user: dict[str, Any] = Depends(get_current_user), services: SimpleNamespace = Depends(get_services)
) -> dict[str, Any]:
    """セットの一覧（名前、説明、グループ。設定ファイルに書いた順）と、作れる環境の残りの数を返す。"""
    return {
        "skill_sets": services.skill_sets.list_sets(),
        "remaining": services.environments.remaining_count(user["id"]),
        "max": services.settings.max_environments_per_user,
    }


@router.get("/environments")
def list_environments(
    user: dict[str, Any] = Depends(get_current_user), services: SimpleNamespace = Depends(get_services)
) -> list[dict[str, Any]]:
    """自分の環境の一覧を返す。"""
    result: list[dict[str, Any]] = services.environments.list_environments(user["id"])
    return result


@router.post("/environments")
def create_environment(
    request: Request,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """環境の作成を受け付ける。環境の画面の言語は、ブラウザが希望する言語（``Accept-Language``）から決める。

    本文の ``set_names``（セットの名前の配列。空でもよい）を選んだセットとして、``repository_url``（空でもよい）を
    作業フォルダへ clone するリポジトリの URL として渡す。
    """
    result: dict[str, Any] = services.environments.create_environment(
        user["id"],
        payload.get("name"),
        payload.get("set_names"),
        ui_language=choose_ui_language(request.headers.get("accept-language")),
        repository_url=payload.get("repository_url"),
    )
    return result


@router.get("/environments/{environment_id}")
def get_environment(
    environment_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """環境の詳細を返す。"""
    result: dict[str, Any] = services.environments.get_detail(user["id"], environment_id)
    return result


@router.post("/environments/{environment_id}/stop")
def stop_environment(
    environment_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """環境を停止する。"""
    result: dict[str, Any] = services.environments.stop_environment(user["id"], environment_id)
    return result


@router.post("/environments/{environment_id}/resume")
def resume_environment(
    environment_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """環境を再開する。"""
    result: dict[str, Any] = services.environments.resume_environment(user["id"], environment_id)
    return result


@router.get("/environments/{environment_id}/unsaved-changes")
def get_unsaved_changes(
    environment_id: int,
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """削除の前に、Git に保管していない変更があるかを返す。"""
    return {"status": services.environments.unsaved_changes(user["id"], environment_id)}


@router.delete("/environments/{environment_id}")
def delete_environment(
    environment_id: int,
    payload: dict[str, Any] = Body(default_factory=dict),
    user: dict[str, Any] = Depends(get_current_user),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """確認のために入力された名前を確かめて、環境を削除する。"""
    services.environments.delete_environment(user["id"], environment_id, payload.get("name"))
    return {}
