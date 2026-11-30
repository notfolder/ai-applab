"""本番の .env の項目の処理の単体テスト。"""

import json

import pytest

from applab.config import Settings
from applab.database import create_session_factory, engine_of, session_scope
from applab.errors import DomainError
from applab.models import Environment, ProductionDotenvItem, ProductionEnvironment, User
from applab.services.production_dotenv import ProductionDotenvService, render_dotenv


@pytest.fixture
def sessions(tmp_path):
    factory = create_session_factory(str(tmp_path / "applab.db"))
    yield factory
    engine_of(factory).dispose()


@pytest.fixture
def service(sessions, tmp_path):
    settings = Settings(settings_file=str(tmp_path / "none.yaml"), prod_state_dir=str(tmp_path / "prod-state"))
    return ProductionDotenvService(sessions, settings)


@pytest.fixture
def production_id(sessions):
    with session_scope(sessions) as db:
        owner = User(username="taro", display_name="太郎", password_hash="h", role="user")
        db.add(owner)
        db.flush()
        environment = Environment(
            owner_id=owner.id, name="app", state="running", screen_port=21000, subnet_index=0, internal_token="t"
        )
        db.add(environment)
        db.flush()
        production = ProductionEnvironment(environment_id=environment.id, state="running", memory_gb=2, cpus=1, subnet_index=0)
        db.add(production)
        db.flush()
        return production.id


@pytest.mark.parametrize("name", ["DB_PASSWORD", "A", "A1_B2", "X" * 100])
def test_項目の名前の規則に合うものは通る(name):
    assert ProductionDotenvService.validate_item(name, "v") == (name, "v")


@pytest.mark.parametrize("name", ["db_password", "Db", "1ABC", "_ABC", "A-B", "A B", "", "X" * 101, None, "Ａ"])
def test_項目の名前の規則に合わないものは断る(name):
    with pytest.raises(DomainError) as caught:
        ProductionDotenvService.validate_item(name, "v")
    assert caught.value.message == "項目の名前は半角の英大文字、数字、下線にしてください"
    assert caught.value.status == 400


@pytest.mark.parametrize("value", ["a\nb", "a\rb", "\n"])
def test_値に改行は使えない(value):
    with pytest.raises(DomainError) as caught:
        ProductionDotenvService.validate_item("A", value)
    assert caught.value.message == "値に改行は使えません"


def test_値は4000文字まで():
    assert ProductionDotenvService.validate_item("A", "v" * 4000)[1] == "v" * 4000
    with pytest.raises(DomainError) as caught:
        ProductionDotenvService.validate_item("A", "v" * 4001)
    assert caught.value.message == "値は 4000 文字までです"


def test_値は空でもよい():
    assert ProductionDotenvService.validate_item("A", "") == ("A", "")
    assert ProductionDotenvService.validate_item("A", None) == ("A", "")


def test_追加と変更と一覧と秘密の伏せ字(sessions, service, production_id):
    with session_scope(sessions) as db:
        service.set_item(db, production_id, "DB_PASSWORD", "very-secret-9876", True)
        service.set_item(db, production_id, "API_WORKERS", "4", False)
        service.set_item(db, production_id, "SHORT", "abc", True)
    with session_scope(sessions) as db:
        assert service.list_items(db, production_id) == [
            {"name": "API_WORKERS", "value": "4", "is_secret": False},
            {"name": "DB_PASSWORD", "value": "****9876", "is_secret": True},
            {"name": "SHORT", "value": "****", "is_secret": True},
        ]
        service.set_item(db, production_id, "API_WORKERS", "8", False)
    with session_scope(sessions) as db:
        assert service.list_items(db, production_id)[0]["value"] == "8"
        assert db.query(ProductionDotenvItem).count() == 3


def test_削除と無い項目の削除(sessions, service, production_id):
    with session_scope(sessions) as db:
        service.set_item(db, production_id, "A", "1", False)
    with session_scope(sessions) as db:
        service.delete_item(db, production_id, "A")
    with session_scope(sessions) as db:
        assert service.list_items(db, production_id) == []
        with pytest.raises(DomainError) as caught:
            service.delete_item(db, production_id, "A")
        assert caught.value.message == "その項目はありません"


def test_写しの保存と戻し(sessions, service, production_id):
    with session_scope(sessions) as db:
        service.set_item(db, production_id, "A", "1", False)
        service.set_item(db, production_id, "S", "secret-0001", True)
    with session_scope(sessions) as db:
        production = db.get(ProductionEnvironment, production_id)
        service.save_snapshot(db, production)
        service.set_item(db, production_id, "A", "2", False)
        service.set_item(db, production_id, "NEW", "x", False)
        service.delete_item(db, production_id, "S")
    with session_scope(sessions) as db:
        production = db.get(ProductionEnvironment, production_id)
        assert json.loads(production.previous_dotenv) == [
            {"name": "A", "value": "1", "is_secret": False},
            {"name": "S", "value": "secret-0001", "is_secret": True},
        ]
        assert service.restore_snapshot(db, production) is True
    with session_scope(sessions) as db:
        rows = {row.name: (row.value, row.is_secret) for row in db.query(ProductionDotenvItem).all()}
        assert rows == {"A": ("1", False), "S": ("secret-0001", True)}


def test_写しが無ければ戻さない(sessions, service, production_id):
    with session_scope(sessions) as db:
        service.set_item(db, production_id, "A", "1", False)
        assert service.restore_snapshot(db, db.get(ProductionEnvironment, production_id)) is False
    with session_scope(sessions) as db:
        assert db.query(ProductionDotenvItem).count() == 1


def test_ファイルの中身は名前の順で値を引用符で囲む():
    content = render_dotenv(
        [
            ("PLAIN", "abc"),
            ("DOLLAR", "a$b${C}"),
            ("DOUBLE", 'say "hi"'),
            ("BACK", "c:\\path"),
            ("SINGLE", "it's $HOME \\ \"q\""),
            ("EMPTY", ""),
        ]
    )
    assert content == (
        "BACK='c:\\path'\n"
        "DOLLAR='a$b${C}'\n"
        "DOUBLE='say \"hi\"'\n"
        "EMPTY=''\n"
        "PLAIN='abc'\n"
        'SINGLE="it\'s \\$HOME \\\\ \\"q\\""\n'
    )


def test_項目が無ければ空のファイル():
    assert render_dotenv([]) == ""


def test_ファイルの書き出しは本番環境のフォルダのenvに全体を書き直す(sessions, service, production_id, tmp_path):
    with session_scope(sessions) as db:
        service.set_item(db, production_id, "B", "2", False)
        service.set_item(db, production_id, "A", "it's", True)
    path = service.write_file(production_id)
    assert path == str(tmp_path / "prod-state" / str(production_id) / "env" / ".env")
    with open(path, encoding="utf-8") as handle:
        assert handle.read() == "A=\"it's\"\nB='2'\n"
    with session_scope(sessions) as db:
        service.delete_item(db, production_id, "B")
    service.write_file(production_id)
    with open(path, encoding="utf-8") as handle:
        assert handle.read() == "A=\"it's\"\n"
