"""Crossref 公开 API 采集源。

Crossref（https://api.crossref.org）是学术出版界的开放元数据登记机构，
图书条目带 DOI / ISBN / 出版社 / 出版年 / 主题词，公开可查、无需 API Key，
``robots.txt`` 对 API 路径开放。请求里带 ``mailto`` 是 Crossref 推荐的礼貌做法
（方便对方在异常流量时联系而非直接封禁）。
"""

from __future__ import annotations

from typing import Any, Iterator

from django.conf import settings

from .base import BaseSource, RawBookItem
from .http import PoliteHttpClient


class CrossrefSource(BaseSource):
    """按查询词抓取 Crossref 里 ``type=book`` 的条目。"""

    name = "crossref"
    display_name = "Crossref"
    ENDPOINT = "https://api.crossref.org/works"
    SELECT_FIELDS = "DOI,title,author,editor,ISBN,publisher,published,abstract,subject,URL"

    def __init__(self, client: PoliteHttpClient | None = None) -> None:
        self.client = client or PoliteHttpClient()

    def fetch(self, *, query: str, limit: int, offset: int = 0) -> Iterator[RawBookItem]:
        """抓一页（Crossref 单页上限 100 条）。"""
        params: dict[str, Any] = {
            "query.bibliographic": query,
            "filter": "type:book",
            "rows": max(1, min(limit, 100)),
            "offset": max(offset, 0),
            "select": self.SELECT_FIELDS,
            "mailto": settings.CRAWLER_CONTACT_EMAIL,
        }
        payload = self.client.get_json(self.ENDPOINT, params)
        for item in payload.get("message", {}).get("items", []):
            yield self._to_item(item)

    @staticmethod
    def _first(value: Any) -> str:
        """Crossref 的 title/ISBN 都是列表，取第一个非空值。"""
        if isinstance(value, list):
            for entry in value:
                if entry:
                    return str(entry)
            return ""
        return str(value or "")

    def _to_item(self, item: dict[str, Any]) -> RawBookItem:
        """Crossref item → 统一原始结构。"""
        authors: list[str] = []
        for author in item.get("author") or []:
            name = " ".join(filter(None, [author.get("given"), author.get("family")])).strip()
            if name:
                authors.append(name)

        # 不少图书只有编者（编著/论文集），没有作者时退而用 editor，避免整批记为「佚名」
        editors: list[str] = []
        for editor in item.get("editor") or []:
            name = " ".join(filter(None, [editor.get("given"), editor.get("family")])).strip()
            if name:
                editors.append(name)
        if not authors and editors:
            authors = editors

        published = (item.get("published") or {}).get("date-parts") or []
        year = published[0][0] if published and published[0] else ""
        publisher = item.get("publisher") or ""

        subjects = item.get("subject") or []
        description = item.get("abstract") or ""

        return RawBookItem(
            title=self._first(item.get("title")),
            author="; ".join(authors[:3]),
            isbn=self._first(item.get("ISBN")),
            cover_url="",
            description=description,
            subjects=[str(subject) for subject in subjects],
            rating=None,
            rating_count=None,
            external_id=str(item.get("DOI") or ""),
            payload={
                "doi": item.get("DOI"),
                "publisher": publisher,
                "year": year,
                "url": item.get("URL"),
                "type": item.get("type"),
                "isbn_raw": item.get("ISBN"),
                "title_raw": item.get("title"),
                "editor_count": len(editors),
            },
        )
