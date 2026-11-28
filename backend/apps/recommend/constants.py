"""推荐算法超参数。

刻意与 Django settings 解耦：纯 Python 模块，单元测试可直接 import，
无需加载 Django 配置。
"""

from __future__ import annotations

# ---- 热门榜（贝叶斯平均）----
# 最小评分人数 m：m 越大，评分人数少的新书越难冲榜
HOT_MIN_VOTES: int = 10
# 缓存里保留的榜单长度（接口按 limit 切片）
HOT_TOP_N: int = 100

# ---- ItemCF ----
# 每个物品保留的最近邻数 K（相似度最高的前 K 个物品）
ITEMCF_NEIGHBOR_K: int = 30
# 相似度阈值，低于该值的邻居直接丢弃，避免噪声主导推荐
ITEMCF_MIN_SIM: float = 0.1
# 生成推荐理由时，取对该结果贡献最大的邻居条数
REASON_NEIGHBOR_TOPN: int = 1
# 单次计算的推荐结果上限
REC_TOPN: int = 20
# 接口默认 limit
REC_DEFAULT_LIMIT: int = 10
# 接口 limit 上限
REC_MAX_LIMIT: int = 50
