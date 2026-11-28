"""ItemCF 协同过滤（纯 Python + numpy，余弦相似度）。

核心步骤：

1. :func:`build_rating_matrix`：评分三元组 → ``(用户, 物品)`` 稠密矩阵；
2. :func:`compute_item_similarity`：物品列向量之间的余弦相似度；
3. :func:`predict_for_user`：预测公式

   .. math::

       \\hat{r}(u,i) = \\frac{\\sum_{j \\in N(i;u)} sim(i,j)\\cdot r(u,j)}
                              {\\sum_{j \\in N(i;u)} |sim(i,j)|}

   同时返回对每个候选物品贡献最大的邻居（用于生成推荐理由）；
4. :func:`recommend_for_user`：连库版，排除已评分/已收藏，组装 ``reason``。

规模说明：MVP 使用全量稠密矩阵（200 本书 × 50 用户，单次计算为毫秒级）。
数据增长后应改为 ``scipy.sparse`` + Celery 离线预计算，接口层无需改动。
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from apps.recommend.constants import (
    ITEMCF_MIN_SIM,
    ITEMCF_NEIGHBOR_K,
    REC_TOPN,
)
from apps.recommend.services.schemas import RecommendationItem


def build_rating_matrix(
    ratings: Sequence[tuple[int, int, int]],
) -> tuple[np.ndarray, list[int], list[int]]:
    """把 ``(user_id, book_id, score)`` 列表转成评分矩阵。

    :return: ``(matrix, user_ids, book_ids)``，``matrix`` 形状为
        ``(len(user_ids), len(book_ids))``，未评分位置为 0。
    """
    user_ids = sorted({user_id for user_id, _, _ in ratings})
    book_ids = sorted({book_id for _, book_id, _ in ratings})
    user_index = {user_id: idx for idx, user_id in enumerate(user_ids)}
    book_index = {book_id: idx for idx, book_id in enumerate(book_ids)}

    matrix = np.zeros((len(user_ids), len(book_ids)), dtype=float)
    for user_id, book_id, score in ratings:
        matrix[user_index[user_id], book_index[book_id]] = float(score)
    return matrix, user_ids, book_ids


def compute_item_similarity(matrix: np.ndarray) -> np.ndarray:
    """物品-物品余弦相似度矩阵。

    :param matrix: 评分矩阵，形状 ``(n_users, n_items)``
    :return: 形状 ``(n_items, n_items)`` 的对称矩阵，对角线置 0（不推荐自身）
    """
    if matrix.size == 0:
        return np.zeros((0, 0), dtype=float)

    norms = np.linalg.norm(matrix, axis=0)                 # (n_items,)
    safe_norms = np.where(norms > 1e-9, norms, 1.0)        # 无人评分物品范数为 0，避免除零
    normalized = matrix / safe_norms                       # 列向量单位化
    similarity = normalized.T @ normalized                 # 余弦 = 单位向量点积
    np.fill_diagonal(similarity, 0.0)                      # 自身相似度置 0
    return np.clip(similarity, 0.0, 1.0)


def predict_for_user(
    rating_matrix: np.ndarray,
    item_similarity: np.ndarray,
    user_index: int,
    neighbor_k: int = ITEMCF_NEIGHBOR_K,
    min_sim: float = ITEMCF_MIN_SIM,
) -> tuple[np.ndarray, np.ndarray]:
    """预测单个用户对所有物品的评分，并给出每个候选的主贡献邻居。

    :param rating_matrix: 评分矩阵 ``(n_users, n_items)``
    :param item_similarity: 物品相似度矩阵 ``(n_items, n_items)``
    :param user_index: 目标用户在矩阵中的行号
    :param neighbor_k: 每个候选物品最多参考的邻居数
    :param min_sim: 低于该相似度的邻居直接丢弃
    :return: ``(scores, neighbor_of)``，均为长度 ``n_items`` 的数组；
        ``scores`` 已把用户评过分的物品置 0，``neighbor_of`` 为 -1 表示无参考邻居。
    """
    n_items = rating_matrix.shape[1]
    scores = np.zeros(n_items, dtype=float)
    neighbor_of = np.full(n_items, -1, dtype=int)

    user_ratings = rating_matrix[user_index]
    rated_index = np.flatnonzero(user_ratings > 0)          # 该用户评过分的物品
    if rated_index.size == 0:
        return scores, neighbor_of                          # 冷启动：无评分可用

    sim_rows = item_similarity[rated_index].astype(float).copy()  # (k, n_items)
    sim_rows[sim_rows < min_sim] = 0.0                      # 噪声邻居丢弃

    if neighbor_k > 0 and sim_rows.shape[0] > neighbor_k:
        # 每个候选物品只保留相似度最高的 K 个已评物品
        top = np.argsort(-sim_rows, axis=0)[:neighbor_k]
        keep = np.zeros_like(sim_rows, dtype=bool)
        keep[top, np.arange(n_items)] = True
        sim_rows = np.where(keep, sim_rows, 0.0)

    weights = np.abs(sim_rows)
    denominators = weights.sum(axis=0)
    numerators = user_ratings[rated_index] @ sim_rows
    valid = denominators > 1e-9
    scores = np.divide(numerators, np.where(valid, denominators, 1.0))
    scores[~valid] = 0.0

    # 主贡献邻居 = |sim·r| 最大的那个已评物品
    contribution = sim_rows * user_ratings[rated_index][:, None]
    if contribution.shape[0] > 0:
        neighbor_of = rated_index[np.argmax(contribution, axis=0)]
    neighbor_of[~valid] = -1

    scores[rated_index] = 0.0                               # 已评分的不再推荐
    return scores, neighbor_of


def top_n_indices(scores: np.ndarray, n: int, exclude: set[int] | None = None) -> list[int]:
    """按分数降序取前 ``n`` 个物品下标。

    :param scores: 分数数组
    :param n: 取几个
    :param exclude: 需要排除的物品下标集合（已评分/已收藏等）
    """
    exclude = exclude or set()
    order = np.argsort(-scores)                             # 降序
    result: list[int] = []
    for raw_index in order:
        index = int(raw_index)
        if index in exclude or scores[index] <= 0:
            continue
        result.append(index)
        if len(result) >= n:
            break
    return result


def recommend_for_user(user_id: int, limit: int = REC_TOPN) -> list[RecommendationItem]:
    """为指定用户生成 ItemCF 推荐（连库版）。

    流程：加载全量评分 → 建矩阵 → 算相似度 → 预测 → 排除已评分/已收藏 →
    取 topN → 回表取图书 → 组装「为什么推荐」文案。

    :return: 推荐列表；用户没有评分或没有候选时返回空列表，
        由上层（:func:`apps.recommend.services.build_recommendations`）回落热门榜。
    """
    from apps.books.models import Book
    from apps.users.models import Favorite, Rating

    triples = list(Rating.objects.values_list("user_id", "book_id", "score"))
    if not triples:
        return []

    matrix, user_ids, book_ids = build_rating_matrix(triples)
    if user_id not in user_ids:
        return []                                           # 冷启动用户（没有任何评分）

    row = user_ids.index(user_id)
    similarity = compute_item_similarity(matrix)
    scores, neighbor_of = predict_for_user(matrix, similarity, row)

    rated_books = {book_ids[int(index)] for index in np.flatnonzero(matrix[row] > 0)}
    favorite_books = set(Favorite.objects.filter(user_id=user_id).values_list("book_id", flat=True))
    excluded = rated_books | favorite_books

    # 先按分数排序取一批候选（多取一些，抵消后续过滤造成的空缺）
    candidate_indexes = top_n_indices(scores, n=max(limit * 3, limit))

    candidate_book_ids = [book_ids[index] for index in candidate_indexes]
    neighbor_book_ids = {
        book_ids[int(neighbor_of[index])]
        for index in candidate_indexes
        if neighbor_of[index] >= 0
    }
    book_map = Book.objects.in_bulk(list(set(candidate_book_ids) | neighbor_book_ids))

    items: list[RecommendationItem] = []
    for index in candidate_indexes:
        book_id = book_ids[index]
        if book_id in excluded or book_id not in book_map:
            continue

        neighbor_index = int(neighbor_of[index])
        neighbor_title = ""
        neighbor_score = 0.0
        similarity_value = 0.0
        if neighbor_index >= 0:
            neighbor_id = book_ids[neighbor_index]
            neighbor = book_map.get(neighbor_id)
            neighbor_title = neighbor.title if neighbor is not None else "相似图书"
            neighbor_score = float(matrix[row, neighbor_index])
            similarity_value = float(similarity[index, neighbor_index])

        if neighbor_title:
            reason = (
                f"因为你给《{neighbor_title}》打了 {neighbor_score:.0f} 星，"
                f"本书与其相似度 {similarity_value:.2f}"
            )
        else:
            reason = "同类读者也给出了较高评分"

        items.append(
            RecommendationItem(
                book=book_map[book_id],
                score=float(scores[index]),
                reason=reason,
                source="itemcf",
            )
        )
        if len(items) >= limit:
            break

    return items
