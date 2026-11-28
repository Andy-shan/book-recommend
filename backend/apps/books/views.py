"""图书接口：列表（分页/搜索/过滤）、详情（Redis 缓存）、热门榜。

统一前缀由 ``config/urls.py`` 挂载为 ``/api/``，因此实际路径为：

- ``GET /api/books/``
- ``GET /api/books/{id}/``
- ``GET /api/books/hot/?limit=10``
- ``GET /api/categories/`` / ``GET /api/tags/``
"""

from __future__ import annotations

import copy
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db.models import Count, QuerySet
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.books.filters import BookFilter
from apps.books.models import Book, Category, Tag
from apps.books.serializers import (
    BookDetailSerializer,
    BookListSerializer,
    CategorySerializer,
    TagSerializer,
)
from apps.recommend.constants import REC_MAX_LIMIT, REC_DEFAULT_LIMIT
from config.cache_keys import book_detail_key
from config.pagination import StandardPagination


class BookViewSet(viewsets.ReadOnlyModelViewSet):
    """图书只读接口（写操作走 Django Admin，避免公网误改数据）。"""

    permission_classes = [AllowAny]
    pagination_class = StandardPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = BookFilter
    search_fields = ["title", "author", "description"]
    ordering_fields = ["created_at", "avg_rating", "rating_count", "title"]
    ordering = ["-created_at"]

    def get_queryset(self) -> QuerySet[Book]:
        """统一预取关联，避免列表 N+1。"""
        return Book.objects.select_related("category").prefetch_related("tags")

    def get_serializer_class(self):
        if self.action == "retrieve":
            return BookDetailSerializer
        return BookListSerializer

    # ---------------------------------------------------------------- 详情（带缓存）
    def retrieve(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """详情：先查 ``book:detail:{id}``，未命中则查库并回填，再叠加用户态字段。"""
        book: Book = self.get_object()
        cache_key = book_detail_key(book.pk)
        payload: dict[str, Any] | None = cache.get(cache_key)

        if payload is None:
            # 缓存公共部分：request 传 None，用户相关字段序列化为 None / False
            payload = dict(BookDetailSerializer(book, context={"request": None}).data)
            cache.set(cache_key, payload, timeout=getattr(settings, "BOOK_DETAIL_CACHE_TTL", 3600))

        data = copy.deepcopy(payload)
        data.update(self._user_state(book, request))
        return Response(data)

    @staticmethod
    def _user_state(book: Book, request: Request) -> dict[str, Any]:
        """计算"当前用户对这个书"的状态（评分/收藏），不写入缓存。"""
        user = getattr(request, "user", None)
        if user is None or not getattr(user, "is_authenticated", False):
            return {"my_rating": None, "is_favorite": False}
        return {
            "my_rating": book.ratings.filter(user=user).values_list("score", flat=True).first(),
            "is_favorite": book.favorited_by.filter(user=user).exists(),
        }

    # ---------------------------------------------------------------- 热门榜
    @action(detail=False, methods=["get"], url_path="hot")
    def hot(self, request: Request) -> Response:
        """热门榜（贝叶斯平均加权），结果由 ``book:hot`` 缓存 30 分钟。"""
        raw_limit = request.query_params.get("limit", REC_DEFAULT_LIMIT)
        limit = max(1, min(int(raw_limit), REC_MAX_LIMIT)) if str(raw_limit).isdigit() else REC_DEFAULT_LIMIT

        # 延迟导入：recommend 服务依赖 books 的模型，放在模块顶部会形成循环
        from apps.recommend.services.hot import get_hot_books

        results = [
            {
                **BookListSerializer(item.book, context={"request": None}).data,
                "hot_score": round(item.score, 4),
                "reason": item.reason,
            }
            for item in get_hot_books(limit=limit)
        ]
        return Response({"count": len(results), "results": results})


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """分类列表（带图书数量），供前端筛选器使用。"""

    permission_classes = [AllowAny]
    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[Category]:
        return Category.objects.annotate(book_count=Count("books")).order_by("id")


class TagViewSet(viewsets.ReadOnlyModelViewSet):
    """标签列表（热门标签优先）。"""

    permission_classes = [AllowAny]
    serializer_class = TagSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[Tag]:
        return Tag.objects.annotate(book_count=Count("books")).order_by("-book_count", "id")
