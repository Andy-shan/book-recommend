"""图书域路由（由 ``config/urls.py`` 以 ``/api/`` 前缀 include）。"""

from __future__ import annotations

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from apps.books.views import BookViewSet, CategoryViewSet, TagViewSet

router = SimpleRouter()
router.register("books", BookViewSet, basename="book")
router.register("categories", CategoryViewSet, basename="category")
router.register("tags", TagViewSet, basename="tag")

urlpatterns = [
    path("", include(router.urls)),
]
