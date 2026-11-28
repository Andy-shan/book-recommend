"""推荐相关 Celery 异步任务（预留）。

MVP 阶段接口同步计算（200 本书量级毫秒级完成），
不启动 worker 也能跑；用户量/图书量上来后，用这些任务做离线预热：

    celery -A config worker -l info
    celery -A config beat -l info      # 定时刷新热门榜
"""

from __future__ import annotations

from celery import shared_task

from apps.recommend.constants import REC_TOPN
from apps.recommend.services import build_recommendations
from apps.recommend.services.cache import save_cached_recommendations
from apps.recommend.services.hot import refresh_hot_cache


@shared_task(name="recommend.refresh_hot_list")
def refresh_hot_list() -> int:
    """强制重算热门榜并刷新 ``book:hot``，返回榜单长度。"""
    return refresh_hot_cache()


@shared_task(name="recommend.warm_up_user")
def warm_up_user(user_id: int) -> int:
    """为单个用户预计算推荐并写入 Redis，返回条数。"""
    items, strategy = build_recommendations(user_id, limit=REC_TOPN)
    save_cached_recommendations(user_id, items, strategy)
    return len(items)


@shared_task(name="recommend.warm_up_all_users")
def warm_up_all_users() -> int:
    """全量预热：遍历所有活跃用户，返回处理人数。"""
    from django.contrib.auth import get_user_model

    user_model = get_user_model()
    user_ids = list(user_model.objects.filter(is_active=True).values_list("id", flat=True))
    for user_id in user_ids:
        warm_up_user.delay(user_id)
    return len(user_ids)
