"""图书域序列化器：分类、标签、图书（简介/列表/详情三套）。

详情序列化器里带了两个"随用户而变"的字段 ``my_rating`` / ``is_favorite``：

- 缓存写入时用 ``context={"request": None}`` 序列化公共部分，这两个字段为 ``None`` / ``False``；
- 读取缓存后再由视图按当前用户覆盖，避免为每个用户各存一份详情。
"""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.books.models import Book, Category, Tag


class CategorySerializer(serializers.ModelSerializer):
    """分类（带图书数量，列表页做筛选用）。"""

    book_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ("id", "name", "slug", "description", "book_count")

    def get_book_count(self, obj: Category) -> int:
        """优先读视图层 ``annotate(book_count=...)`` 的结果，缺省回落到计数查询。"""
        annotated = getattr(obj, "book_count", None)
        if isinstance(annotated, int):
            return annotated
        return obj.books.count()


class TagSerializer(serializers.ModelSerializer):
    """标签。"""

    class Meta:
        model = Tag
        fields = ("id", "name")


class BookBriefSerializer(serializers.ModelSerializer):
    """图书精简结构，用于评分/评论/收藏等嵌套展示。"""

    category = serializers.SerializerMethodField()

    class Meta:
        model = Book
        fields = ("id", "title", "author", "cover_url", "avg_rating", "category")

    def get_category(self, obj: Book) -> str | None:
        """分类以名称返回，前端直接展示，不必再查一次。"""
        return obj.category.name if obj.category_id else None


class BookListSerializer(BookBriefSerializer):
    """图书列表卡片：精简字段 + 标签 + 评分人数。"""

    tags = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")

    class Meta(BookBriefSerializer.Meta):
        fields = BookBriefSerializer.Meta.fields + ("rating_count", "tags", "created_at")


class BookDetailSerializer(BookListSerializer):
    """图书详情：含简介、评论（最近 20 条）与当前用户的评分/收藏状态。"""

    comments = serializers.SerializerMethodField()
    my_rating = serializers.SerializerMethodField()
    is_favorite = serializers.SerializerMethodField()

    class Meta(BookListSerializer.Meta):
        fields = BookListSerializer.Meta.fields + (
            "isbn",
            "description",
            "comments",
            "my_rating",
            "is_favorite",
            "updated_at",
        )

    def get_comments(self, obj: Book) -> list[dict[str, Any]]:
        """最近 20 条评论（按时间倒序），不翻页以降低详情页请求数。"""
        queryset = obj.comments.select_related("user").order_by("-created_at")[:20]
        return [
            {
                "id": comment.id,
                "content": comment.content,
                "created_at": comment.created_at,
                "user": {
                    "id": comment.user_id,
                    "username": getattr(comment.user, "username", ""),
                    "display_name": getattr(comment.user, "display_name", ""),
                },
            }
            for comment in queryset
        ]

    def _current_user(self) -> Any:
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is None or not getattr(user, "is_authenticated", False):
            return None
        return user

    def get_my_rating(self, obj: Book) -> int | None:
        """当前用户对该书的评分，未登录/未评分为 ``None``。"""
        user = self._current_user()
        if user is None:
            return None
        return obj.ratings.filter(user=user).values_list("score", flat=True).first()

    def get_is_favorite(self, obj: Book) -> bool:
        """当前用户是否已收藏。"""
        user = self._current_user()
        if user is None:
            return False
        return obj.favorited_by.filter(user=user).exists()
