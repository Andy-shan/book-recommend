"""测试公共夹具。

统一把 Django 缓存切到 locmem，测试不依赖真实 Redis；
``settings`` 是 pytest-django 提供的夹具，改写 ``CACHES`` 后会触发缓存重置。
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def locmem_cache(settings) -> Iterator[None]:
    """每个测试用例使用独立的进程内缓存。"""
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "bookrec-pytest",
        }
    }
    cache.clear()
    yield
    cache.clear()
