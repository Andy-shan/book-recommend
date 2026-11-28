"""清洗层单元测试（纯函数，不需要数据库）。"""

from __future__ import annotations

from apps.crawler.services.base import RawBookItem
from apps.crawler.services.cleaner import (
    build_tags,
    clean_item,
    fingerprint,
    guess_category,
    map_rating,
    normalize_author,
    normalize_isbn,
    normalize_text,
)


def test_normalize_text_fullwidth_and_space() -> None:
    """全角字母/日文全角空格 → NFKC 归一。"""
    assert normalize_text("ＣＬＥＡＮ　ＡＲＣＨＩＴＥＣＴＵＲＥ") == "CLEAN ARCHITECTURE"


def test_normalize_text_strips_zero_width() -> None:
    """零宽字符是复制粘贴最常见的脏数据。"""
    assert normalize_text("代码\u200b整洁\u200d之道\ufeff") == "代码整洁之道"


def test_normalize_isbn13_valid() -> None:
    """带连字符的合法 ISBN-13 归一为 13 位纯数字。"""
    assert normalize_isbn("978-0-13-235088-4") == "9780132350884"


def test_normalize_isbn13_invalid_checksum() -> None:
    """校验位错误的 ISBN 必须丢弃，否则会污染唯一索引。"""
    assert normalize_isbn("9787302512722") is None


def test_normalize_isbn10_valid() -> None:
    assert normalize_isbn("0-13-110362-8") == "0131103628"


def test_normalize_isbn10_with_x() -> None:
    assert normalize_isbn("097522980X") == "097522980X"


def test_normalize_isbn_empty() -> None:
    assert normalize_isbn("") is None
    assert normalize_isbn(None) is None


def test_normalize_author_multi_and_prefix() -> None:
    """多作者取前 3 位，去掉 ``by`` 前缀。"""
    assert normalize_author("by Thomas H. Cormen; Charles E. Leiserson; Ronald L. Rivest; Clifford Stein") == (
        "Thomas H. Cormen, Charles E. Leiserson, Ronald L. Rivest"
    )


def test_map_rating_scales() -> None:
    """5 / 10 / 100 分制都映射到 1-5。"""
    assert map_rating(4.5) == 4.5
    assert map_rating(9.0) == 4.5
    assert map_rating(90) == 4.5
    assert map_rating(0) is None
    assert map_rating(None) is None
    assert map_rating(120) is None


def test_guess_category_from_subjects() -> None:
    assert guess_category(["Software Engineering", "Algorithms"]) == "计算机"
    assert guess_category(["History", "Civilization"]) == "历史"
    assert guess_category(["Cooking"]) is None


def test_guess_category_falls_back_to_title() -> None:
    """Crossref 图书常无 subject，书名参与匹配才不会整批「未分类」。"""
    assert guess_category([], "Machine Learning for Beginners") == "计算机"
    assert guess_category([], "Physics for Everyone") == "科普"


def test_fingerprint_case_and_punctuation_insensitive() -> None:
    """指纹用于无 ISBN 去重，大小写与标点不应影响结果。"""
    left = fingerprint("Clean Code!", "Robert C. Martin")
    right = fingerprint("clean code", "robert c. martin")
    assert left == right
    assert left != fingerprint("Clean Code", "Someone Else")


def test_build_tags_limits_and_noise() -> None:
    tags = build_tags(["General", "软件架构", "软件架构", "This is a very long subject sentence over twenty chars"], "计算机")
    assert tags == ["软件架构"]


def test_clean_item_dirty_record() -> None:
    """一条「全角书名 + 带连字符 ISBN + 主题词」的脏数据。"""
    item = RawBookItem(
        title="ＣＬＥＡＮ　ＡＲＣＨＩＴＥＣＴＵＲＥ",
        author="Robert C. Martin",
        isbn="978-0-13-235088-4",
        subjects=["Software Architecture"],
        rating=9.0,
    )
    cleaned = clean_item(item)
    assert cleaned.is_valid
    assert cleaned.title == "CLEAN ARCHITECTURE"
    assert cleaned.isbn == "9780132350884"
    assert cleaned.category == "计算机"
    assert cleaned.rating == 4.5
    assert cleaned.fingerprint


def test_clean_item_missing_title_is_invalid() -> None:
    cleaned = clean_item(RawBookItem(title="   ", author=""))
    assert not cleaned.is_valid
    assert "title_missing" in cleaned.notes
    assert "author_missing" in cleaned.notes
