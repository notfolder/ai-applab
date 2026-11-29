"""環境の中のコマンド専用の API。

どの API も、ヘッダーの環境の合言葉から持ち主と呼び出した環境を割り出し、持ち主の立場で、
画面の API と同じ業務の処理を呼ぶ。対象の環境は、クエリの ``env`` に名前で指定する（空なら呼び出した環境）。
"""

from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Request

from applab.api.dependencies import get_services

router = APIRouter(prefix="/internal")

TOKEN_HEADER = "x-applab-env-token"


def command_caller(request: Request, services: SimpleNamespace = Depends(get_services)) -> dict[str, Any]:
    """環境の合言葉を確かめて、呼び出した環境と持ち主を返す。

    Raises:
        DomainError: 合言葉が違うか、持ち主が無効なとき（401）。
    """
    caller: dict[str, Any] = services.settings_command.resolve_command_caller(request.headers.get(TOKEN_HEADER))
    return caller


def _target(services: SimpleNamespace, caller: dict[str, Any], env: str) -> dict[str, Any]:
    target: dict[str, Any] = services.settings_command.resolve_target_environment(caller, env)
    return target


def _detail(services: SimpleNamespace, caller: dict[str, Any], env: str) -> dict[str, Any]:
    target = _target(services, caller, env)
    detail: dict[str, Any] = services.environments.get_detail(caller["owner_id"], target["environment_id"])
    return detail


def _app_id(services: SimpleNamespace, caller: dict[str, Any], env: str, name: str) -> int:
    target = _target(services, caller, env)
    app_id: int = services.settings_command.find_app_id(target["environment_id"], name)
    return app_id


def _admin_target_user(services: SimpleNamespace, caller: dict[str, Any], username: str) -> int:
    services.settings_command.require_admin_owner(caller)
    user_id: int = services.settings_command.find_user_id(username)
    return user_id


# ---- 呼び出した環境とセット ----


@router.get("/self")
def get_self(caller: dict[str, Any] = Depends(command_caller)) -> dict[str, Any]:
    """合言葉の環境の名前と、持ち主のユーザー名と役割を返す。"""
    return {
        "environment": caller["environment_name"],
        "username": caller["owner_username"],
        "role": caller["owner_role"],
    }


@router.get("/skill-sets")
def list_skill_sets(
    caller: dict[str, Any] = Depends(command_caller), services: SimpleNamespace = Depends(get_services)
) -> dict[str, Any]:
    """セットの一覧（名前と説明）と、作れる環境の残りの数を返す。"""
    return {
        "skill_sets": services.skill_sets.list_sets(),
        "remaining": services.environments.remaining_count(caller["owner_id"]),
        "max": services.settings.max_environments_per_user,
    }


# ---- 環境 ----


@router.get("/environments")
def list_environments(
    caller: dict[str, Any] = Depends(command_caller), services: SimpleNamespace = Depends(get_services)
) -> list[dict[str, Any]]:
    """持ち主の環境の一覧を返す。"""
    result: list[dict[str, Any]] = services.environments.list_environments(caller["owner_id"])
    return result


