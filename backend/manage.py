#!/usr/bin/env python
"""Django 命令行入口。"""

from __future__ import annotations

import os
import sys


def main() -> None:
    """设置默认配置模块并交给 Django 的命令行处理。"""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:  # pragma: no cover
        raise ImportError(
            "无法导入 Django，请确认已安装依赖并激活虚拟环境："
            "pip install -r requirements.txt"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
