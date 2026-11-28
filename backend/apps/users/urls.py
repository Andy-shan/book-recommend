"""用户域路由。"""

from __future__ import annotations

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from apps.users.views import (
    CommentViewSet,
    FavoriteViewSet,
    LoginView,
    LogoutView,
    MeSummaryView,
    MeView,
    RatingViewSet,
    RefreshView,
    RegisterView,
)

router = SimpleRouter()
router.register("ratings", RatingViewSet, basename="rating")
router.register("comments", CommentViewSet, basename="comment")
router.register("favorites", FavoriteViewSet, basename="favorite")

urlpatterns = [
    # 认证
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    # 个人资料
    path("me/", MeView.as_view(), name="me"),
    path("me/summary/", MeSummaryView.as_view(), name="me-summary"),
    # 资源路由
    path("", include(router.urls)),
]
