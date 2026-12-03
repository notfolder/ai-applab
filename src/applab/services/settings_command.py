"""環境の中のコマンドからの依頼の処理。

環境の合言葉から持ち主と呼び出した環境を割り出し、持ち主の立場で、画面の API と同じ業務の処理に渡す。
"""

import logging
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from applab.database import session_scope
from applab.errors import DomainError, forbidden, invalid, unauthenticated
from applab.models import ConnectionSettings, Environment, ProductionEnvironment, PublishedApp, User
from applab.services.connection_settings import ConnectionSettingsService, read_git_connection
from applab.services.environments import EnvironmentService
from applab.services.git_remote import validate_repository_url
from applab.services.nas_mounts import NasMountService
from applab.services.provisioner import EnvironmentProvisioner
from applab.services.published_apps import PublishedAppService
from applab.services.shares import ShareService
from applab.services.skill_sets import SkillSetService
from applab.services.users import UserService

logger = logging.getLogger("applab.settings_command")

WRONG_TOKEN = "環境の合言葉が違います"
NO_ENVIRONMENT = "その環境はありません"
NO_APP = "その公開アプリはありません"
NO_USER = "その利用者は登録されていません"
NO_PRODUCTION = "本番環境はありません"
ADMIN_ONLY = "この操作は管理者だけができます"
AI_KEY_REQUIRED = "キーは 1〜500 文字で入力してください"
GITHUB_HOST_NOT_ALLOWED = "GitHub ではホスト名を指定しません"
GIT_KIND_REQUIRED = "Git の種類は GitLab か GitHub を選んでください"


def _text(payload: dict[str, Any], name: str) -> str:
    value = payload.get(name)
    return value.strip() if isinstance(value, str) else ""


