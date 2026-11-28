"""图书域模型：分类、标签、图书。

设计要点：

1. ``Book`` 上冗余了 ``rating_count / rating_sum / avg_rating`` 三个汇总字段，
   由评分信号（``apps.users.signals``）维护，避免列表/榜单每次都做 ``AVG()`` 聚合；
2. 汇总字段通过 ``QuerySet.update()`` 写回，不会触发 ``post_save`` 递归；
3. 热门分采用贝叶斯平均，见 :meth:`Book.hot_score`。
"""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from django.db import models
from django.db.models import Avg, Count, Sum
from django.utils.text import slugify

from apps.recommend.constants import HOT_MIN_VOTES


class Category(models.Model):
    """图书分类（一对一挂载在 Book 上，管理端可增删）。"""

    name = models.CharField("分类名", max_length=50, unique=True)
    slug = models.SlugField("标识", max_length=60, unique=True, allow_unicode=True, blank=True)
    description = models.CharField("描述", max_length=200, blank=True, default="")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "books_category"
        verbose_name = "图书分类"
        verbose_name_plural = "图书分类"
        ordering = ["id"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args: Any, **kwargs: Any) -> None:
        """保存前自动补 slug（中文名用 unicode slug，避免生成空串）。"""
        if not self.slug:
            self.slug = (slugify(self.name, allow_unicode=True) or f"category-{uuid4().hex[:8]}")[:60]
        super().save(*args, **kwargs)


class Tag(models.Model):
    """图书标签（多对多，一本书可挂多个标签）。"""

    name = models.CharField("标签名", max_length=30, unique=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "books_tag"
        verbose_name = "图书标签"
        verbose_name_plural = "图书标签"
        ordering = ["id"]

    def __str__(self) -> str:
        return self.name


class Book(models.Model):
    """图书。

    ``rating_count`` / ``rating_sum`` / ``avg_rating`` 是评分明细的冗余汇总，
    只在评分变化时更新；``avg_rating`` 同时是列表默认排序字段之一。
    """

    title = models.CharField("书名", max_length=200, db_index=True)
    author = models.CharField("作者", max_length=120, db_index=True)
    isbn = models.CharField("ISBN", max_length=20, unique=True, null=True, blank=True)
    cover_url = models.URLField("封面地址", max_length=500, blank=True, default="")
    description = models.TextField("简介", blank=True, default="")

    category = models.ForeignKey(
        Category,
        verbose_name="分类",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="books",
    )
    tags = models.ManyToManyField(Tag, verbose_name="标签", blank=True, related_name="books")

    rating_count = models.PositiveIntegerField("评分人数", default=0)
    rating_sum = models.PositiveIntegerField("评分总分", default=0)
    avg_rating = models.FloatField("平均评分", default=0.0)

    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "books_book"
        verbose_name = "图书"
        verbose_name_plural = "图书"
        ordering = ["-created_at"]
        indexes = [
            # 分类页按评分排序
            models.Index(fields=["category", "-avg_rating"], name="idx_book_cat_avg"),
            # 热门榜排序
            models.Index(fields=["-avg_rating", "-rating_count"], name="idx_book_hot"),
        ]

    def __str__(self) -> str:
        return f"{self.title}（{self.author}）"

    # ------------------------------------------------------------------ 评分汇总
    def refresh_rating_summary(self) -> None:
        """按评分明细重算 ``rating_count / rating_sum / avg_rating``。

        使用 ``QuerySet.update()`` 写回，不触发 ``post_save``，
        因此不会与评分信号形成递归。
        """
        agg = self.ratings.aggregate(cnt=Count("id"), total=Sum("score"), avg=Avg("score"))
        count = int(agg["cnt"] or 0)
        total = int(agg["total"] or 0)
        avg = round(float(agg["avg"] or 0.0), 2)
        Book.objects.filter(pk=self.pk).update(
            rating_count=count,
            rating_sum=total,
            avg_rating=avg,
        )
        # 同步内存中的实例属性，调用方可直接读
        self.rating_count = count
        self.rating_sum = total
        self.avg_rating = avg

    # ------------------------------------------------------------------ 热门分
    @classmethod
    def global_rating_stats(cls) -> tuple[float, int]:
        """返回全站 (平均分 C, 评分总人数)，用于贝叶斯平均。"""
        agg = cls.objects.aggregate(cnt=Sum("rating_count"), total=Sum("rating_sum"))
        count = int(agg["cnt"] or 0)
        total = int(agg["total"] or 0)
        return (round(total / count, 4) if count else 0.0, count)

    def hot_score(self, min_votes: int = HOT_MIN_VOTES, global_avg: float | None = None) -> float:
        """热门分：评分人数 + 平均分加权（贝叶斯平均，抗刷分）。

        .. math::

            score = \\frac{v}{v+m} \\bar{R} + \\frac{m}{v+m} \\bar{C}

        其中 ``v`` 评分人数、``\\bar{R}`` 本书平均分、``m`` 最小人数阈值、
        ``\\bar{C}`` 全站平均分。评分人数为 0 时结果回落到全站均值，
        只有 1 个 5 星的新书也不会直接登顶。

        :param min_votes: 最小人数阈值 m
        :param global_avg: 全站平均分 C；批量计算榜单时传入可避免每本书各查一次
        """
        if global_avg is None:
            global_avg, _ = Book.global_rating_stats()
        votes = self.rating_count
        avg = self.avg_rating
        m = max(int(min_votes), 1)
        return round((votes / (votes + m)) * avg + (m / (votes + m)) * global_avg, 4)

    # ------------------------------------------------------------------ 展示辅助
    @property
    def tag_names(self) -> list[str]:
        """当前标签名列表（需配合 ``prefetch_related("tags")`` 使用）。"""
        return [tag.name for tag in self.tags.all()]
