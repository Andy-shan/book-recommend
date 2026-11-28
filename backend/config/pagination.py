"""全局分页契约：``?page=&page_size=`` → ``{count, results}``。"""

from __future__ import annotations

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    """标准分页器。

    - 默认每页 10 条；
    - 前端可用 ``page_size`` 覆盖，上限 100（防止一次拉全表）；
    - 响应固定为 ``{"count": 总数, "results": [...]}``。
    """

    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100
    page_query_param = "page"

    def get_paginated_response(self, data: list) -> Response:  # type: ignore[override]
        return Response(
            {
                "count": self.page.paginator.count,
                "results": data,
                "page": self.page.number,
                "page_size": self.get_page_size(self.request),
                "total_pages": self.page.paginator.num_pages,
            }
        )
