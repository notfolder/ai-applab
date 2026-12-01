"""基盤の入口。API と画面の配信を組み立て、起動時の初期化と整合を呼ぶ。"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any, AsyncIterator, Optional

from claudecodeui_client import ClaudecodeuiClient
from docker_client import DockerClient
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from git_repository_client import GitRepositoryClient
from nas_volume_client import NasVolumeClient

from applab.api import (
    auth,
    connection_settings,
    environments,
    gate,
    internal,
    nas_mounts,
    production,
    published_apps,
    share_permissions,
    signing_keys,
    users,
)
from applab.api.dependencies import register_error_handlers
from applab.config import ENVIRONMENT_UID, Settings
from applab.database import create_session_factory
from applab.security import IdentitySigner, PasswordHasher, SessionManager
from applab.services.app_folder import AppFolder
from applab.services.app_probe import AppProbe
from applab.services.connection_settings import ConnectionSettingsService
from applab.services.environments import EnvironmentService
from applab.services.gate import GateService
from applab.services.monitoring import ProductionMonitor
from applab.services.nas_mounts import NasMountService
from applab.services.notifications import NotificationService
from applab.services.owner_transfer import OwnerTransferService
from applab.services.production import ProductionService
from applab.services.production_dotenv import ProductionDotenvService
from applab.services.production_provisioner import ProductionProvisioner
from applab.services.provisioner import EnvironmentProvisioner
from applab.services.published_apps import PublishedAppService
from applab.services.relay import RelayPolicy, RelayServer
from applab.services.relay_records import RelayRecordStore
from applab.services.releases import ReleaseManager
from applab.services.remote_branch import RemoteBranchChecker
from applab.services.settings_command import SettingsCommandService
from applab.services.shares import ShareService
from applab.services.skill_sets import SkillSetService
from applab.services.users import UserService

logger = logging.getLogger("applab")


def configure_logging() -> None:
    """動作ログとエラーログを、時刻と種類を付けて標準出力に出す。"""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # 通信の URL（キーやトークンが入りうる）を出すライブラリのログを抑える
    for name in ("httpx", "httpcore", "docker", "urllib3"):
        logging.getLogger(name).setLevel(logging.WARNING)


def build_services(settings: Settings, **overrides: Any) -> SimpleNamespace:
    """設定から、連携ライブラリと業務の処理の一式を組み立てる。

    Args:
        settings: 基盤の設定。
        **overrides: 差し替える部品（``docker``、``git``、``nas``、``claudecodeui``、``spawn``、``sleep``、
            ``clock``、``mail``、``probe``、``retry_wait``、``open_socket``、``relay_port``、``monitor_interval``）。
            テストで渡す。

    Returns:
        業務の処理の一式。
    """
    sessions = create_session_factory(os.path.join(settings.data_dir, "applab.db"))
    session_manager = SessionManager.from_file(os.path.join(settings.data_dir, "session_secret"))
    signer = IdentitySigner.from_file(os.path.join(settings.data_dir, "identity_key.pem"))
    hasher = PasswordHasher()

    docker = overrides.get("docker") or DockerClient()
    git = overrides.get("git") or GitRepositoryClient()
    nas = overrides.get("nas") or NasVolumeClient(
        host=settings.nas_host,
        share=settings.nas_share,
        username=settings.nas_username,
        password=settings.nas_password,
        domain=settings.nas_domain,
        app_folder=settings.nas_app_folder,
        probe_image=settings.environment_image,
        owner_uid=ENVIRONMENT_UID,
    )
    claudecodeui = overrides.get("claudecodeui") or (lambda url: ClaudecodeuiClient(url))
    timing = {key: overrides[key] for key in ("sleep", "clock") if key in overrides}

    shares = ShareService(sessions, docker, settings)
    skill_sets = SkillSetService(settings, git)
    app_folder = AppFolder(settings, docker)
    provisioner = EnvironmentProvisioner(
        sessions, settings, docker, claudecodeui, nas, skill_sets, shares, app_folder=app_folder, **timing
    )
    environment_options = dict(timing)
    if "spawn" in overrides:
        environment_options["spawn"] = overrides["spawn"]
    environment_service = EnvironmentService(sessions, settings, provisioner, skill_sets, **environment_options)

    retry_wait = overrides["retry_wait"] if "retry_wait" in overrides else settings.notification_retry_wait_seconds
    notifier = NotificationService(sessions, settings, mail_client=overrides.get("mail"), retry_wait=retry_wait)
    probe = overrides.get("probe") or AppProbe()
    relay_records = RelayRecordStore(sessions)
    production_provisioner = ProductionProvisioner(sessions, settings, docker, nas, **timing)
    productions = ProductionService(
        sessions,
        settings,
        production_provisioner,
        ReleaseManager(settings, docker, app_folder),
        ProductionDotenvService(sessions, settings),
        probe,
        notifier,
        relay_records,
        remote_branches=RemoteBranchChecker(app_folder),
        **environment_options,
    )
    relay_options = {key: overrides[key] for key in ("open_socket",) if key in overrides}
    if "relay_port" in overrides:
        relay_options["port"] = overrides["relay_port"]
    relay = RelayServer(sessions, RelayPolicy(), relay_records, production_provisioner.relay_socket, **relay_options)
    interval = overrides["monitor_interval"] if "monitor_interval" in overrides else settings.monitor_interval_seconds
    monitor = ProductionMonitor(sessions, settings, probe, notifier, relay_records, interval=interval)

    users = UserService(sessions, hasher, shares, environment_service, productions=productions)
    connection_settings = ConnectionSettingsService(sessions)
    published_apps = PublishedAppService(sessions, settings)
    nas_mounts = NasMountService(sessions, settings, environment_service, productions)
    owner_transfer = OwnerTransferService(sessions, settings, environment_service, shares, notifier)
    return SimpleNamespace(
        settings=settings,
        sessions=sessions,
        session_manager=session_manager,
        signer=signer,
        hasher=hasher,
        shares=shares,
        skill_sets=skill_sets,
        provisioner=provisioner,
        environments=environment_service,
        users=users,
        connection_settings=connection_settings,
        published_apps=published_apps,
        nas_mounts=nas_mounts,
        notifier=notifier,
        probe=probe,
        relay_records=relay_records,
        production_provisioner=production_provisioner,
        productions=productions,
        relay=relay,
        monitor=monitor,
        owner_transfer=owner_transfer,
        gate=GateService(sessions, settings, session_manager, signer, claudecodeui),
        settings_command=SettingsCommandService(
            sessions,
            environment_service,
            provisioner,
            skill_sets,
            published_apps,
            shares,
            nas_mounts,
            users,
            connection_settings,
            productions=productions,
            owner_transfer=owner_transfer,
            relay_records=relay_records,
        ),
    )


def initialize(services: SimpleNamespace) -> None:
    """起動時の初期化と整合を行う。

    利用者が 1 人も居なければ最初の管理者を作り、環境と本番環境の状態と Docker の資源を合わせ、
    SMB サーバーの利用者を確かめる。DB と署名の鍵のファイルは、一式を組み立てるときに作ってある。
    """
    settings: Settings = services.settings
    services.users.ensure_initial_admin(settings.initial_admin_username, settings.initial_admin_password)
    try:
        services.environments.reconcile_on_startup()
    except Exception as error:
        logger.error("起動時の整合に失敗しました: %s", type(error).__name__)
    try:
        services.productions.reconcile_productions_on_startup()
    except Exception as error:
        logger.error("本番環境の起動時の整合に失敗しました: %s", type(error).__name__)
    try:
        services.shares.reconcile_users()
    except Exception as error:
        logger.error("SMB サーバーの利用者を確かめられませんでした: %s", type(error).__name__)


async def start_background_tasks(services: SimpleNamespace) -> None:
    """通知のイベントループを覚え、本番の調査の中継のサーバーと監視の処理を始める。"""
    services.notifier.attach_loop(asyncio.get_running_loop())
    try:
        await services.relay.start()
    except OSError as error:
        logger.error("本番の調査の中継を始められませんでした: %s", type(error).__name__)
    services.monitor.start()


async def stop_background_tasks(services: SimpleNamespace) -> None:
    """監視の処理を止め、中継のサーバーを閉じ、通知のイベントループを忘れる（始めたのと逆の順）。"""
    await services.monitor.stop()
    await services.relay.stop()
    services.notifier.attach_loop(None)


def create_app(settings: Optional[Settings] = None, services: Optional[SimpleNamespace] = None) -> FastAPI:
    """基盤のアプリケーションを組み立てる。

    Args:
        settings: 基盤の設定。空なら設定ファイルと環境変数から読む。
        services: 業務の処理の一式。テストで差し替えるときに渡す。

    Returns:
        FastAPI のアプリケーション。
    """
    configure_logging()
    settings = settings or (services.settings if services is not None else Settings.load())
    services = services or build_services(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info("基盤を起動します")
        initialize(services)
        await start_background_tasks(services)
        try:
            yield
        finally:
            await stop_background_tasks(services)

    app = FastAPI(title="AI アプリ開発環境の払い出し基盤", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.services = services
    register_error_handlers(app)
    for module in (
        auth,
        users,
        connection_settings,
        environments,
        production,
        nas_mounts,
        published_apps,
        share_permissions,
        signing_keys,
        gate,
        internal,
    ):
        app.include_router(module.router)

    frontend_dir = settings.frontend_dir

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str, _request: Request) -> Response:
        """画面の静的なファイルを配信する。ファイルが無いパスには、画面の入口を返す。"""
        if path.startswith(("api/", "gate/", "internal/")) or path in ("api", "gate", "internal"):
            return JSONResponse(
                status_code=404, content={"code": "not_found", "message": "見つかりません", "field": None}
            )
        root = os.path.realpath(frontend_dir)
        candidate = os.path.realpath(os.path.join(root, path))
        if path and candidate.startswith(root + os.sep) and os.path.isfile(candidate):
            return FileResponse(candidate)
        index = os.path.join(root, "index.html")
        if os.path.isfile(index):
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
        return JSONResponse(
            status_code=404, content={"code": "not_found", "message": "画面のファイルがありません", "field": None}
        )

    return app
