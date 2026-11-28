"""OpenAlex 公开 API 采集源。

OpenAlex（https://api.openalex.org）是开放学术图谱，图书条目带主题（topics）、
引用数与摘要倒排索引（``abstract_inverted_index``），适合做后续「数据挖掘」
（主题分布、引用热度）。

注意：OpenAlex 的 Work 没有 ISBN 字段，靠「书名+作者」指纹去重。
"""

from __future__ import annotations

from typing import Any, Iterator

from django.conf import settings

from .base import BaseSource, RawBookItem
from .http import PoliteHttpClient


def abstract_from_inverted_index(index: dict[str, list[int]] | None, max_chars: int = 1500) -> str:
    """把 OpenAlex 的倒排索引还原成摘要文本。

    形如 ``{"The": [0], "book": [1, 5]}``，按位置拼回句子；
    索引缺失时返回空串。
    """
    if not index:
        return ""
    positions: list[tuple[int, str]] = []
    for word, indexes in index.items():
        for position in indexes:
            positions.append((int(position), str(word)))
    positions.sort(key=lambda pair: pair[0])
    text = " ".join(word for _, word in positions)
    return text[:max_chars]


class OpenAlexSource(BaseSource):
    """按关键词检索 OpenAlex 里 ``type=book`` 的作品。"""

    name = "openalex"
    display_name = "OpenAlex"
    ENDPOINT = "https://api.openalex.org/works"

    def __init__(self, client: PoliteHttpClient | None = None) -> None:
        self.client = client or PoliteHttpClient()

    def fetch(self, *, query: str, limit: int, offset: int = 0) -> Iterator[RawBookItem]:
        """抓一页（单页上限 200，按 offset 换算页码）。"""
        per_page = max(1, min(limit, 200))
        page = offset // per_page + 1
        params: dict[str, Any] = {
            "filter": "type:book",
            "search": query,
            "per-page": per_page,
            "page": page,
            "mailto": settings.CRAWLER_CONTACT_EMAIL,
        }
        payload = self.client.get_json(self.ENDPOINT, params)
        for item in payload.get("results", []):
            yield self._to_item(item)

    def _to_item(self, item: dict[str, Any]) -> RawBookItem:
        """OpenAlex work → 统一原始结构。"""
        authors = [
            (authorship.get("author") or {}).get("display_name", "")
            for authorship in item.get("authorships") or []
        ]
        topics = [
            (topic.get("display_name") or "") for topic in item.get("topics") or []
        ]

        raw_isbn = item.get("isbn") or ""
        if isinstance(raw_isbn, list):
            raw_isbn = raw_isbn[0] if raw_isbn else ""

        return RawBookItem(
            title=str(item.get("display_name") or item.get("title") or ""),
            author="; ".join([author for author in authors[:3] if author]),
            isbn=str(raw_isbn),
            cover_url="",
            description=abstract_from_inverted_index(item.get("abstract_inverted_index")),
            subjects=[topic for topic in topics if topic],
            rating=None,
            rating_count=None,
            external_id=str(item.get("id") or ""),
            payload={
                "openalex_id": item.get("id"),
                "publication_year": item.get("publication_year"),
                "cited_by_count": item.get("cited_by_count"),
                "doi": item.get("doi"),
                "topics": item.get("topics"),
            },
        )
