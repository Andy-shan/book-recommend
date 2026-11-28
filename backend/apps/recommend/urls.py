"""推荐域路由。"""

from __future__ import annotations

from django.urls import path

from apps.recommend.views import RecommendView

urlpatterns = [
    path("recommend/", RecommendView.as_view(), name="recommend"),
]