class SettingsCommandService:
    """環境の中のコマンドからの依頼を、合言葉から割り出した持ち主の立場で、画面の API と同じ業務の処理に渡す。"""

    def __init__(
        self,
        sessions: sessionmaker[Session],
        environments: EnvironmentService,
        provisioner: EnvironmentProvisioner,
        skill_sets: SkillSetService,
        published_apps: PublishedAppService,
        shares: ShareService,
        nas_mounts: NasMountService,
        users: UserService,
        connection_settings: ConnectionSettingsService,
        productions: Any = None,
        owner_transfer: Any = None,
        relay_records: Any = None,
    ) -> None:
        """使う業務の処理の一式を受け取る。

        Args:
            sessions: セッションを作る関数。
            environments: 環境の状態と操作。
            provisioner: 環境の資源の用意と片付け（環境の画面の言語の読み取りに使う）。
            skill_sets: セットの処理。
            published_apps: 公開アプリの処理。
            shares: SMB サーバーの操作。
            nas_mounts: NAS のマウントの処理。
            users: 利用者の処理。
            connection_settings: 接続設定の処理。
            productions: 本番環境の状態と操作。
            owner_transfer: 持ち主の変更。
            relay_records: 中継の記録。
        """
        self._sessions = sessions
        self.environments = environments
        self.provisioner = provisioner
        self.skill_sets = skill_sets
        self.published_apps = published_apps
        self.shares = shares
        self.nas_mounts = nas_mounts
        self.users = users
        self.connection_settings = connection_settings
        self.productions = productions
        self.owner_transfer = owner_transfer
        self.relay_records = relay_records

    # ---- 持ち主と対象の割り出し ----

    def resolve_command_caller(self, token: Optional[str]) -> dict[str, Any]:
        """環境の合言葉から、呼び出した環境と、その持ち主を割り出す。

        Args:
            token: 環境の合言葉。

        Returns:
            ``environment_id``、``environment_name``、``owner_id``、``owner_username``、``owner_role`` の辞書。

        Raises:
            DomainError: 合言葉の環境が無いか、持ち主が無効なとき（401）。
        """
        if not token:
            raise unauthenticated(WRONG_TOKEN)
        with session_scope(self._sessions) as db:
            environment = db.scalar(select(Environment).where(Environment.internal_token == token))
            if environment is None or not environment.owner.is_active:
                logger.info("環境の合言葉が違う依頼を断りました")
                raise unauthenticated(WRONG_TOKEN)
            return {
                "environment_id": environment.id,
                "environment_name": environment.name,
                "owner_id": environment.owner_id,
                "owner_username": environment.owner.username,
                "owner_role": environment.owner.role,
            }

    def resolve_target_environment(self, caller: dict[str, Any], name: Optional[str]) -> dict[str, Any]:
        """対象の環境を選ぶ。名前が空なら呼び出した環境、あれば持ち主の環境の中から名前で探す。

        Args:
            caller: ``resolve_command_caller`` の結果。
            name: 環境の名前。空なら呼び出した環境。

        Returns:
            ``environment_id``、``name``、``is_caller``（呼び出した環境か）の辞書。

        Raises:
            DomainError: 持ち主の環境に、その名前の環境が無いとき（404）。
        """
        if not name:
            return {
                "environment_id": caller["environment_id"],
                "name": caller["environment_name"],
                "is_caller": True,
            }
        with session_scope(self._sessions) as db:
            environment_id = db.scalar(
                select(Environment.id).where(Environment.owner_id == caller["owner_id"], Environment.name == name)
            )
        if environment_id is None:
            raise DomainError("not_found", NO_ENVIRONMENT, None, 404)
        return {
            "environment_id": int(environment_id),
            "name": name,
            "is_caller": int(environment_id) == caller["environment_id"],
        }

    def resolve_target_production(self, caller: dict[str, Any], name: Optional[str]) -> dict[str, Any]:
        """対象の環境を選んだあと、その本番環境を返す。

        Args:
            caller: ``resolve_command_caller`` の結果。
            name: 環境の名前。空なら呼び出した環境。

        Returns:
            ``resolve_target_environment`` の結果に ``production_id`` を足した辞書。

        Raises:
            DomainError: 環境が無いとき、その環境に本番環境が無いとき（404「本番環境はありません」）。
        """
        target = self.resolve_target_environment(caller, name)
        with session_scope(self._sessions) as db:
            production_id = db.scalar(
                select(ProductionEnvironment.id).where(ProductionEnvironment.environment_id == target["environment_id"])
            )
        if production_id is None:
            raise DomainError("not_found", NO_PRODUCTION, None, 404)
        return {**target, "production_id": int(production_id)}

    def find_app_id(self, environment_id: int, app_name: Any, production_id: Optional[int] = None) -> int:
        """対象の環境か本番環境の中から、名前で公開アプリを探す。

        Raises:
            DomainError: その名前の公開アプリが無いとき（400）。
        """
        owner_condition = (
            PublishedApp.production_id == production_id
            if production_id is not None
            else PublishedApp.environment_id == environment_id
        )
        with session_scope(self._sessions) as db:
            app_id = (
                db.scalar(select(PublishedApp.id).where(owner_condition, PublishedApp.name == app_name))
                if isinstance(app_name, str)
                else None
            )
        if app_id is None:
            raise invalid(NO_APP)
        return int(app_id)

    def find_user_id(self, username: Any) -> int:
        """利用者の管理の操作の相手を、ユーザー名から探す。

        Raises:
            DomainError: そのユーザー名の利用者が登録されていないとき（404）。
        """
        with session_scope(self._sessions) as db:
            user_id = (
                db.scalar(select(User.id).where(User.username == username)) if isinstance(username, str) else None
            )
        if user_id is None:
            raise DomainError("not_found", NO_USER, None, 404)
        return int(user_id)

    def require_admin_owner(self, caller: dict[str, Any]) -> None:
        """持ち主が管理者であることを確かめる。

        Raises:
            DomainError: 持ち主が管理者でないとき（403）。
        """
        if caller["owner_role"] != "admin":
            logger.info("権限の無い操作を断りました: 利用者 %d（コマンドからの管理者の操作）", caller["owner_id"])
            raise forbidden(ADMIN_ONLY)

    # ---- 接続設定の一部の変更 ----

    def merge_connection_settings(self, owner_id: int, part: str, payload: dict[str, Any]) -> dict[str, Any]:
        """接続設定の AI の部分か Git の部分だけを依頼の値に置き換え、ほかは登録済みの値のまま保存する。

        登録済みのキーとアクセストークンは、空で渡して登録済みの値を変えない扱いにする。登録済みの Git の値は
        接続設定の Git の値の読み取りで読む。Git の種類が ``none`` なら、Git の部分を空にする（Git の接続先を
        未登録に戻す）。種類が ``github`` でホスト名を受けたら断る。アクセストークンは任意で、``clear_token`` は
        そのまま保存の処理の消す指定に渡す。

        Args:
            owner_id: 持ち主の番号。
            part: ``ai`` か ``git``。
            payload: 依頼の値。AI は ``mode``、``url``、``key``、``model``。Git は ``kind``、``host``、``token``、
                ``name``、``email``、``clear_token``。

        Returns:
            保存後の接続設定（キーとトークンは伏せ字）。

        Raises:
            DomainError: 依頼の値の誤り（接続設定は変えない）。
        """
        with session_scope(self._sessions) as db:
            row = db.get(ConnectionSettings, owner_id)
            git = read_git_connection(row)
            merged: dict[str, Any] = {
                "ai_mode": (row.ai_mode or "") if row else "",
                "ai_base_url": (row.ai_base_url or "") if row else "",
                "ai_key": "",
                "ai_model": (row.ai_model or "") if row else "",
                "git_kind": git["kind"],
                "git_host": git["host"],
                "git_token": "",
                "git_user_name": git["user_name"],
                "git_user_email": git["user_email"],
            }
        if part == "ai":
            mode = _text(payload, "mode")
            merged["ai_mode"] = mode
            merged["ai_base_url"] = _text(payload, "url")
            merged["ai_model"] = _text(payload, "model")
            merged["ai_key"] = _text(payload, "key")
            if mode == "endpoint" and not merged["ai_key"]:
                raise invalid(AI_KEY_REQUIRED, "ai_key")
        elif part == "git":
            kind = _text(payload, "kind")
            if kind == "none":
                merged.update(
                    {"git_kind": "", "git_host": "", "git_token": "", "git_user_name": "", "git_user_email": ""}
                )
            else:
                if kind not in ("gitlab", "github"):
                    raise invalid(GIT_KIND_REQUIRED, "git_kind")
                host = _text(payload, "host")
                if kind == "github" and host:
                    raise invalid(GITHUB_HOST_NOT_ALLOWED, "git_host")
                merged.update(
                    {
                        "git_kind": kind,
                        "git_host": host,
                        "git_token": _text(payload, "token"),
                        "git_user_name": _text(payload, "name"),
                        "git_user_email": _text(payload, "email"),
                        "clear_git_token": payload.get("clear_token") is True,
                    }
                )
        else:
            raise invalid("変える接続設定を選んでください")
        result: dict[str, Any] = self.connection_settings.save(owner_id, merged)
        return result

    # ---- 環境の作成、停止、削除 ----

    def create_environment(
        self, caller: dict[str, Any], name: Any, set_names: Any, repository_url: Any = None
    ) -> dict[str, Any]:
        """呼び出した環境の画面と同じ言語で、持ち主の新しい環境の作成を受け付ける。

        Args:
            caller: ``resolve_command_caller`` の結果。
            name: 環境の名前。
            set_names: 選んだセットの名前の配列（依頼の値そのまま。検査は環境の作成の受け付けが行う）。
            repository_url: 作業フォルダへ clone するリポジトリの URL。空なら clone しない。

        Returns:
            作成中の環境。
        """
        self.environments.validate_name(name)
        validate_repository_url(repository_url)
        language = self.provisioner.read_ui_language(caller["environment_id"])
        result: dict[str, Any] = self.environments.create_environment(
            caller["owner_id"], name, set_names, ui_language=language, repository_url=repository_url
        )
        return result

    def stop_environment(self, caller: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
        """対象の環境を停止する。対象が呼び出した環境なら、応答を返してからコンテナを止める。"""
        result: dict[str, Any] = self.environments.stop_environment(
            caller["owner_id"], target["environment_id"], reply_wait=bool(target["is_caller"])
        )
        return result

    def delete_environment(self, caller: dict[str, Any], target: dict[str, Any]) -> None:
        """対象の環境を削除する。対象が呼び出した環境なら、応答を返してからコンテナを消す。"""
        self.environments.delete_environment(
            caller["owner_id"], target["environment_id"], target["name"], reply_wait=bool(target["is_caller"])
        )

    # ---- 持ち主の変更 ----

    def transfer_owner(
        self, caller: dict[str, Any], current_owner: Any, environment_name: Any, new_owner: Any
    ) -> dict[str, Any]:
        """持ち主が管理者のときだけ、今の持ち主のユーザー名と環境の名前で指した環境の持ち主を変える。

        Raises:
            DomainError: 持ち主が管理者でないとき（403）。ほかは持ち主の変更の断りのとおり。
        """
        self.require_admin_owner(caller)
        result: dict[str, Any] = self.owner_transfer.transfer_by_names(
            caller["owner_username"], current_owner, environment_name, new_owner
        )
        return result
