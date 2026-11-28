"""推荐域没有数据表，Admin 无需注册任何模型。

热门榜 / 推荐结果的调试可通过 Django shell 或 Redis 客户端查看：

- ``core.cache.get("book:hot")``
- ``core.cache.get("rec:user:1")``
"""
