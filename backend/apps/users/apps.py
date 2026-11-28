"""用户域 AppConfig：注册信号。"""

from __future__ import annotations

from django.apps import AppConfig


class UsersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.users"
    verbose_name = "用户"

    def ready(self) -> None:
        """导入信号模块：评分/评论/收藏变化 → 刷新图书汇总并失效缓存。"""
        from apps.users import signals  # noqa: F401  仅注册副作用
