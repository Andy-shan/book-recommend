"""分析模块路由：``/api/analytics/``（公开只读）。"""

from __future__ import annotations

from django.urls import path

from .views import (
    CategoryDistributionView,
    DashboardView,
    OverviewView,
    RatingDistributionView,
    SimilarPairsView,
    TagCooccurrenceView,
    TopBooksView,
    UserSegmentsView,
)

urlpatterns = [
    path("analytics/dashboard/", DashboardView.as_view(), name="analytics-dashboard"),
    path("analytics/overview/", OverviewView.as_view(), name="analytics-overview"),
    path("analytics/rating-distribution/", RatingDistributionView.as_view(), name="analytics-rating"),
    path("analytics/category-distribution/", CategoryDistributionView.as_view(), name="analytics-category"),
    path("analytics/tag-cooccurrence/", TagCooccurrenceView.as_view(), name="analytics-tags"),
    path("analytics/user-segments/", UserSegmentsView.as_view(), name="analytics-segments"),
    path("analytics/similar-pairs/", SimilarPairsView.as_view(), name="analytics-pairs"),
    path("analytics/top-books/", TopBooksView.as_view(), name="analytics-top-books"),
]
