"""環境の中のコマンド専用の API。

どの API も、ヘッダーの環境の合言葉から持ち主と呼び出した環境を割り出し、持ち主の立場で、
画面の API と同じ業務の処理を呼ぶ。対象の環境は、クエリの ``env`` に名前で指定する（空なら呼び出した環境）。
公開アプリ、開ける人、NAS のマウントの API は、クエリ ``prod=1`` で対象の環境の本番環境を指す。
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


def _is_prod(prod: str) -> bool:
    return prod in ("1", "true", "yes")


def _app_target(services: SimpleNamespace, caller: dict[str, Any], env: str, prod: str) -> dict[str, Any]:
    """公開アプリと NAS のマウントの対象（``prod=1`` なら本番環境）を選ぶ。"""
    if _is_prod(prod):
        target: dict[str, Any] = services.settings_command.resolve_target_production(caller, env)
        return target
    return {**_target(services, caller, env), "production_id": None}


def _app_id(services: SimpleNamespace, caller: dict[str, Any], env: str, name: str, prod: str = "") -> int:
    target = _app_target(services, caller, env, prod)
    app_id: int = services.settings_command.find_app_id(target["environment_id"], name, target["production_id"])
    return app_id


def _production_target(services: SimpleNamespace, caller: dict[str, Any], env: str) -> dict[str, Any]:
    target: dict[str, Any] = services.settings_command.resolve_target_production(caller, env)
    return target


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
    """セットの一覧（名前、説明、グループ。設定ファイルに書いた順）と、作れる環境の残りの数を返す。"""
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
    """持ち主の環境の作成を受け付ける。環境の画面の言語は、呼び出した環境の画面と同じにする。

    本文の ``set_names``（セットの名前の配列。空でもよい）を選んだセットとして、``repository_url``（空でもよい）を
    作業フォルダへ clone するリポジトリの URL として渡す。
    """
    result: dict[str, Any] = services.settings_command.create_environment(
        caller, payload.get("name"), payload.get("set_names"), payload.get("repository_url")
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
    prod: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> list[dict[str, Any]]:
    """公開アプリの一覧（開ける人の範囲と開ける人を含む）を返す。"""
    if _is_prod(prod):
        target = _production_target(services, caller, env)
        result: list[dict[str, Any]] = services.published_apps.list_apps(
            target["environment_id"], target["production_id"]
        )
        return result
    apps: list[dict[str, Any]] = _detail(services, caller, env)["apps"]
    return apps


@router.post("/apps")
def register_app(
    env: str = Query(default=""),
    prod: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """公開アプリを登録して URL を発行する。"""
    target = _app_target(services, caller, env, prod)
    result: dict[str, Any] = services.published_apps.register(
        target["environment_id"], payload.get("name"), payload.get("port"), production_id=target["production_id"]
    )
    return result


@router.delete("/apps/{name}")
def unpublish_app(
    name: str,
    env: str = Query(default=""),
    prod: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """公開を取り下げる。"""
    services.published_apps.unpublish(_app_id(services, caller, env, name, prod))
    return {}


@router.put("/apps/{name}/visibility")
def set_visibility(
    name: str,
    env: str = Query(default=""),
    prod: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """開ける人の範囲を切り替える。"""
    result: dict[str, Any] = services.published_apps.set_visibility(
        _app_id(services, caller, env, name, prod), payload.get("visibility")
    )
    return result


@router.post("/apps/{name}/viewers")
def add_viewer(
    name: str,
    env: str = Query(default=""),
    prod: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """開ける人を足す。"""
    result: dict[str, Any] = services.published_apps.add_viewer(
        _app_id(services, caller, env, name, prod), payload.get("username")
    )
    return result


@router.delete("/apps/{name}/viewers/{username}")
def remove_viewer(
    name: str,
    username: str,
    env: str = Query(default=""),
    prod: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """開ける人を外す。"""
    result: dict[str, Any] = services.published_apps.remove_viewer(
        _app_id(services, caller, env, name, prod), username
    )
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
    prod: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> list[dict[str, Any]]:
    """登録済みの NAS のマウントの一覧を返す。"""
    target = _app_target(services, caller, env, prod)
    result: list[dict[str, Any]] = services.nas_mounts.list_mounts(target["environment_id"], target["production_id"])
    return result


@router.post("/nas-mounts")
def add_nas_mount(
    env: str = Query(default=""),
    prod: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """NAS のマウントの追加を受け付ける。環境か本番環境を作り直して反映する。"""
    target = _app_target(services, caller, env, prod)
    services.nas_mounts.add_mount(
        target["environment_id"],
        payload.get("nas_path"),
        payload.get("target_path"),
        payload.get("read_only", False),
        production_id=target["production_id"],
    )
    return {"accepted": True, "is_caller": target["is_caller"] and target["production_id"] is None}


@router.delete("/nas-mounts")
def remove_nas_mount(
    env: str = Query(default=""),
    prod: str = Query(default=""),
    target_path: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """NAS のマウントの解除を受け付ける。環境か本番環境を作り直して反映する。"""
    target = _app_target(services, caller, env, prod)
    services.nas_mounts.remove_mount(target["environment_id"], target_path, production_id=target["production_id"])
    return {"accepted": True, "is_caller": target["is_caller"] and target["production_id"] is None}


# ---- 本番環境 ----


@router.post("/production")
def create_production(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """対象の環境の本番環境の作成を受け付ける。"""
    target = _target(services, caller, env)
    result: dict[str, Any] = services.productions.create_production(caller["owner_id"], target["environment_id"])
    return result


@router.get("/production")
def get_production(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の詳細を返す。"""
    target = _production_target(services, caller, env)
    result: dict[str, Any] = services.productions.get_detail(caller["owner_id"], target["environment_id"])
    return result