@router.post("/environments")
def create_environment(
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """持ち主の環境の作成を受け付ける。環境の画面の言語は、呼び出した環境の画面と同じにする。"""
    result: dict[str, Any] = services.settings_command.create_environment(
        caller, payload.get("name"), payload.get("set_name")
    )
    return result


@router.get("/environment")
def get_environment(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """環境の詳細を返す。"""
    return _detail(services, caller, env)


@router.post("/environment/stop")
def stop_environment(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """環境を停止する。対象が呼び出した環境なら、応答を返してから止める。"""
    target = _target(services, caller, env)
    result: dict[str, Any] = services.settings_command.stop_environment(caller, target)
    result["is_caller"] = target["is_caller"]
    return result


@router.post("/environment/resume")
def resume_environment(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """環境を再開する。"""
    target = _target(services, caller, env)
    result: dict[str, Any] = services.environments.resume_environment(caller["owner_id"], target["environment_id"])
    return result


@router.get("/environment/unsaved-changes")
def get_unsaved_changes(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """削除の前に、Git に保管していない変更があるかを返す。"""
    target = _target(services, caller, env)
    return {
        "status": services.environments.unsaved_changes(caller["owner_id"], target["environment_id"]),
        "is_caller": target["is_caller"],
    }


@router.delete("/environment")
def delete_environment(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """環境を削除する。対象が呼び出した環境なら、応答を返してから消す。"""
    target = _target(services, caller, env)
    services.settings_command.delete_environment(caller, target)
    return {"is_caller": target["is_caller"]}


# ---- 公開アプリと開ける人 ----


@router.get("/apps")
def list_apps(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> list[dict[str, Any]]:
    """公開アプリの一覧（開ける人の範囲と開ける人を含む）を返す。"""
    apps: list[dict[str, Any]] = _detail(services, caller, env)["apps"]
    return apps


@router.post("/apps")
def register_app(
    env: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """公開アプリを登録して URL を発行する。"""
    target = _target(services, caller, env)
    result: dict[str, Any] = services.published_apps.register(
        target["environment_id"], payload.get("name"), payload.get("port")
    )
    return result


@router.delete("/apps/{name}")
def unpublish_app(
    name: str,
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """公開を取り下げる。"""
    services.published_apps.unpublish(_app_id(services, caller, env, name))
    return {}


@router.put("/apps/{name}/visibility")
def set_visibility(
    name: str,
    env: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """開ける人の範囲を切り替える。"""
    result: dict[str, Any] = services.published_apps.set_visibility(
        _app_id(services, caller, env, name), payload.get("visibility")
    )
    return result


@router.post("/apps/{name}/viewers")
def add_viewer(
    name: str,
    env: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """開ける人を足す。"""
    result: dict[str, Any] = services.published_apps.add_viewer(
        _app_id(services, caller, env, name), payload.get("username")
    )
    return result


@router.delete("/apps/{name}/viewers/{username}")
def remove_viewer(
    name: str,
    username: str,
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """開ける人を外す。"""
    result: dict[str, Any] = services.published_apps.remove_viewer(_app_id(services, caller, env, name), username)
    return result


# ---- SMB 共有の権限 ----


@router.get("/share")
def get_share(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """SMB 共有の接続先と権限の一覧を返す。"""
    share: dict[str, Any] = _detail(services, caller, env)["share"]
    return share


@router.put("/share/{username}")
def set_share_permission(
    username: str,
    env: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者の SMB 共有の権限を足すか変える。"""
    target = _target(services, caller, env)
    return {
        "permissions": services.shares.set_permission(target["environment_id"], username, payload.get("permission"))
    }


@router.delete("/share/{username}")
def remove_share_permission(
    username: str,
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者の SMB 共有の権限を消す。"""
    target = _target(services, caller, env)
    return {"permissions": services.shares.remove_permission(target["environment_id"], username)}


# ---- NAS のマウント ----


@router.get("/nas-mounts")
def list_nas_mounts(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> list[dict[str, Any]]:
    """登録済みの NAS のマウントの一覧を返す。"""
    target = _target(services, caller, env)
    result: list[dict[str, Any]] = services.nas_mounts.list_mounts(target["environment_id"])
    return result


@router.post("/nas-mounts")
def add_nas_mount(
    env: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """NAS のマウントの追加を受け付ける。環境を作り直して反映する。"""
    target = _target(services, caller, env)
    services.nas_mounts.add_mount(
        target["environment_id"],
        payload.get("nas_path"),
        payload.get("target_path"),
        payload.get("read_only", False),
    )
    return {"accepted": True, "is_caller": target["is_caller"]}


@router.delete("/nas-mounts")
def remove_nas_mount(
    env: str = Query(default=""),
    target_path: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """NAS のマウントの解除を受け付ける。環境を作り直して反映する。"""
    target = _target(services, caller, env)
    services.nas_mounts.remove_mount(target["environment_id"], target_path)
    return {"accepted": True, "is_caller": target["is_caller"]}


# ---- 接続設定とパスワード ----


@router.get("/connection-settings")
def get_connection_settings(
    caller: dict[str, Any] = Depends(command_caller), services: SimpleNamespace = Depends(get_services)
) -> dict[str, Any]:
    """持ち主の接続設定を返す。キーとトークンは末尾 4 文字だけ。"""
    result: dict[str, Any] = services.connection_settings.get(caller["owner_id"])
    return result


@router.put("/connection-settings/ai")
def change_ai_settings(
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """AI の接続方式を変える。Git の部分は登録済みのまま。"""
    result: dict[str, Any] = services.settings_command.merge_connection_settings(caller["owner_id"], "ai", payload)
    return result


@router.put("/connection-settings/git")
def change_git_settings(
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """Git の接続先を変える。AI の部分は登録済みのまま。"""
    result: dict[str, Any] = services.settings_command.merge_connection_settings(caller["owner_id"], "git", payload)
    return result


@router.put("/password")
def change_password(
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """持ち主のパスワードを変える。"""
    services.users.change_password(caller["owner_id"], payload.get("current_password"), payload.get("new_password"))
    return {}


# ---- 利用者の管理（持ち主が管理者のときだけ） ----


@router.get("/users")
def list_users(
    caller: dict[str, Any] = Depends(command_caller), services: SimpleNamespace = Depends(get_services)
) -> list[dict[str, Any]]:
    """利用者の一覧を返す。"""
    services.settings_command.require_admin_owner(caller)
    result: list[dict[str, Any]] = services.users.list_users()
    return result


@router.post("/users")
def register_user(
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者を登録する。"""
    services.settings_command.require_admin_owner(caller)
    result: dict[str, Any] = services.users.register(
        payload.get("username"), payload.get("display_name"), payload.get("password"), payload.get("is_admin")
    )
    return result


@router.post("/users/{username}/disable")
def disable_user(
    username: str,
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者を無効にする。その人の稼働中の環境は停止する。"""
    user_id = _admin_target_user(services, caller, username)
    result: dict[str, Any] = services.users.disable(caller["owner_id"], user_id)
    return result


@router.post("/users/{username}/enable")
def enable_user(
    username: str,
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者を有効にする。"""
    user_id = _admin_target_user(services, caller, username)
    result: dict[str, Any] = services.users.enable(user_id)
    return result


@router.post("/users/{username}/reset-password")
def reset_password(
    username: str,
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """利用者のパスワードを再設定する。"""
    user_id = _admin_target_user(services, caller, username)
    result: dict[str, Any] = services.users.reset_password(user_id, payload.get("password"))
    return result
