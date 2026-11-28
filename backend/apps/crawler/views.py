"""采集模块只读接口（仅管理员可见）。

抓取动作只通过命令行 / 定时任务触发，不开放 HTTP 写接口 ——
避免有人用接口对第三方站点发起高频请求。
"""

from __future__ import annotations

from django.db.models import Count
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAdminUser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.books.models import Book

from .models import CrawlJob, CrawlRawBook
from .serializers import CrawlJobSerializer, CrawlRawBookSerializer, CrawlStatsSerializer


@extend_schema_view(
    list=extend_schema(summary="采集任务列表", tags=["crawler"]),
    retrieve=extend_schema(summary="采集任务详情", tags=["crawler"]),
)
class CrawlJobViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """采集任务（只读）。"""

    queryset = CrawlJob.objects.all()
    serializer_class = CrawlJobSerializer
    permission_classes = [IsAdminUser]


@extend_schema_view(
    list=extend_schema(summary="原始条目列表", tags=["crawler"]),
    retrieve=extend_schema(summary="原始条目详情（含原始 JSON）", tags=["crawler"]),
)
class CrawlRawBookViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """原始条目（只读），支持 ``?job=<id>&status=pending`` 过滤。"""

    serializer_class = CrawlRawBookSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):  # noqa: ANN201 - DRF 钩子
        queryset = CrawlRawBook.objects.select_related("book").all()
        job_id = self.request.query_params.get("job")
        if job_id:
            queryset = queryset.filter(job_id=job_id)
        status = self.request.query_params.get("status")
        if status:
            queryset = queryset.filter(status=status)
        return queryset


class CrawlStatsView(APIView):
    """采集/清洗汇总（管理员），可视化页会用到这些指标。"""

    permission_classes = [IsAdminUser]

    @extend_schema(responses=CrawlStatsSerializer, summary="采集与清洗汇总", tags=["crawler"])
    def get(self, request: Request) -> Response:
        counts = dict(
            CrawlRawBook.objects.values_list("status").annotate(total=Count("id")).values_list("status", "total")
        )
        data = {
            "books": Book.objects.count(),
            "jobs": CrawlJob.objects.count(),
            "raws": CrawlRawBook.objects.count(),
            "pending": int(counts.get(CrawlRawBook.STATUS_PENDING, 0)),
            "imported": int(counts.get(CrawlRawBook.STATUS_IMPORTED, 0)),
            "duplicate": int(counts.get(CrawlRawBook.STATUS_DUPLICATE, 0)),
            "invalid": int(counts.get(CrawlRawBook.STATUS_INVALID, 0)),
            "last_job": CrawlJob.objects.order_by("-started_at").first(),
        }
        return Response(CrawlStatsSerializer(data).data)
