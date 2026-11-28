"""数据清洗（纯函数模块）。

刻意不依赖 Django / ORM —— 全部是字符串与数值处理函数，
因此可以用 pytest 直接单测（见 ``apps/crawler/tests/test_cleaner.py``）。

清洗规则一览：

- **文本归一化**：NFKC（全角→半角、兼容字符统一）、去零宽字符、空白折叠；
- **HTML 去标签**：Crossref 的 abstract 是 JATS 片段，需要剥标签并反转义实体；
- **ISBN 校验**：剥连字符后校验 10/13 位校验位，非法直接丢弃（避免污染唯一索引）；
- **作者归一**：多作者取前 3 位、去 ``by`` 前缀、去生卒年括号；
- **指纹**：sha1(归一化书名|归一化作者)，用于无 ISBN 时的去重；
- **评分刻度**：自动识别 5 / 10 / 100 分制并映射到 1-5；
- **分类猜测**：主题词关键词 → 已有 8 个分类；猜不到就留空并记备注。
"""

from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from dataclasses import dataclass, field

from .base import RawBookItem

# 零宽字符与不间断空格：复制粘贴和 PDF 提取里最常见的一类脏数据
_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")

# 分类关键词表：命中即归入对应分类（顺序代表优先级，计算机在最前）
CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("计算机", ("computer", "computing", "software", "programming", "algorithm", "data",
               "artificial intelligence", "machine learning", "database", "network",
               "python", "java", "算法", "编程", "计算机", "软件", "数据库", "人工智能")),
    ("经济管理", ("economic", "economics", "business", "management", "finance", "marketing",
                 "accounting", "invest", "经济", "管理", "金融", "营销", "会计", "投资", "商业")),
    ("心理学", ("psycholog", "mental", "cognitive", "behavior", "therapy",
               "心理", "认知", "行为", "情绪", "精神")),
    ("历史", ("history", "historical", "war", "civilization", "empire",
             "历史", "史学", "战争", "文明", "帝国", "考古")),
    ("哲学", ("philosoph", "ethics", "logic", "metaphysic", "哲学", "伦理", "逻辑", "思想")),
    ("艺术", ("art", "design", "music", "painting", "architecture", "photograph",
             "艺术", "设计", "音乐", "绘画", "建筑", "摄影", "美学")),
    ("文学", ("fiction", "novel", "poetry", "literature", "short stories", "drama",
             "小说", "散文", "诗歌", "文学", "戏剧", "传记")),
    ("科普", ("science", "physics", "biology", "mathematics", "astronomy", "nature",
             "科普", "物理", "生物", "数学", "天文", "自然", "科学")),
]

# 明显不是标签的长句 / 噪声主题词
_TAG_NOISE = {"general", "nonfiction", "non-fiction", "book", "books", "ebook", "large type books"}


def normalize_text(value: str | None) -> str:
    """统一空白、全半角与不可见字符。"""
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).translate(_INVISIBLE)
    text = text.replace("\xa0", " ")
    return _WS_RE.sub(" ", text).strip()


def strip_html(value: str | None) -> str:
    """剥标签 + 反转义实体（Crossref 的 abstract 是 JATS 片段）。"""
    if not value:
        return ""
    text = _TAG_RE.sub(" ", str(value))
    return normalize_text(html.unescape(text))


def is_valid_isbn10(raw: str) -> bool:
    """ISBN-10 校验位：加权和 mod 11 == 0（X 代表 10）。"""
    if len(raw) != 10 or not raw[:9].isdigit():
        return False
    total = sum((10 - index) * int(char) for index, char in enumerate(raw[:9]))
    check = raw[9].upper()
    total += 10 if check == "X" else int(check) if check.isdigit() else -1
    return total >= 0 and total % 11 == 0


def is_valid_isbn13(raw: str) -> bool:
    """ISBN-13 校验位：1/3 交替加权和 mod 10 == 0。"""
    if len(raw) != 13 or not raw.isdigit():
        return False
    total = sum(int(char) * (1 if index % 2 == 0 else 3) for index, char in enumerate(raw))
    return total % 10 == 0


def normalize_isbn(value: str | None) -> str | None:
    """剥掉连字符/空格并校验；非法返回 ``None``。

    不用「看起来像就留」的策略——ISBN 是 ``Book`` 的唯一索引，
    脏值一旦入库会让后续去重与入库全部报 IntegrityError。
    """
    if not value:
        return None
    raw = re.sub(r"[^0-9Xx]", "", str(value)).upper()
    if len(raw) == 10 and is_valid_isbn10(raw):
        return raw
    if len(raw) == 13 and is_valid_isbn13(raw):
        return raw
    return None


