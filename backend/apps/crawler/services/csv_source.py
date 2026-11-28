"""CSV 导入源：把「已有的合法数据」接入同一条清洗链路。

用途：

- 学校 / 图书馆导出的书目表；
- 你自己合法获得并导出的书单（例如个人阅读记录的导出文件）；
- 纯离线演示（``backend/scripts/sample_books.csv``）。

**不做的事情**：不解析任何站点需要绕过反爬才能拿到的页面，也不内置任何
「豆瓣 HTML 解析器」——需要豆瓣数据请走官方授权渠道或使用公开数据集后导出为 CSV。
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Iterator

from django.conf import settings

from .base import BaseSource, RawBookItem

_TAG_SPLIT_RE = re.compile(r"[;|、]")


class CsvSource(BaseSource):
    """按行读取 CSV，字段缺失一律容忍（清洗阶段再判定有效性）。"""

    name = "csv"
    display_name = "CSV 导入"

    def fetch(self, *, query: str, limit: int, offset: int = 0) -> Iterator[RawBookItem]:
        """``query`` 在这里是 CSV 路径（相对路径按 ``backend/`` 解析）。"""
        path = Path(query)
        if not path.is_absolute():
            path = Path(settings.BASE_DIR) / path
        if not path.exists():
            raise FileNotFoundError(f"CSV 文件不存在：{path}")

        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            for index, row in enumerate(reader):
                if index < offset:
                    continue
                if index >= offset + limit:
                    break
                yield self._to_item(row, index, path.name)

    def _to_item(self, row: dict[str, str], index: int, filename: str) -> RawBookItem:
        """CSV 行 → 统一原始结构。"""
        tags = [
            tag.strip()
            for tag in _TAG_SPLIT_RE.split(row.get("tags") or "")
            if tag.strip()
        ]
        category = (row.get("category") or "").strip()
        subjects = ([category] if category else []) + tags

        rating_raw = (row.get("rating") or "").strip()
        count_raw = (row.get("rating_count") or "").strip()

        return RawBookItem(
            title=(row.get("title") or "").strip(),
            author=(row.get("author") or "").strip(),
            isbn=(row.get("isbn") or "").strip(),
            cover_url=(row.get("cover_url") or "").strip(),
            description=(row.get("description") or "").strip(),
            subjects=subjects,
            rating=float(rating_raw) if rating_raw else None,
            rating_count=int(count_raw) if count_raw.isdigit() else None,
            external_id=(row.get("external_id") or f"csv:{filename}:{index + 2}").strip(),
            payload={"row": dict(row), "row_number": index + 2},
        )
