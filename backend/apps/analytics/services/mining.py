"""数据挖掘服务：把库里的评分/图书/标签数据算成可视化用的聚合指标。

设计原则：

- **只读**：全部是查询 + numpy 计算，不写业务表；
- **纯计算与取数分离**：像 ``top_similar_pairs`` 这类核心算法函数接收矩阵即可单测，
  不依赖 ORM；
- **结果可缓存**：聚合结果由 ``services.cache`` 统一缓存，评分变化时按版本号失效。
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np
from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Sum
from django.utils import timezone

from apps.books.models import Book, Category, Tag
from apps.recommend.services.itemcf import build_rating_matrix, compute_item_similarity
from apps.users.models import Comment, Favorite, Rating

User = get_user_model()

# 用户分层阈值（按「评分条数」划分）
SEGMENT_LIGHT_MAX = 5
SEGMENT_ACTIVE_MAX = 20


# ---------------------------------------------------------------- 总览
def overview() -> dict[str, Any]:
    """总览指标：规模、评分均值、评分矩阵稀疏度。"""
    book_count = Book.objects.count()
    user_count = User.objects.filter(is_staff=False).count()
    rating_count = Rating.objects.count()
    comment_count = Comment.objects.count()
    favorite_count = Favorite.objects.count()

    avg_score = Rating.objects.aggregate(avg=Avg("score"))["avg"] or 0.0
    rated_user_count = Rating.objects.values("user_id").distinct().count()

    # 稀疏度：已评分格子 / 全部格子（用户 × 图书）
    total_cells = max(user_count * book_count, 1)
    density = round(rating_count / total_cells * 100, 2)

    top_category = (
        Category.objects.annotate(book_count=Count("books"))
        .order_by("-book_count", "name")
        .values_list("name", flat=True)
        .first()
        or "—"
    )

    return {
        "books": book_count,
        "users": user_count,
        "rated_users": rated_user_count,
        "ratings": rating_count,
        "comments": comment_count,
        "favorites": favorite_count,
        "avg_score": round(float(avg_score), 2),
        "density_percent": density,
        "top_category": top_category,
    }


# ---------------------------------------------------------------- 评分分布
def rating_distribution() -> dict[str, Any]:
    """1-5 星各多少条、占比多少。"""
    rows = Rating.objects.values("score").annotate(total=Count("id"))
    counts = {int(row["score"]): int(row["total"]) for row in rows}
    total = sum(counts.values())
    buckets = [
        {
            "score": score,
            "count": counts.get(score, 0),
            "ratio": round(counts.get(score, 0) / total * 100, 2) if total else 0.0,
        }
        for score in range(1, 6)
    ]
    return {"total": total, "buckets": buckets}


# ---------------------------------------------------------------- 分类分布
def category_distribution() -> dict[str, Any]:
    """每个分类的图书数、被评分条数、加权平均分。"""
    rows = Category.objects.annotate(
        book_count=Count("books", distinct=True),
        rating_count=Sum("books__rating_count"),
        rating_sum=Sum("books__rating_sum"),
    ).order_by("-book_count", "name")

    items: list[dict[str, Any]] = []
    for row in rows:
        rating_count = int(row.rating_count or 0)
        rating_sum = int(row.rating_sum or 0)
        items.append(
            {
                "name": row.name,
                "book_count": int(row.book_count),
                "rating_count": rating_count,
                "avg_rating": round(rating_sum / rating_count, 2) if rating_count else 0.0,
            }
        )

    uncategorized = Book.objects.filter(category__isnull=True)
    if uncategorized.exists():
        agg = uncategorized.aggregate(cnt=Count("id"), votes=Sum("rating_count"), total=Sum("rating_sum"))
        votes = int(agg["votes"] or 0)
        items.append(
            {
                "name": "未分类",
                "book_count": int(agg["cnt"] or 0),
                "rating_count": votes,
                "avg_rating": round(int(agg["total"] or 0) / votes, 2) if votes else 0.0,
            }
        )

    return {"total": len(items), "items": items}


# ---------------------------------------------------------------- 标签共现
def tag_cooccurrence(limit: int = 12) -> dict[str, Any]:
    """出现最多的 ``limit`` 个标签之间的共现矩阵（用于热力图）。"""
    tags = list(Tag.objects.annotate(book_count=Count("books")).order_by("-book_count", "name")[:limit])
    labels = [tag.name for tag in tags]
    book_sets = {tag.name: set(tag.books.values_list("id", flat=True)) for tag in tags}

    matrix: list[list[int]] = []
    for left in labels:
        row: list[int] = []
        for right in labels:
            row.append(len(book_sets[left] & book_sets[right]))
        matrix.append(row)

    pairs: list[dict[str, Any]] = []
    for i, left in enumerate(labels):
        for j in range(i + 1, len(labels)):
            count = matrix[i][j]
            if count:
                pairs.append({"a": left, "b": labels[j], "count": count})
    pairs.sort(key=lambda item: (-item["count"], item["a"]))

    return {"labels": labels, "matrix": matrix, "top_pairs": pairs[:8]}


# ---------------------------------------------------------------- 用户分层
def user_segments() -> dict[str, Any]:
    """按评分条数把用户分成冷启动 / 轻度 / 活跃 / 重度四层。"""
    rows = list(
        Rating.objects.values("user_id").annotate(total=Count("id")).values_list("total", flat=True)
    )
    rated_users = len(rows)                       # 有评分的用户数
    counts = Counter(int(total) for total in rows)  # 「评分数 → 有多少人」

    user_count = User.objects.filter(is_staff=False).count()
    zero = max(user_count - rated_users, 0)
    light = sum(people for score_count, people in counts.items() if 1 <= score_count <= SEGMENT_LIGHT_MAX)
    active = sum(people for score_count, people in counts.items() if SEGMENT_LIGHT_MAX < score_count <= SEGMENT_ACTIVE_MAX)
    heavy = sum(people for score_count, people in counts.items() if score_count > SEGMENT_ACTIVE_MAX)

    segments = [
        {"name": "冷启动（0 条评分）", "count": zero},
        {"name": f"轻度（1-{SEGMENT_LIGHT_MAX} 条）", "count": light},
        {"name": f"活跃（{SEGMENT_LIGHT_MAX + 1}-{SEGMENT_ACTIVE_MAX} 条）", "count": active},
        {"name": f"重度（>{SEGMENT_ACTIVE_MAX} 条）", "count": heavy},
    ]
    total = max(sum(segment["count"] for segment in segments), 1)
    for segment in segments:
        segment["ratio"] = round(segment["count"] / total * 100, 2)

    return {"total": total, "segments": segments}


# ---------------------------------------------------------------- 相似书对（纯计算）
MIN_COMMON_USERS = 3


def top_similar_pairs(
    matrix: np.ndarray,
    book_ids: list[int],
    limit: int = 10,
    min_common: int = MIN_COMMON_USERS,
) -> list[tuple[int, int, float, int]]:
    """从评分矩阵里取出相似度最高的书对。

    :param min_common: 共同评分用户下限。只被 1 个人都打过高分的书对相似度恒为 1.0，
        没有参考价值，因此默认要求至少 3 个共同评分用户。
    :return: ``[(book_id_a, book_id_b, similarity, common_user_count), ...]``，按相似度降序
    """
    if matrix.size == 0 or len(book_ids) < 2:
        return []
    similarity = compute_item_similarity(matrix)

    candidates: list[tuple[int, int, float, int]] = []
    n_items = len(book_ids)
    for i in range(n_items):
        for j in range(i + 1, n_items):
            value = float(similarity[i, j])
            if value <= 0:
                continue
            common = int(np.count_nonzero((matrix[:, i] > 0) & (matrix[:, j] > 0)))
            if common < min_common:
                continue
            candidates.append((book_ids[i], book_ids[j], round(value, 4), common))

    candidates.sort(key=lambda item: (-item[2], item[0]))
    return candidates[:limit]


def similar_pairs(limit: int = 10) -> dict[str, Any]:
    """连库版相似书对，返回书名便于前端直接展示。"""
    triples = list(Rating.objects.values_list("user_id", "book_id", "score"))
    matrix, _user_ids, book_ids = build_rating_matrix(triples)
    pairs = top_similar_pairs(matrix, book_ids, limit=limit)

    involved: set[int] = set()
    for left, right, _, _ in pairs:
        involved.update((left, right))
    book_map = Book.objects.in_bulk(list(involved))

    items = []
    for left, right, similarity_value, common in pairs:
        left_book = book_map.get(left)
        right_book = book_map.get(right)
        if left_book is None or right_book is None:
            continue
        items.append(
            {
                "a_id": left,
                "b_id": right,
                "a_title": left_book.title,
                "b_title": right_book.title,
                "similarity": similarity_value,
                "common_users": common,
            }
        )
    return {"total": len(items), "items": items}


# ---------------------------------------------------------------- 高分榜
def top_books(limit: int = 8) -> dict[str, Any]:
    """高分图书（至少 3 人评分），用于「口碑榜」展示。"""
    queryset = (
        Book.objects.filter(rating_count__gte=3)
        .select_related("category")
        .order_by("-avg_rating", "-rating_count")[:limit]
    )
    items = [
        {
            "id": book.id,
            "title": book.title,
            "author": book.author,
            "category": book.category.name if book.category else "未分类",
            "avg_rating": round(float(book.avg_rating), 2),
            "rating_count": book.rating_count,
        }
        for book in queryset
    ]
    return {"total": len(items), "items": items}


# ---------------------------------------------------------------- 聚合入口
def build_dashboard(tag_limit: int = 12, pair_limit: int = 10) -> dict[str, Any]:
    """一次性算完全部面板所需数据（前端一次请求即可渲染所有图表）。"""
    return {
        "generated_at": timezone.localtime().strftime("%Y-%m-%d %H:%M:%S"),
        "overview": overview(),
        "rating_distribution": rating_distribution(),
        "category_distribution": category_distribution(),
        "tag_cooccurrence": tag_cooccurrence(limit=tag_limit),
        "user_segments": user_segments(),
        "similar_pairs": similar_pairs(limit=pair_limit),
        "top_books": top_books(),
    }
