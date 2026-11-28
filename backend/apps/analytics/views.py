"""分析接口（公开只读）。

数据都在服务端聚合，不含任何用户隐私字段（不做「某用户评了什么」这类明细下发）。
"""

from __future__ import annotations

from typing import Any, Callable

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .services.cache import cached_dashboard
from .services.mining import build_dashboard, similar_pairs, tag_cooccurrence

DEFAULT_TAG_LIMIT = 12
DEFAULT_PAIR_LIMIT = 10


def _dashboard() -> dict[str, Any]:
    """整份聚合结果（带缓存）。"""
    return cached_dashboard(build_dashboard)


def _slice(section: str) -> Callable[[], dict[str, Any]]:
    """复用 dashboard 缓存，取其中一个区块。"""

    def producer() -> dict[str, Any]:
        return _dashboard()[section]

    return producer


class DashboardView(APIView):
    """一次返回全部面板数据，前端只需一个请求。"""

    permission_classes = [AllowAny]

    @extend_schema(summary="数据洞察聚合（全部面板）", responses=OpenApiTypes.OBJECT, tags=["analytics"])
    def get(self, request: Request) -> Response:
        return Response(_dashboard())


class OverviewView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="总览指标（规模 / 均值 / 稀疏度）", responses=OpenApiTypes.OBJECT, tags=["analytics"])
    def get(self, request: Request) -> Response:
        return Response(_slice("overview")())


class RatingDistributionView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="评分分布（1-5 星）", responses=OpenApiTypes.OBJECT, tags=["analytics"])
    def get(self, request: Request) -> Response:
        return Response(_slice("rating_distribution")())


class CategoryDistributionView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="分类分布（图书数 / 评分数 / 均分）", responses=OpenApiTypes.OBJECT, tags=["analytics"])
    def get(self, request: Request) -> Response:
        return Response(_slice("category_distribution")())


class TagCooccurrenceView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        summary="标签共现矩阵（热力图）",
        parameters=[OpenApiParameter("limit", int, OpenApiParameter.QUERY, description="取前 N 个高频标签，默认 12")],
        responses=OpenApiTypes.OBJECT,
        tags=["analytics"],
    )
    def get(self, request: Request) -> Response:
        limit = _int_param(request, "limit", DEFAULT_TAG_LIMIT, maximum=30)
        return Response(
            cached_dashboard(lambda: tag_cooccurrence(limit=limit), name=f"tags:{limit}")
        )


class UserSegmentsView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="用户分层（按评分条数）", responses=OpenApiTypes.OBJECT, tags=["analytics"])
    def get(self, request: Request) -> Response:
        return Response(_slice("user_segments")())


class SimilarPairsView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        summary="ItemCF 高相似书对",
        parameters=[OpenApiParameter("limit", int, OpenApiParameter.QUERY, description="返回条数，默认 10")],
        responses=OpenApiTypes.OBJECT,
        tags=["analytics"],
    )
    def get(self, request: Request) -> Response:
        limit = _int_param(request, "limit", DEFAULT_PAIR_LIMIT, maximum=30)
        return Response(cached_dashboard(lambda: similar_pairs(limit=limit), name=f"pairs:{limit}"))


class TopBooksView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="高分口碑榜（至少 3 人评分）", responses=OpenApiTypes.OBJECT, tags=["analytics"])
    def get(self, request: Request) -> Response:
        return Response(_slice("top_books")())


def _int_param(request: Request, name: str, default: int, *, minimum: int = 1, maximum: int = 50) -> int:
    """读取并夹紧整数查询参数，避免非法值把聚合函数打穿。"""
    raw = request.query_params.get(name)
    try:
        value = int(raw) if raw is not None else default
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))
