"""環境の画面（claudecodeui）の言語の決め方。claudecodeui が持つ言語の一覧と、ブラウザの言語からの当てはめ。"""

from typing import Optional

DEFAULT_UI_LANGUAGE = "en"

UI_LANGUAGES = (
    "en",
    "fr",
    "es",
    "ko",
    "zh-CN",
    "zh-TW",
    "ja",
    "ru",
    "de",
    "tr",
    "it",
    "id",
    "cs",
    "he",
    "pt-BR",
)

_PLAIN_LANGUAGES = frozenset(language for language in UI_LANGUAGES if "-" not in language)
_TRADITIONAL_CHINESE_PARTS = frozenset({"tw", "hk", "hant"})


def _is_refused(parameters: list[str]) -> bool:
    """``q=0`` の指定があれば True を返す。"""
    for parameter in parameters:
        name, _, value = parameter.partition("=")
        if name.strip().lower() != "q":
            continue
        try:
            return float(value.strip()) == 0
        except ValueError:
            return False
    return False


def _match(tag: str) -> Optional[str]:
    """1 つの言語の指定を、claudecodeui が持つ言語に当てはめる。当てはまらなければ None。"""
    parts = [part for part in tag.split("-") if part]
    if not parts:
        return None
    language = parts[0].lower()
    if language == "zh":
        rest = {part.lower() for part in parts[1:]}
        return "zh-TW" if rest & _TRADITIONAL_CHINESE_PARTS else "zh-CN"
    if language == "pt":
        return "pt-BR"
    if language in _PLAIN_LANGUAGES:
        return language
    return None


def choose_ui_language(accept_language: Optional[str]) -> str:
    """ブラウザが希望する言語（``Accept-Language`` の値）から、環境の画面の言語を決める。

    書かれた順に見て、claudecodeui が持つ言語に最初に当てはまったものを返す。``q=0`` の言語、``*``、
    空の項目は飛ばす。地域の違いは無視する（中国語は繁体字か簡体字かを見る。ポルトガル語は ``pt-BR``）。

    Args:
        accept_language: ``Accept-Language`` ヘッダーの値。無ければ None。

    Returns:
        claudecodeui の言語の値。当てはまるものが無ければ ``en``。
    """
    if not accept_language:
        return DEFAULT_UI_LANGUAGE
    for item in accept_language.split(","):
        tag, *parameters = item.split(";")
        tag = tag.strip()
        if not tag or tag == "*" or _is_refused(parameters):
            continue
        matched = _match(tag)
        if matched is not None:
            return matched
    return DEFAULT_UI_LANGUAGE


def normalize_ui_language(value: object) -> str:
    """claudecodeui の利用者の設定の言語を、一覧にある値に揃える。

    Args:
        value: 利用者の設定の言語（``userLanguage``）。

    Returns:
        一覧にあればその値、無ければ ``en``。
    """
    if isinstance(value, str) and value in UI_LANGUAGES:
        return value
    return DEFAULT_UI_LANGUAGE
