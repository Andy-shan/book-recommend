"""采集模块的只读序列化器（仅供管理员查看任务与原始数据）。"""

from __future__ import annotations

from rest_framework import serializers

from .models import CrawlJob, CrawlRawBook


class CrawlJobSerializer(serializers.ModelSerializer):
    """采集任务。"""

    class Meta:
        model = CrawlJob
        fields = (
            "id",
            "source",
            "query",
            "params",
            "status",
            "fetched_count",
            "saved_count",
            "imported_count",
            "duplicate_count",
            "invalid_count",
            "message",
            "started_at",
            "finished_at",
        )
        read_only_fields = fields


class CrawlRawBookSerializer(serializers.ModelSerializer):
    """原始条目（列表用，不含 payload 全量 JSON）。"""

    class Meta:
        model = CrawlRawBook
        fields = (
            "id",
            "job",
            "source",
            "external_id",
            "title",
            "author",
            "isbn",
            "cover_url",
            "status",
            "notes",
            "book",
            "fetched_at",
            "imported_at",
        )
        read_only_fields = fields


class CrawlStatsSerializer(serializers.Serializer):
    """采集与清洗的汇总指标。"""

    books = serializers.IntegerField(help_text="图书总数")
    jobs = serializers.IntegerField(help_text="采集任务总数")
    raws = serializers.IntegerField(help_text="原始条目总数")
    pending = serializers.IntegerField(help_text="待清洗")
    imported = serializers.IntegerField(help_text="已入库")
    duplicate = serializers.IntegerField(help_text="重复")
    invalid = serializers.IntegerField(help_text="无效")
    last_job = CrawlJobSerializer(allow_null=True)
