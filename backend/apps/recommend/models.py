"""推荐域不建表。

推荐结果全部落在 Redis（``rec:user:{id}`` / ``book:hot``），
因此本 app 只提供服务层与接口，``models.py`` 保持为空。
"""
