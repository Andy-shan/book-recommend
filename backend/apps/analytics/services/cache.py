"""挖掘结果的缓存层。

评分变化会让所有聚合指标失真，因此用「版本号」做整体失效：

- 缓存 key 里带版本号（``analytics:v3:dashboard``），版本一变旧 key 自然不再命中；
- 评分增删改时调用 :func:`bump_version`，只写一个计数器，不需要遍历删除 key
  （兼容没有 ``delete_pattern`` 的 locmem 后端）。
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.cache import cache

from config.cache_keys import analytics_key, analytics_version_key

# 默认 10 分钟；可用 .env 的 ANALYTICS_CACHE_TTL 覆盖
ANALYTICS_CACHE_TTL = getattr(settings, "ANALYTICS_CACHE_TTL", 600)


def current_version() -> int:
    """当前版本号；首次调用写入初始值 1。"""
    version = cache.get(analytics_version_key())
    if version is None:
        cache.set(analytics_version_key(), 1, None)
        return 1
    return int(version)


def bump_version() -> None:
    """评分等数据变化后递增版本号（失败不影响业务主流程）。"""
    try:
        cache.incr(analytics_version_key())
    except (ValueError, NotImplementedError):
        cache.set(analytics_version_key(), current_version() + 1, None)


def cached_dashboard(producer, *, name: str = "dashboard") -> dict[str, Any]:  # noqa: ANN001 - 传入无参函数
    """读取缓存；未命中则调用 ``producer`` 计算并回填。"""
    key = analytics_key(name, current_version())
    data = cache.get(key)
    if data is None:
        data = producer()
        cache.set(key, data, ANALYTICS_CACHE_TTL)
    return data
