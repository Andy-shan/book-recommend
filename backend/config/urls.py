"""根路由。

- ``/admin/`` 管理后台
- ``/api/schema/`` OpenAPI 文档、``/api/schema/swagger-ui/`` Swagger 页面
- ``/api/`` 全部业务接口
"""

from __future__ import annotations

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    # OpenAPI / Swagger
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/schema/swagger-ui/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/schema/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # 业务接口（统一 /api/ 前缀）
    path("api/", include("apps.users.urls")),
    path("api/", include("apps.books.urls")),
    path("api/", include("apps.recommend.urls")),
    path("api/", include("apps.crawler.urls")),
    path("api/", include("apps.analytics.urls")),
]
