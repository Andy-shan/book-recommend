"""数据挖掘服务包。"""

from __future__ import annotations

from .cache import bump_version, cached_dashboard
from .mining import build_dashboard

__all__ = ["build_dashboard", "bump_version", "cached_dashboard"]
