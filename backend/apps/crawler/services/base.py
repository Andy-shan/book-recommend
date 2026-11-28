"""采集来源抽象层。

所有来源（Crossref / OpenAlex / CSV）都产出统一的 :class:`RawBookItem`，
下游清洗与入库只认这一个结构，新增数据源不需要改清洗/入库代码。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Iterator


class CrawlerError(RuntimeError):
    """采集阶段的统一异常（网络、robots 拒绝、数据格式错误等）。"""


@dataclass(slots=True)
class RawBookItem:
    """一条原始图书记录（已做最小字段抽取，未清洗）。"""

    title: str
    author: str = ""
    isbn: str = ""
    cover_url: str = ""
    description: str = ""
    subjects: list[str] = field(default_factory=list)
    rating: float | None = None
    rating_count: int | None = None
    external_id: str = ""
    payload: dict[str, Any] = field(default_factory=dict)


class BaseSource(ABC):
    """采集来源基类。

    子类只需实现 :meth:`fetch`，按分页产出 ``RawBookItem``。
    """

    name: str = "base"
    display_name: str = "未知来源"

    @abstractmethod
    def fetch(self, *, query: str, limit: int, offset: int = 0) -> Iterator[RawBookItem]:
        """按查询词抓取一页数据。

        :param query: 查询词（CSV 来源里是文件路径）
        :param limit: 本次最多返回多少条
        :param offset: 起始偏移（用于分页循环）
        """
