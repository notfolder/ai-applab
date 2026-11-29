"""環境の画面の言語の決め方（ブラウザが希望する言語からの当てはめ）の単体テスト。"""

import pytest

from applab.services.ui_language import UI_LANGUAGES, choose_ui_language, normalize_ui_language


def test_claudecodeuiが持つ言語は15個():
    assert len(UI_LANGUAGES) == 15
    assert set(UI_LANGUAGES) == {
        "en", "fr", "es", "ko", "zh-CN", "zh-TW", "ja", "ru", "de", "tr", "it", "id", "cs", "he", "pt-BR",
    }


@pytest.mark.parametrize(
    ("header", "language"),
    [
        ("ja-JP", "ja"),
        ("ja", "ja"),
        ("en-US", "en"),
        ("en-GB", "en"),
        ("zh-TW", "zh-TW"),
        ("zh-HK", "zh-TW"),
        ("zh-Hant", "zh-TW"),
        ("zh-hant-tw", "zh-TW"),
        ("zh", "zh-CN"),
        ("zh-CN", "zh-CN"),
        ("zh-Hans-CN", "zh-CN"),
        ("pt", "pt-BR"),
        ("pt-PT", "pt-BR"),
        ("pt-BR", "pt-BR"),
        ("FR-ca", "fr"),
        ("ko-KR", "ko"),
        ("he-IL", "he"),
    ],
)
def test_地域の違いは無視して言語で合わせる(header, language):
    assert choose_ui_language(header) == language


def test_claudecodeuiに無い言語だけなら英語():
    assert choose_ui_language("th") == "en"
    assert choose_ui_language("th-TH, vi;q=0.5") == "en"


def test_書かれた順の先頭で合うものを使う():
    assert choose_ui_language("th, ja;q=0.8") == "ja"
    assert choose_ui_language("de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7") == "de"
    assert choose_ui_language("en;q=0.1, ja;q=0.9") == "en"


@pytest.mark.parametrize("header", ["ja;q=0, en", "ja;q=0.0, en", "ja; q=0.000 ,en"])
def test_q0の言語は飛ばす(header):
    assert choose_ui_language(header) == "en"


def test_q0の言語だけなら英語():
    assert choose_ui_language("ja;q=0") == "en"
    assert choose_ui_language("fr;q=0,de;q=0") == "en"


def test_アスタリスクと空の項目は飛ばす():
    assert choose_ui_language("*, ja") == "ja"
    assert choose_ui_language("*;q=0.5,fr") == "fr"
    assert choose_ui_language(" , ,ko") == "ko"
    assert choose_ui_language("*") == "en"


@pytest.mark.parametrize("header", [None, "", "   ", ",,"])
def test_ヘッダーが無ければ英語(header):
    assert choose_ui_language(header) == "en"


def test_qの値が読めない指定は飛ばさない():
    assert choose_ui_language("ja;q=abc, en") == "ja"


@pytest.mark.parametrize(("value", "expected"), [("ja", "ja"), ("zh-TW", "zh-TW"), ("th", "en"), (None, "en"), (3, "en")])
def test_利用者の設定の言語を一覧の値に揃える(value, expected):
    assert normalize_ui_language(value) == expected
