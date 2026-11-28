"""config 包：导出 Celery 应用实例（``celery -A config ...`` 依赖它）。"""

from __future__ import annotations

from config.celery import app as celery_app

__all__ = ("celery_app",)
