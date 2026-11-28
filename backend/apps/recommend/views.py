"""推荐接口。

``GET /api/recommend/?limit=10``

- 需要登录（个性化推荐依赖当前用户）；
- 先查 Redis ``rec:user:{user_id}``，命中直接返回（``cached=true``）；
- 未命中则实时计算（ItemCF，冷启动回落热门榜），回填缓存（TTL 24h）；
- 每条结果带 ``reason``（为什么推荐）与 ``source``（itemcf / hot）。
"""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.recommend.constants import REC_DEFAULT_LIMIT, REC_MAX_LIMIT
from apps.recommend.serializers import RecommendItemSerializer
from apps.recommend.services import get_recommendations_for_user


class RecommendView(generics.GenericAPIView):
    """个性化推荐接口。"""

    permission_classes = [IsAuthenticated]
    serializer_class = RecommendItemSerializer

    @extend_schema(
        summary="获取个性化推荐",
        parameters=[
            OpenApiParameter(
                name="limit",
                type=int,
                location=OpenApiParameter.QUERY,
                required=False,
                description=f"返回条数，默认 {REC_DEFAULT_LIMIT}，上限 {REC_MAX_LIMIT}",
            )
        ],
        responses=RecommendItemSerializer(many=True),
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """返回推荐列表，附带策略与缓存标记。"""
        raw_limit = request.query_params.get("limit", REC_DEFAULT_LIMIT)
        limit = (
            max(1, min(int(raw_limit), REC_MAX_LIMIT))
            if str(raw_limit).isdigit()
            else REC_DEFAULT_LIMIT
        )

        result = get_recommendations_for_user(request.user.pk, limit=limit)
        data = self.get_serializer(result.items, many=True).data
        return Response(
            {
                "count": len(data),
                "results": data,
                "strategy": result.strategy,
                "cached": result.cached,
            }
        )
