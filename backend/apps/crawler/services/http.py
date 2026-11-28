"""带「礼貌」约束的 HTTP 客户端。

三条硬约束，保证采集行为不越界：

1. **robots.txt 校验**：抓取前按 ``User-agent`` 判断路径是否允许；robots 返回 401/403
   视为全站禁止，404 视为无限制（HTTP 语义上的默认允许）；
2. **限速**：同一域名相邻请求最小间隔 ``CRAWLER_REQUEST_INTERVAL`` 秒（默认 1s）；
3. **重试**：仅对 429 / 5xx / 网络错误做指数退避，且尊重 ``Retry-After``。

不做 UA 伪装、不做代理轮换、不绕过验证码 —— 被 robots 拒绝时直接抛错让任务失败。
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

from django.conf import settings

from .base import CrawlerError

logger = logging.getLogger("apps.crawler")


class PoliteHttpClient:
    """robots 校验 + 限速 + 重试的 JSON/文本抓取客户端。"""

    def __init__(
        self,
        *,
        user_agent: str | None = None,
        timeout: float | None = None,
        interval: float | None = None,
        max_retries: int | None = None,
        respect_robots: bool = True,
    ) -> None:
        self.user_agent = user_agent or settings.CRAWLER_USER_AGENT
        self.timeout = timeout or settings.CRAWLER_TIMEOUT
        self.interval = interval if interval is not None else settings.CRAWLER_REQUEST_INTERVAL
        self.max_retries = max_retries if max_retries is not None else settings.CRAWLER_MAX_RETRIES
        self.respect_robots = respect_robots
        # 每个站点只取一次 robots.txt
        self._robots_cache: dict[str, RobotFileParser | None] = {}
        # 每个域名的上次请求时刻（monotonic）
        self._last_request_at: dict[str, float] = {}

    # ------------------------------------------------------------------ 对外
    def get_json(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """GET 并解析 JSON。"""
        return json.loads(self.get_text(url, params))

    def get_text(self, url: str, params: dict[str, Any] | None = None) -> str:
        """GET 文本，带 robots 校验、限速与重试。"""
        full_url = self._build_url(url, params)
        self._check_robots(full_url)
        host = urlparse(full_url).netloc
        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            self._throttle(host)
            try:
                request = Request(
                    full_url,
                    headers={
                        "User-Agent": self.user_agent,
                        "Accept": "application/json, text/plain, */*",
                    },
                )
                with urlopen(request, timeout=self.timeout) as response:
                    charset = response.headers.get_content_charset() or "utf-8"
                    return response.read().decode(charset, errors="replace")
            except HTTPError as exc:
                last_error = exc
                if exc.code == 429 or exc.code >= 500:
                    delay = self._retry_after(exc) or min(2 ** attempt, 8)
                    logger.warning("HTTP %s，%.1fs 后重试：%s", exc.code, delay, full_url)
                    time.sleep(delay)
                    continue
                raise CrawlerError(f"HTTP {exc.code}：{full_url}") from exc
            except (URLError, TimeoutError, OSError) as exc:
                last_error = exc
                if attempt < self.max_retries:
                    delay = min(2 ** attempt, 8)
                    logger.warning("网络错误，%.1fs 后重试：%s（%s）", delay, full_url, exc)
                    time.sleep(delay)
                    continue
                raise CrawlerError(f"网络错误：{full_url}（{exc}）") from exc

        raise CrawlerError(f"重试 {self.max_retries} 次仍失败：{full_url}（{last_error}）")

    # ------------------------------------------------------------------ 内部
    @staticmethod
    def _build_url(url: str, params: dict[str, Any] | None) -> str:
        if not params:
            return url
        clean = {key: value for key, value in params.items() if value is not None and value != ""}
        return f"{url}{'&' if '?' in url else '?'}{urlencode(clean)}"

    def _throttle(self, host: str) -> None:
        """同域名请求间隔不小于 ``interval`` 秒。"""
        if self.interval <= 0:
            return
        last = self._last_request_at.get(host)
        if last is not None:
            elapsed = time.monotonic() - last
            if elapsed < self.interval:
                time.sleep(self.interval - elapsed)
        self._last_request_at[host] = time.monotonic()

    @staticmethod
    def _retry_after(exc: HTTPError) -> float | None:
        header = exc.headers.get("Retry-After") if exc.headers else None
        if not header:
            return None
        try:
            return min(float(header), 30.0)
        except ValueError:
            return None

    def _check_robots(self, url: str) -> None:
        """robots.txt 不允许时抛 :class:`CrawlerError`。"""
        if not self.respect_robots:
            return
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots_cache:
            self._robots_cache[origin] = self._load_robots(origin)
        parser = self._robots_cache[origin]
        if parser is not None and not parser.can_fetch(self.user_agent, url):
            raise CrawlerError(f"robots.txt 不允许抓取该路径：{url}")

    def _load_robots(self, origin: str) -> RobotFileParser | None:
        """读取并解析 robots.txt；None 表示「无限制」。"""
        robots_url = f"{origin}/robots.txt"
        try:
            request = Request(robots_url, headers={"User-Agent": self.user_agent})
            with urlopen(request, timeout=self.timeout) as response:
                text = response.read().decode("utf-8", errors="replace")
        except HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code in (401, 403):
                # 无权读取 robots.txt 时按最严格策略处理
                parser = RobotFileParser()
                parser.parse(["User-agent: *", "Disallow: /"])
                logger.warning("robots.txt 返回 %s，按全站禁止处理：%s", exc.code, origin)
                return parser
            logger.warning("robots.txt 返回 %s，按无限制处理：%s", exc.code, origin)
            return None
        except (URLError, TimeoutError, OSError) as exc:
            # 拿不到 robots 时按允许处理，但限速与 UA 仍然生效
            logger.warning("robots.txt 获取失败，按无限制处理：%s（%s）", robots_url, exc)
            return None

        parser = RobotFileParser()
        parser.parse(text.splitlines())
        return parser