@router.delete("/production")
def delete_production(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の削除を受け付ける（確認の名前は求めない。--yes はコマンドが確かめる）。"""
    target = _production_target(services, caller, env)
    services.productions.delete_production(caller["owner_id"], target["environment_id"], require_name=False)
    return {"accepted": True}


@router.post("/production/release")
def release_production(
    env: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """リリースを受け付ける。"""
    target = _production_target(services, caller, env)
    result: dict[str, Any] = services.productions.release_production(
        caller["owner_id"], target["environment_id"], payload.get("commit")
    )
    return result


@router.post("/production/rollback")
def rollback_production(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """前の版に戻すことを受け付ける。"""
    target = _production_target(services, caller, env)
    result: dict[str, Any] = services.productions.rollback_production(caller["owner_id"], target["environment_id"])
    return result


@router.post("/production/restart")
def restart_production(
    env: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """再起動を受け付ける。"""
    target = _production_target(services, caller, env)
    result: dict[str, Any] = services.productions.restart_production(
        caller["owner_id"], target["environment_id"], payload.get("service")
    )
    return result


@router.post("/production/stop")
def stop_production(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の停止を受け付ける。"""
    target = _production_target(services, caller, env)
    result: dict[str, Any] = services.productions.stop_production(caller["owner_id"], target["environment_id"])
    return result


@router.post("/production/resume")
def resume_production(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の再開を受け付ける。"""
    target = _production_target(services, caller, env)
    result: dict[str, Any] = services.productions.resume_production(caller["owner_id"], target["environment_id"])
    return result


@router.get("/production/dotenv")
def list_production_dotenv(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> list[dict[str, Any]]:
    """本番の .env の項目の一覧（秘密は伏せ字）を返す。"""
    target = _production_target(services, caller, env)
    result: list[dict[str, Any]] = services.productions.list_dotenv(caller["owner_id"], target["environment_id"])
    return result


@router.put("/production/dotenv/{name}")
def set_production_dotenv(
    name: str,
    env: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番の .env の項目の追加と変更を受け付ける。"""
    target = _production_target(services, caller, env)
    result: dict[str, Any] = services.productions.set_dotenv_item(
        caller["owner_id"], target["environment_id"], name, payload.get("value"), payload.get("is_secret") is True
    )
    return result


@router.delete("/production/dotenv/{name}")
def delete_production_dotenv(
    name: str,
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番の .env の項目の削除を受け付ける。"""
    target = _production_target(services, caller, env)
    result: dict[str, Any] = services.productions.delete_dotenv_item(caller["owner_id"], target["environment_id"], name)
    return result


@router.put("/production/limits")
def set_production_limits(
    env: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """本番環境の上限の変更を受け付ける。"""
    target = _production_target(services, caller, env)
    result: dict[str, Any] = services.productions.set_limits(
        caller["owner_id"], target["environment_id"], payload.get("memory"), payload.get("cpus")
    )
    return result


@router.put("/production/startup-wait")
def set_production_startup_wait(
    env: str = Query(default=""),
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """起動を待つ時間を変える。"""
    target = _production_target(services, caller, env)
    result: dict[str, Any] = services.productions.set_startup_wait(
        caller["owner_id"], target["environment_id"], payload.get("minutes")
    )
    return result


@router.get("/production/relay-records")
def list_relay_records(
    env: str = Query(default=""),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> list[dict[str, Any]]:
    """中継の記録（直近 90 日、新しい順）を返す。"""
    target = _production_target(services, caller, env)
    result: list[dict[str, Any]] = services.productions.list_relay_records(caller["owner_id"], target["environment_id"])
    return result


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


@router.post("/users/{username}/environments/{environment_name}/transfer")
def transfer_owner(
    username: str,
    environment_name: str,
    payload: dict[str, Any] = Body(default_factory=dict),
    caller: dict[str, Any] = Depends(command_caller),
    services: SimpleNamespace = Depends(get_services),
) -> dict[str, Any]:
    """持ち主が管理者のときだけ、利用者の環境の持ち主を変える。"""
    result: dict[str, Any] = services.settings_command.transfer_owner(
        caller, username, environment_name, payload.get("new_owner")
    )
    return result
