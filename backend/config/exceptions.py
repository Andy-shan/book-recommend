"""统一异常响应。

所有接口的错误体都返回::

    {"code": "invalid_request", "message": "用户名已被注册", "detail": {...原始错误结构...}}

- ``code``：稳定的机器可读错误码（前端按此判断分支）；
- ``message``：一条可读文案（前端 ElMessage 直接展示）；
- ``detail``：DRF 原始错误结构，便于调试。
"""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

# HTTP 状态码 → 默认错误码
DEFAULT_CODE_MAP: dict[int, str] = {
    400: "invalid_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    429: "too_many_requests",
    500: "server_error",
}


def _flatten_message(detail: Any) -> str:
    """从 DRF 的嵌套错误结构中提取第一条可读文案。

    DRF 的校验错误形如 ``{"username": ["该字段必填。"], "book_id": [...]}``，
    这里只取第一条用于前端弹出提示。
    """
    if isinstance(detail, str):
        return detail
    if isinstance(detail, (list, tuple)):
        for item in detail:
            message = _flatten_message(item)
            if message:
                return message
        return "请求失败"
    if isinstance(detail, dict):
        if "non_field_errors" in detail:
            return _flatten_message(detail["non_field_errors"])
        if "detail" in detail:
            return _flatten_message(detail["detail"])
        for value in detail.values():
            message = _flatten_message(value)
            if message:
                return message
        return "请求失败"
    return str(detail) or "请求失败"


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """DRF 全局异常钩子：把错误体洗成 ``{code, message, detail}``。

    返回 ``None`` 表示不处理（交给 Django 兜底成 500），仅 DRF 未识别
    的异常（如 ``django.core.exceptions.ValidationError``）在此自行转换。
    """
    # 模型层 / 信号里抛出的 Django 校验错误不在 DRF 处理范围内，这里兜住
    if isinstance(exc, DjangoValidationError):
        detail = getattr(exc, "message_dict", None) or exc.messages
        return Response(
            {
                "code": "invalid_request",
                "message": _flatten_message(detail),
                "detail": detail,
            },
            status=400,
        )

    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    code = DEFAULT_CODE_MAP.get(response.status_code, "error")

    # 401 保留 DRF 自带细分码，例如 token_not_valid / authentication_failed
    raw_code = getattr(exc, "default_code", None) or getattr(exc, "code", None)
    if response.status_code == 401 and isinstance(raw_code, str) and raw_code:
        code = raw_code

    original = response.data
    message = _flatten_message(original)
    response.data = {"code": code, "message": message, "detail": original}
    return response
