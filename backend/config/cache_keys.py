"""Redis 缓存 key 命名规范（全项目唯一出口）。

约定：

- 结构为 ``域:对象:标识[:子标识]``，统一小写、冒号分隔；
- 业务代码**禁止**手写裸 key 字符串，必须调用本模块的函数；
- 新增缓存时先在这里登记常量，再写读写逻辑。

当前登记：

===========================  ==========================  ==========
key                          内容                          TTL
===========================  ==========================  ==========
book:detail:{book_id}        图书详情公共字段（dict）       1h
book:hot                     热门榜 top100（list）          30min
rec:user:{user_id}           个性化推荐结果（list）          24h
analytics:v{n}:dashboard     数据挖掘聚合结果（dict）        10min
analytics:version            聚合缓存版本号（int）           永久
===========================  ==========================  ==========
"""

from __future__ import annotations

# 单本图书详情
BOOK_DETAIL_PATTERN: str = "book:detail:{book_id}"
# 热门榜（全站共享一份，按需切片）
BOOK_HOT: str = "book:hot"
# 用户个性化推荐结果
REC_USER_PATTERN: str = "rec:user:{user_id}"
# 数据挖掘聚合结果（带版本号，评分变化即整体失效）
ANALYTICS_PATTERN: str = "analytics:v{version}:{name}"
# 数据挖掘缓存的版本计数器
ANALYTICS_VERSION_KEY: str = "analytics:version"

# 供文档 / 监控 / 清理脚本枚举使用
ALL_KEY_PATTERNS: tuple[str, ...] = (
    BOOK_DETAIL_PATTERN,
    BOOK_HOT,
    REC_USER_PATTERN,
    ANALYTICS_PATTERN,
    ANALYTICS_VERSION_KEY,
)


def book_detail_key(book_id: int | str) -> str:
    """返回单本图书详情缓存 key。"""
    return BOOK_DETAIL_PATTERN.format(book_id=book_id)


def book_hot_key() -> str:
    """返回热门榜缓存 key。"""
    return BOOK_HOT


def rec_user_key(user_id: int | str) -> str:
    """返回用户个性化推荐缓存 key（形如 ``rec:user:12``）。"""
    return REC_USER_PATTERN.format(user_id=user_id)


def analytics_key(name: str, version: int) -> str:
    """返回挖掘结果缓存 key（形如 ``analytics:v3:dashboard``）。"""
    return ANALYTICS_PATTERN.format(version=version, name=name)


def analytics_version_key() -> str:
    """返回挖掘缓存版本号 key。"""
    return ANALYTICS_VERSION_KEY
