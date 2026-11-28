"""图书域后台管理：图书、分类、标签。"""

from __future__ import annotations

from typing import Any

from django.contrib import admin

from apps.books.models import Book, Category, Tag


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "book_count", "created_at")
    search_fields = ("name",)
    readonly_fields = ("created_at",)

    @admin.display(description="图书数")
    def book_count(self, obj: Category) -> int:
        return obj.books.count()


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "created_at")
    search_fields = ("name",)
    readonly_fields = ("created_at",)


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    """图书维护入口：评分汇总字段只读，由评分信号自动维护。"""

    list_display = ("id", "title", "author", "category", "avg_rating", "rating_count", "created_at")
    list_filter = ("category", "tags")
    search_fields = ("title", "author", "isbn")
    filter_horizontal = ("tags",)
    list_per_page = 20
    readonly_fields = ("rating_count", "rating_sum", "avg_rating", "created_at", "updated_at")
    fieldsets = (
        ("基本信息", {"fields": ("title", "author", "isbn", "cover_url")}),
        ("归类", {"fields": ("category", "tags")}),
        ("内容", {"fields": ("description",)}),
        ("评分汇总（自动维护）", {"fields": ("rating_count", "rating_sum", "avg_rating")}),
        ("时间", {"fields": ("created_at", "updated_at")}),
    )

    def get_queryset(self, request: Any):
        return super().get_queryset(request).select_related("category").prefetch_related("tags")
