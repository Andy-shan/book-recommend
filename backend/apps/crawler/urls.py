"""采集模块路由：``/api/crawler/``。"""

from __future__ import annotations

from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import CrawlJobViewSet, CrawlRawBookViewSet, CrawlStatsView

router = SimpleRouter()
router.register("crawler/jobs", CrawlJobViewSet, basename="crawler-job")
router.register("crawler/raws", CrawlRawBookViewSet, basename="crawler-raw")

urlpatterns = [
    path("crawler/stats/", CrawlStatsView.as_view(), name="crawler-stats"),
    *router.urls,
]
