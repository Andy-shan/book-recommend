"""推荐接口测试：鉴权、冷启动回落、缓存命中与失效。

依赖 ``conftest.py`` 里的 locmem 缓存夹具，不需要真实 Redis。
"""

from __future__ import annotations

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.books.models import Book
from apps.users.models import Favorite, Rating, User
from config.cache_keys import rec_user_key


@pytest.fixture()
def api_client() -> APIClient:
    """DRF 测试客户端。"""
    return APIClient()


@pytest.fixture()
def seeded(db):
    """准备 1 个有评分的用户 + 3 本书。"""
    rater = User.objects.create_user(username="rater", password="pass1234")
    books = [
        Book.objects.create(title=f"图书{i}", author="作者", isbn=f"ISBN-{i}")
        for i in range(3)
    ]
    for index, book in enumerate(books):
        Rating.objects.create(user=rater, book=book, score=5 - index)
    return rater, books


@pytest.mark.django_db
def test_requires_authentication(api_client: APIClient) -> None:
    """未登录访问推荐接口返回 401，且错误体符合统一格式。"""
    response = api_client.get("/api/recommend/")
    assert response.status_code == 401
    payload = response.json()
    assert set(payload) == {"code", "message", "detail"}


@pytest.mark.django_db
def test_cold_start_returns_hot_list_and_caches(api_client: APIClient, seeded) -> None:
    """无评分用户 → 热门榜兜底，且结果写入 rec:user:{id}。"""
    books = seeded[1]
    newcomer = User.objects.create_user(username="newcomer", password="pass1234")
    api_client.force_authenticate(user=newcomer)

    response = api_client.get("/api/recommend/?limit=3")
    payload = response.json()

    assert response.status_code == 200
    assert payload["strategy"] == "hot"
    assert payload["cached"] is False
    assert payload["count"] == 3
    assert all(item["source"] == "hot" for item in payload["results"])
    assert all(item["reason"] for item in payload["results"])
    assert cache.get(rec_user_key(newcomer.pk)) is not None, "未命中计算后必须回填缓存"

    # 第二次请求命中缓存
    second = api_client.get("/api/recommend/?limit=3").json()
    assert second["cached"] is True
    assert second["strategy"] == "hot"
    assert len(books) == 3


@pytest.mark.django_db
def test_changing_rating_invalidates_user_cache(api_client: APIClient, seeded) -> None:
    """评分变化 → 推荐缓存被信号清除，下次请求重新计算。"""
    rater, books = seeded
    api_client.force_authenticate(user=rater)

    api_client.get("/api/recommend/?limit=3")
    assert cache.get(rec_user_key(rater.pk)) is not None

    # 改分（save() 会触发 post_save 信号）
    rating = Rating.objects.get(user=rater, book=books[0])
    rating.score = 3
    rating.save()

    assert cache.get(rec_user_key(rater.pk)) is None, "评分写入后应失效推荐缓存"


@pytest.mark.django_db
def test_favorite_invalidates_book_detail_cache(api_client: APIClient, seeded) -> None:
    """收藏变化 → 图书详情缓存被清除。"""
    rater, books = seeded
    api_client.force_authenticate(user=rater)

    book = books[0]
    api_client.get(f"/api/books/{book.pk}/")
    from config.cache_keys import book_detail_key

    assert cache.get(book_detail_key(book.pk)) is not None

    Favorite.objects.create(user=rater, book=book)
    assert cache.get(book_detail_key(book.pk)) is None
