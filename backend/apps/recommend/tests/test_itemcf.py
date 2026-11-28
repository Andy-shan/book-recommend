"""物品协同过滤（ItemCF）算法单元测试。

覆盖：

- 评分矩阵构造与索引映射
- 余弦相似度数值正确性、对称性、对角线置零
- 预测公式 = 相似度加权平均，已评分物品被屏蔽
- 冷启动用户（无评分）返回全零
- topN 取数与排除逻辑
- 连库版 ``recommend_for_user`` 的过滤与推荐理由
"""

from __future__ import annotations

import numpy as np
import pytest

from apps.books.models import Book
from apps.recommend.services.itemcf import (
    build_rating_matrix,
    compute_item_similarity,
    predict_for_user,
    recommend_for_user,
    top_n_indices,
)
from apps.users.models import Rating, User


class TestBuildRatingMatrix:
    """评分三元组 → 稠密矩阵。"""

    def test_shape_and_mapping(self) -> None:
        matrix, user_ids, book_ids = build_rating_matrix([(1, 10, 5), (1, 11, 4), (2, 10, 3)])
        assert matrix.shape == (2, 2)
        assert user_ids == [1, 2]
        assert book_ids == [10, 11]
        assert matrix[0, 0] == 5.0
        assert matrix[0, 1] == 4.0
        assert matrix[1, 0] == 3.0
        assert matrix[1, 1] == 0.0          # 未评分位置为 0（稀疏填充）

    def test_empty_input(self) -> None:
        matrix, user_ids, book_ids = build_rating_matrix([])
        assert matrix.shape == (0, 0)
        assert user_ids == []
        assert book_ids == []


class TestComputeItemSimilarity:
    """物品相似度矩阵。"""

    def test_cosine_values(self) -> None:
        matrix = np.array([[5.0, 4.0, 0.0], [5.0, 0.0, 3.0]])
        similarity = compute_item_similarity(matrix)

        assert similarity.shape == (3, 3)
        assert np.allclose(np.diag(similarity), 0.0), "自身相似度必须置 0"
        # cos(物品0, 物品1) = (5*4 + 5*0) / (|v0| * |v1|)
        assert similarity[0, 1] == pytest.approx(20.0 / (np.sqrt(50.0) * 4.0), rel=1e-6)
        # cos(物品0, 物品2) = (5*0 + 5*3) / (|v0| * |v2|)
        assert similarity[0, 2] == pytest.approx(15.0 / (np.sqrt(50.0) * 3.0), rel=1e-6)
        assert np.allclose(similarity, similarity.T), "相似度矩阵必须对称"

    def test_identical_items_are_fully_similar(self) -> None:
        matrix = np.array([[5.0, 5.0], [4.0, 4.0]])
        similarity = compute_item_similarity(matrix)
        assert similarity[0, 1] == pytest.approx(1.0, rel=1e-6)

    def test_unrated_item_similarity_is_zero(self) -> None:
        matrix = np.array([[5.0, 0.0], [4.0, 0.0]])
        similarity = compute_item_similarity(matrix)
        assert similarity[1, 0] == pytest.approx(0.0, abs=1e-9)


class TestPredictForUser:
    """预测打分。"""

    def test_weighted_average_and_mask_rated(self) -> None:
        matrix = np.array([[5.0, 4.0, 0.0], [5.0, 5.0, 5.0]])
        similarity = compute_item_similarity(matrix)

        scores, neighbor = predict_for_user(matrix, similarity, user_index=0)

        expected = (
            similarity[2, 0] * 5.0 + similarity[2, 1] * 4.0
        ) / (similarity[2, 0] + similarity[2, 1])
        assert scores[2] == pytest.approx(expected, rel=1e-6)
        assert scores[0] == 0.0 and scores[1] == 0.0, "已评分的物品不应再出现在推荐分中"
        assert neighbor[2] in (0, 1), "候选的主贡献邻居必须是该用户评过分的物品"

    def test_cold_start_user_scores_zero(self) -> None:
        matrix = np.array([[0.0, 0.0], [5.0, 4.0]])
        similarity = compute_item_similarity(matrix)
        scores, neighbor = predict_for_user(matrix, similarity, user_index=0)
        assert np.all(scores == 0.0)
        assert np.all(neighbor == -1)

    def test_min_similarity_filters_noise(self) -> None:
        matrix = np.array([[5.0, 1.0], [5.0, 1.0]])
        similarity = compute_item_similarity(matrix)  # 两物品完全相似
        scores, _ = predict_for_user(matrix, similarity, user_index=0, min_sim=0.9)
        assert scores[1] == 0.0, "相似度被过滤后不应产生预测"


class TestTopNIndices:
    """候选截取。"""

    def test_ordering_and_exclusion(self) -> None:
        scores = np.array([0.0, 3.5, 4.2, 0.0])
        assert top_n_indices(scores, 2) == [2, 1]
        assert top_n_indices(scores, 5, exclude={2}) == [1]
        assert top_n_indices(scores, 2) != [1, 2], "必须按分数降序"


@pytest.mark.django_db
class TestRecommendForUser:
    """连库版推荐（含推荐理由）。"""

    @pytest.fixture()
    def sample_data(self):
        """构造 2 个用户 / 3 本书，读者与另一个用户共享两本书的偏好。"""
        reader = User.objects.create_user(username="reader", password="pass1234")
        other = User.objects.create_user(username="other", password="pass1234")
        alpha = Book.objects.create(title="算法导论", author="Cormen", isbn="ISBN-A")
        beta = Book.objects.create(title="深入理解计算机系统", author="Bryant", isbn="ISBN-B")
        gamma = Book.objects.create(title="操作系统概念", author="Silberschatz", isbn="ISBN-C")

        Rating.objects.create(user=reader, book=alpha, score=5)
        Rating.objects.create(user=reader, book=beta, score=4)
        Rating.objects.create(user=other, book=alpha, score=5)
        Rating.objects.create(user=other, book=beta, score=4)
        Rating.objects.create(user=other, book=gamma, score=5)
        return reader, other, (alpha, beta, gamma)

    def test_excludes_rated_books_and_generates_reason(self, sample_data) -> None:
        reader, _, books = sample_data
        items = recommend_for_user(reader.pk, limit=3)

        assert items, "两个用户的共同偏好应能产生候选"
        rated = {books[0].pk, books[1].pk}
        assert all(item.book.pk not in rated for item in items), "已评分的书不能推荐"
        assert items[0].source == "itemcf"
        assert "相似度" in items[0].reason, "推荐理由必须说明相似度依据"
        assert books[2].title == items[0].book.title, "唯一候选应排第一"

    def test_excludes_favorite_books(self, sample_data) -> None:
        reader, _, books = sample_data
        from apps.users.models import Favorite

        Favorite.objects.create(user=reader, book=books[2])
        items = recommend_for_user(reader.pk, limit=3)
        assert all(item.book.pk != books[2].pk for item in items), "已收藏的书不重复推荐"

    def test_cold_start_user_has_no_items(self, sample_data) -> None:
        _, other, _ = sample_data
        newcomer = User.objects.create_user(username="newcomer", password="pass1234")
        assert recommend_for_user(newcomer.pk, limit=5) == []
