"""图书筛选：分类、标签、最低评分（配合 DRF 的 SearchFilter/OrderingFilter）。"""

from __future__ import annotations

import django_filters

from apps.books.models import Book


class BookFilter(django_filters.FilterSet):
    """支持 ``?category=<id>&tag=<id>&min_rating=<float>``。

    关键字搜索与排序交给 DRF 的 ``SearchFilter`` / ``OrderingFilter``：

    - ``?search=算法``：匹配书名、作者、简介
    - ``?ordering=-avg_rating`` / ``-rating_count`` / ``-created_at`` / ``title``
    """

    category = django_filters.NumberFilter(field_name="category_id", help_text="分类 ID")
    tag = django_filters.NumberFilter(method="filter_tag", help_text="标签 ID")
    min_rating = django_filters.NumberFilter(
        field_name="avg_rating",
        lookup_expr="gte",
        help_text="最低平均分，如 4.0",
    )

    class Meta:
        model = Book
        fields = ("category", "tag", "min_rating")

    def filter_tag(self, queryset, name: str, value: int):
        """按标签过滤（标签是 M2M，直接 join 查询）。"""
        return queryset.filter(tags__id=value)
