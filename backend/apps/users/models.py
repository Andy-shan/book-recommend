"""用户域模型：自定义用户、评分、评论、收藏。

注意：``User`` 必须在首次 ``migrate`` 之前确定（``AUTH_USER_MODEL`` 指向它），
中途替换会带来巨大的迁移成本。
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class User(AbstractUser):
    """系统用户。

    在 ``AbstractUser`` 之上扩展三个展示字段，登录/鉴权仍沿用 Django 原生能力。
    """

    nickname = models.CharField("昵称", max_length=50, blank=True, default="")
    avatar = models.URLField("头像地址", max_length=500, blank=True, default="")
    bio = models.CharField("个人简介", max_length=200, blank=True, default="")
    # 注册时间直接用 AbstractUser 自带的 date_joined，不再重复建字段

    class Meta:
        db_table = "users_user"
        verbose_name = "用户"
        verbose_name_plural = "用户"

    def __str__(self) -> str:
        return self.username

    @property
    def display_name(self) -> str:
        """展示名：昵称优先，缺省用用户名。"""
        return self.nickname or self.username


class Rating(models.Model):
    """用户对图书的评分（1-5 星），``(user, book)`` 唯一。

    评分变化会通过信号回调 ``Book.refresh_rating_summary()`` 并失效相关缓存。
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="用户",
        on_delete=models.CASCADE,
        related_name="ratings",
    )
    book = models.ForeignKey(
        "books.Book",
        verbose_name="图书",
        on_delete=models.CASCADE,
        related_name="ratings",
    )
    score = models.PositiveSmallIntegerField(
        "评分",
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "users_rating"
        verbose_name = "评分"
        verbose_name_plural = "评分"
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "book"], name="uniq_rating_user_book"),
        ]
        indexes = [
            # 协同过滤需要按 book 维度取整列评分
            models.Index(fields=["book", "user"], name="idx_rating_book_user"),
        ]

    def __str__(self) -> str:
        return f"{self.user_id}-{self.book_id}:{self.score}"


class Comment(models.Model):
    """图书评论（纯文本，MVP 不做层级回复）。"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="用户",
        on_delete=models.CASCADE,
        related_name="comments",
    )
    book = models.ForeignKey(
        "books.Book",
        verbose_name="图书",
        on_delete=models.CASCADE,
        related_name="comments",
    )
    content = models.CharField("内容", max_length=500)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "users_comment"
        verbose_name = "评论"
        verbose_name_plural = "评论"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.user_id}@{self.book_id}: {self.content[:20]}"


class Favorite(models.Model):
    """收藏关系，``(user, book)`` 唯一。"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="用户",
        on_delete=models.CASCADE,
        related_name="favorites",
    )
    book = models.ForeignKey(
        "books.Book",
        verbose_name="图书",
        on_delete=models.CASCADE,
        related_name="favorited_by",
    )
    created_at = models.DateTimeField("收藏时间", auto_now_add=True)

    class Meta:
        db_table = "users_favorite"
        verbose_name = "收藏"
        verbose_name_plural = "收藏"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "book"], name="uniq_favorite_user_book"),
        ]

    def __str__(self) -> str:
        return f"{self.user_id}★{self.book_id}"


def get_display_name(user: Any) -> str:
    """工具函数：安全取用户展示名（兼容匿名/已删除用户）。"""
    if user is None:
        return "匿名用户"
    return getattr(user, "display_name", None) or getattr(user, "username", "匿名用户")
