"""推荐接口序列化器（仅用于输出与 Swagger 文档，不涉及写入）。"""

from __future__ import annotations

from rest_framework import serializers

from apps.books.serializers import BookListSerializer
from apps.recommend.services.schemas import RecommendationItem


class RecommendItemSerializer(serializers.Serializer):
    """单条推荐结果。

    - ``book``：图书卡片（与列表页同结构，前端复用同一组件）
    - ``score``：推荐得分（ItemCF 预测分或热门分）
    - ``reason``：为什么推荐（前端标签直接展示）
    - ``source``：``itemcf`` 个性化 / ``hot`` 热门兜底
    """

    book = BookListSerializer(read_only=True)
    score = serializers.FloatField(help_text="推荐得分")
    reason = serializers.CharField(help_text="推荐理由")
    source = serializers.CharField(help_text="itemcf / hot")

    def to_representation(self, instance: RecommendationItem) -> dict:
        data = super().to_representation(instance)
        data["score"] = round(float(data.get("score") or 0), 3)
        return data
