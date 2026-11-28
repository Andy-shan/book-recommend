"""Celery 应用（broker / backend 均用 Redis）。

MVP 阶段接口同步计算，不启动 worker 也能跑通；需要异步时：

    celery -A config worker -l info -P solo     # Windows 建议 -P solo
    celery -A config beat -l info               # 定时刷新热门榜（可选）
"""

from __future__ import annotations

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("book_recommend")

# 从 Django settings 中以 CELERY_ 前缀读取配置
app.config_from_object("django.conf:settings", namespace="CELERY")

# 自动发现各 app 下的 tasks.py
app.autodiscover_tasks()
