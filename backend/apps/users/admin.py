"""用户域后台管理：用户、评分、评论、收藏。"""

from __future__ import annotations

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from apps.users.models import Comment, Favorite, Rating, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """在 Django 原生用户后台上追加昵称/头像/简介。"""

    list_display = ("id", "username", "nickname", "email", "is_staff", "date_joined")
    list_filter = ("is_staff", "is_superuser", "is_active")
    search_fields = ("username", "nickname", "email")
    ordering = ("-date_joined",)
    fieldsets = BaseUserAdmin.fieldsets + (
        ("扩展资料", {"fields": ("nickname", "avatar", "bio")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("扩展资料", {"fields": ("nickname", "avatar", "bio")}),
    )


@admin.register(Rating)
class RatingAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "book", "score", "created_at", "updated_at")
    list_filter = ("score",)
    search_fields = ("user__username", "book__title")
    autocomplete_fields = ("user", "book")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "book", "short_content", "created_at")
    search_fields = ("user__username", "book__title", "content")
    autocomplete_fields = ("user", "book")
    readonly_fields = ("created_at",)

    @admin.display(description="内容")
    def short_content(self, obj: Comment) -> str:
        return obj.content[:30]


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "book", "created_at")
    search_fields = ("user__username", "book__title")
    autocomplete_fields = ("user", "book")
    readonly_fields = ("created_at",)
