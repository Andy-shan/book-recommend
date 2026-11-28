"""推荐服务层。

对外只暴露一个编排函数 :func:`get_recommendations_for_user`：

    查 Redis(rec:user:{id}) → 命中直接返回 → 未命中实时计算 → 回填 → 返回

计算链路：ItemCF（个性化）→ 无结果则回落热门榜（冷启动）。
"""

from __future__ import annotations

from apps.recommend.constants import REC_DEFAULT_LIMIT, REC_TOPN
from apps.recommend.services.cache import (
    load_cached_recommendations,
    save_cached_recommendations,
)
from apps.recommend.services.hot import get_hot_books
from apps.recommend.services.itemcf import recommend_for_user
from apps.recommend.services.schemas import RecommendationItem, RecommendResult

__all__ = [
    "RecommendationItem",
    "RecommendResult",
    "get_recommendations_for_user",
    "build_recommendations",
]


def build_recommendations(user_id: int, limit: int = REC_TOPN) -> tuple[list[RecommendationItem], str]:
    """实时计算推荐结果（不走缓存），返回 ``(结果列表, 策略)``。

    策略取值：

    - ``itemcf``：协同过滤命中；
    - ``hot``：冷启动 / 推荐为空时回落热门榜。
    """
    items = recommend_for_user(user_id, limit=limit)
    if items:
        return items, "itemcf"
    return get_hot_books(limit=limit), "hot"


def get_recommendations_for_user(user_id: int, limit: int = REC_DEFAULT_LIMIT) -> RecommendResult:
    """推荐接口的唯一入口：缓存优先，未命中计算并回填。

    :param user_id: 目标用户 ID
    :param limit: 本次返回条数（缓存里始终保存 ``REC_TOPN`` 条，按需切片）
    """
    cached = load_cached_recommendations(user_id)
    if cached is not None:
        return RecommendResult(items=cached.items[:limit], strategy=cached.strategy, cached=True)

    items, strategy = build_recommendations(user_id, limit=REC_TOPN)
    save_cached_recommendations(user_id, items, strategy)
    return RecommendResult(items=items[:limit], strategy=strategy, cached=False)