def normalize_title(value: str | None) -> str:
    """书名归一：去标签、去尾部标点、压缩空白。"""
    title = strip_html(value)
    title = title.strip(" \t-—:：,，;；/|")
    return title


def normalize_author(value: str | None) -> str:
    """作者归一：取前 3 位、去 ``by`` 前缀、去生卒年括号。"""
    text = strip_html(value)
    if not text:
        return ""
    text = re.sub(r"^(by|edited by|written by)\s+", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*\((?:b\.|d\.)?\s*\d{3,4}[^)]*\)\s*$", "", text)
    parts = [part.strip() for part in re.split(r"[;、|]|\s+and\s+|,\s*", text) if part.strip()]
    unique: list[str] = []
    for part in parts:
        if part not in unique:
            unique.append(part)
    return ", ".join(unique[:3])[:120]


def fingerprint(title: str | None, author: str | None) -> str:
    """书名+作者指纹（无 ISBN 时的去重依据）。"""
    left = re.sub(r"[^\w]+", "", normalize_title(title).lower())
    right = re.sub(r"[^\w]+", "", normalize_author(author).lower())
    return hashlib.sha1(f"{left}|{right}".encode("utf-8")).hexdigest()


def map_rating(value: float | int | str | None) -> float | None:
    """把外部评分映射到 1-5。

    自动识别刻度：``0-5`` 原样、``0-10`` 折半、``0-100`` 折 20；0 或负值视为「无评分」。
    """
    if value is None or value == "":
        return None
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    if score <= 0:
        return None
    if score > 100:
        return None
    if score > 10:
        score = score / 20
    elif score > 5:
        score = score / 2
    return round(min(max(score, 1.0), 5.0), 1)


def _match_category(text: str) -> str | None:
    for category, keywords in CATEGORY_RULES:
        if any(keyword in text for keyword in keywords):
            return category
    return None


def guess_category(subjects: list[str] | None, title: str = "") -> str | None:
    """按主题词 + 书名猜分类。

    Crossref / OpenAlex 的图书条目经常没有 subject，只靠主题词会让大量新书「未分类」，
    因此把书名一起参与匹配（多主题词时取先命中者，关键词表已按优先级排序）。
    """
    text = " ".join([*(subjects or []), title]).lower()
    if not text.strip():
        return None
    return _match_category(text)


def build_tags(subjects: list[str] | None, category: str | None = None, limit: int = 5) -> list[str]:
    """从主题词生成标签：去噪、去重、限制长度，最多 ``limit`` 个。"""
    if not subjects:
        return []
    tags: list[str] = []
    for raw in subjects:
        name = normalize_text(raw).strip(" .。")
        if not name or len(name) > 20:
            continue
        if name.lower() in _TAG_NOISE:
            continue
        if category and name == category:
            continue
        if name not in tags:
            tags.append(name)
    return tags[:limit]


@dataclass(slots=True)
class CleanedBook:
    """清洗后的图书（不含 ORM 依赖）。"""

    title: str
    author: str
    isbn: str | None
    cover_url: str
    description: str
    category: str | None
    tags: list[str]
    fingerprint: str
    rating: float | None = None
    rating_count: int | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """没有书名就无法入库。"""
        return bool(self.title)


def clean_item(item: RawBookItem) -> CleanedBook:
    """把一条原始记录清洗成 :class:`CleanedBook`，并在 ``notes`` 里记录所有降级动作。"""
    notes: list[str] = []

    title = normalize_title(item.title)[:200]
    if not title:
        notes.append("title_missing")

    author = normalize_author(item.author)
    if not author:
        author = "佚名"
        notes.append("author_missing")

    raw_isbn = normalize_text(item.isbn)
    isbn = normalize_isbn(raw_isbn)
    if raw_isbn and not isbn:
        notes.append("isbn_invalid")

    cover_url = normalize_text(item.cover_url)
    if cover_url and not cover_url.startswith(("http://", "https://")):
        notes.append("cover_invalid")
        cover_url = ""

    description = strip_html(item.description)
    if len(description) > 2000:
        description = description[:2000]
        notes.append("description_truncated")

    subjects = [normalize_text(subject) for subject in (item.subjects or [])]
    subjects = [subject for subject in subjects if subject][:12]

    category = guess_category(subjects, title)
    if not category:
        notes.append("category_unmapped")

    tags = build_tags(subjects, category)
    rating = map_rating(item.rating)
    if item.rating is not None and rating is None:
        notes.append("rating_dropped")

    return CleanedBook(
        title=title,
        author=author,
        isbn=isbn,
        cover_url=cover_url,
        description=description,
        category=category,
        tags=tags,
        fingerprint=fingerprint(title, author),
        rating=rating,
        rating_count=item.rating_count,
        notes=notes,
    )
