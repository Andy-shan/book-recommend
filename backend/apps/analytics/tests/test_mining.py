"""数据挖掘测试：纯计算 + 连库聚合。"""

from __future__ import annotations

import numpy as np
import pytest
from django.contrib.auth import get_user_model

from apps.analytics.services.mining import (
    category_distribution,
    overview,
    rating_distribution,
    tag_cooccurrence,
    top_similar_pairs,
    user_segments,
)
from apps.books.models import Book, Category, Tag
from apps.users.models import Rating

User = get_user_model()
pytestmark = pytest.mark.django_db


def _book(title: str, *, category: Category | None = None, tags: list[Tag] | None = None) -> Book:
    book = Book.objects.create(title=title, author="测试作者", category=category)
    if tags:
        book.tags.set(tags)
    return book


# ---------------------------------------------------------------- 纯计算
def test_top_similar_pairs_orders_by_similarity() -> None:
    """前两列完全相同 → 相似度 1.0，且结果按相似度降序。"""
    matrix = np.array(
        [
            [5.0, 5.0, 1.0],
            [4.0, 4.0, 0.0],
            [0.0, 0.0, 3.0],
        ]
    )
    pairs = top_similar_pairs(matrix, [10, 11, 12], limit=3, min_common=2)

    assert pairs[0][:2] == (10, 11)
    assert pairs[0][2] == 1.0
    assert pairs[0][3] == 2                      # 两本书都被 2 个用户评过分
    assert [pair[2] for pair in pairs] == sorted((pair[2] for pair in pairs), reverse=True)


def test_top_similar_pairs_filters_single_common_user() -> None:
    """只被同一个用户评过的两本书相似度恒为 1.0，属噪声，默认阈值 3 会过滤掉。"""
    matrix = np.array([[5.0, 4.0], [0.0, 0.0]])
    assert top_similar_pairs(matrix, [1, 2], limit=5) == []
    assert top_similar_pairs(matrix, [1, 2], limit=5, min_common=1)[0][2] == 1.0


def test_top_similar_pairs_empty_matrix() -> None:
    assert top_similar_pairs(np.zeros((0, 0)), [], limit=5) == []


# ---------------------------------------------------------------- 连库聚合
def test_overview_density_and_counts() -> None:
    user_a = User.objects.create_user(username="u_a", password="pwd123456")
    user_b = User.objects.create_user(username="u_b", password="pwd123456")
    book_x = _book("书 X")
    book_y = _book("书 Y")
    Rating.objects.create(user=user_a, book=book_x, score=5)
    Rating.objects.create(user=user_b, book=book_x, score=3)
    Rating.objects.create(user=user_a, book=book_y, score=4)

    data = overview()

    assert data["books"] == 2
    assert data["users"] == 2
    assert data["ratings"] == 3
    assert data["rated_users"] == 2
    assert data["density_percent"] == 75.0       # 3 / (2 × 2)
    assert data["avg_score"] == 4.0


def test_rating_distribution_buckets() -> None:
    book = _book("书 R")
    for index, score in enumerate((5, 5, 3)):
        user = User.objects.create_user(username=f"dist_user_{index}", password="pwd123456")
        Rating.objects.create(user=user, book=book, score=score)

    data = rating_distribution()

    assert data["total"] == 3
    assert len(data["buckets"]) == 5
    assert {bucket["score"]: bucket["count"] for bucket in data["buckets"]} == {1: 0, 2: 0, 3: 1, 4: 0, 5: 2}
    assert sum(bucket["ratio"] for bucket in data["buckets"]) == pytest.approx(100.0, abs=0.01)


def test_category_distribution_weighted_avg() -> None:
    computer = Category.objects.create(name="计算机")
    book_a = _book("A", category=computer)
    book_b = _book("B", category=computer)
    Book.objects.filter(pk=book_a.pk).update(rating_count=2, rating_sum=10, avg_rating=5.0)
    Book.objects.filter(pk=book_b.pk).update(rating_count=1, rating_sum=3, avg_rating=3.0)

    data = category_distribution()
    row = next(item for item in data["items"] if item["name"] == "计算机")

    assert row["book_count"] == 2
    assert row["rating_count"] == 3
    assert row["avg_rating"] == 4.33             # 13 / 3


def test_tag_cooccurrence_symmetric() -> None:
    tag_a = Tag.objects.create(name="算法")
    tag_b = Tag.objects.create(name="教材")
    tag_c = Tag.objects.create(name="经典")
    _book("书 1", tags=[tag_a, tag_b])
    _book("书 2", tags=[tag_a, tag_b, tag_c])
    _book("书 3", tags=[tag_c])

    data = tag_cooccurrence(limit=3)
    labels = data["labels"]
    matrix = data["matrix"]

    assert set(labels) == {"算法", "教材", "经典"}
    assert all(matrix[i][j] == matrix[j][i] for i in range(len(labels)) for j in range(len(labels)))
    index = {name: position for position, name in enumerate(labels)}
    assert matrix[index["算法"]][index["教材"]] == 2
    assert matrix[index["经典"]][index["经典"]] == 2


def test_user_segments_cover_all_users() -> None:
    active = User.objects.create_user(username="u_active", password="pwd123456")
    light = User.objects.create_user(username="u_light", password="pwd123456")
    User.objects.create_user(username="u_cold", password="pwd123456")
    book = _book("分层之书")

    for index in range(8):
        extra = _book(f"分层之书 {index}")
        Rating.objects.create(user=active, book=extra, score=5)
    Rating.objects.create(user=light, book=book, score=4)

    data = user_segments()
    counts = {segment["name"]: segment["count"] for segment in data["segments"]}

    assert data["total"] == 3
    assert counts["冷启动（0 条评分）"] == 1
    assert counts["轻度（1-5 条）"] == 1
    assert counts["活跃（6-20 条）"] == 1
    assert counts["重度（>20 条）"] == 0
    assert sum(counts.values()) == 3
