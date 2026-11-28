#!/usr/bin/env python
"""生成演示数据：分类 / 标签 / 图书 / 用户 / 评分 / 收藏 / 评论。

用法（在 ``backend/`` 目录下执行）::

    python scripts/seed_data.py                    # 默认 200 本书 + 50 个用户
    python scripts/seed_data.py --reset            # 先清空业务数据再生成
    python scripts/seed_data.py --books 100 --users 30 --seed 7

设计要点：

1. **书是真书**：书目来自 ``scripts/catalogue.py`` 的 200 本真实经典（书名、作者为事实元数据），
   不再用「从入门到精通 XX 讲义」这类模板拼装；文学占 30%（小说/散文/童话/诗歌）;
2. **不伪造 ISBN**：精选书目版本众多，统一留空（字段允许 NULL）；按 ISBN 查重走采集链路；
3. **可复现**：随机种子固定（``--seed``，默认 42），重复执行结果一致；
4. **有协同过滤信号**：每个用户有 1-2 个偏好分类，70% 的评分来自偏好分类，
   这样 ItemCF 能算出真实的物品相似度，而不是随机噪声；
5. **含冷启动用户**：约 30% 用户只有 0-2 条评分，用于验证热门榜兜底；
6. 评分走 ``bulk_create``（不触发信号），之后统一重算图书评分汇总并清理热门榜缓存；
7. ``--reset`` 会把采集原始条目置回「待清洗」，随后 ``manage.py clean_books --all`` 即可从
   已抓取的 payload 回放入库，不需要重新联网。
"""

from __future__ import annotations

import argparse
import os
import random
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent   # backend/
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.core.cache import cache  # noqa: E402

from apps.analytics.services.cache import bump_version  # noqa: E402
from apps.books.models import Book, Category, Tag  # noqa: E402
from apps.crawler.models import CrawlRawBook  # noqa: E402
from apps.users.models import Comment, Favorite, Rating  # noqa: E402
from catalogue import CATALOGUE, CATALOGUE_TAGS, BookSpec  # noqa: E402
from config.cache_keys import book_hot_key  # noqa: E402

User = get_user_model()

# --------------------------------------------------------------------------- 素材池
# 分类顺序从书单推导（文学排最前），保证 Category 的 id 顺序与书单展示一致
CATEGORY_ORDER: tuple[str, ...] = tuple(dict.fromkeys(spec[2] for spec in CATALOGUE))

SURNAMES = ["王", "李", "张", "刘", "陈", "杨", "赵", "黄", "周", "吴", "徐", "孙", "马", "朱", "胡"]
GIVEN_NAMES = ["伟", "芳", "娜", "敏", "静", "磊", "洋", "勇", "艳", "杰", "涛", "明", "超", "秀", "霞"]

COMMENT_TEMPLATES = [
    "结构清晰，适合系统性补基础。",
    "例子偏少，理论讲得比较透彻。",
    "翻译质量一般，但内容值得一读。",
    "读第二遍才体会到好处，推荐给同专业的同学。",
    "章节安排合理，第 5 章讲得最好。",
    "作为入门书非常合适，读完能建立整体框架。",
    "内容有点老，不过核心方法仍然适用。",
    "书很厚，建议按需挑章节看。",
]


# --------------------------------------------------------------------------- 清理
def reset_data() -> None:
    """清空业务数据（保留超级用户账号），并把采集原始条目置回「待清洗」。

    采集的 ``payload`` 全部保留，重置后跑一次 ``manage.py clean_books --all`` 即可
    从原始 JSON 回放入库，不用重新联网。
    """
    print("[reset] 清空评分/评论/收藏/图书/分类/标签与普通用户 ...")
    Rating.objects.all().delete()
    Comment.objects.all().delete()
    Favorite.objects.all().delete()
    Book.objects.all().delete()
    Tag.objects.all().delete()
    Category.objects.all().delete()
    User.objects.filter(is_superuser=False).delete()
    # 图书删除后 CrawlRawBook.book 由 SET_NULL 置空，这里把状态也退回待清洗，避免「历史 imported 但书没了」
    reset_raws = CrawlRawBook.objects.update(
        book=None,
        status=CrawlRawBook.STATUS_PENDING,
        imported_at=None,
        notes=[],
    )
    cache.delete(book_hot_key())
    if reset_raws:
        print(f"[reset] 采集原始条目 {reset_raws} 条已置回待清洗（可 clean_books 回放）")


# --------------------------------------------------------------------------- 生成
def create_categories_and_tags() -> tuple[dict[str, Category], dict[str, Tag]]:
    """创建分类与标签，返回 ``(分类字典, 标签字典)``。"""
    categories: dict[str, Category] = {}
    for name in CATEGORY_ORDER:
        category, _ = Category.objects.get_or_create(name=name)
        categories[name] = category

    tag_map: dict[str, Tag] = {}
    for name in CATALOGUE_TAGS:
        tag, _ = Tag.objects.get_or_create(name=name)
        tag_map[name] = tag
    print(f"[data] 分类 {len(categories)} 个、标签 {len(tag_map)} 个")
    return categories, tag_map


def pick_specs(book_count: int, rng: random.Random) -> list[BookSpec]:
    """按分类比例从书单里抽样，``book_count`` 小于 200 时各分类同步缩水。

    抽样用固定随机种子，保证 ``--seed`` 相同则结果一致；默认 200 本即整份书单。
    """
    if book_count >= len(CATALOGUE):
        return list(CATALOGUE)

    remaining = book_count
    pools: dict[str, list[BookSpec]] = {}
    for name in CATEGORY_ORDER:
        pools[name] = [spec for spec in CATALOGUE if spec[2] == name]

    total = len(CATALOGUE)
    quotas: dict[str, int] = {}
    for name, pool in pools.items():
        quotas[name] = max(1, int(book_count * len(pool) / total))
    # 四舍五入后的差额补给「小数部分最大」的分类
    while sum(quotas.values()) < book_count:
        name = max(pools, key=lambda key: book_count * len(pools[key]) / total - quotas[key])
        quotas[name] += 1
    while sum(quotas.values()) > book_count:
        name = max((key for key in pools if quotas[key] > 1), key=lambda key: quotas[key])
        quotas[name] -= 1

    picked: list[BookSpec] = []
    for name, pool in pools.items():
        picked.extend(rng.sample(pool, k=min(quotas[name], len(pool))))
    print(f"[data] 书单抽样 {len(picked)} 本（{', '.join(f'{k} {v}' for k, v in quotas.items())}）")
    return picked


def create_books(book_count: int, rng: random.Random) -> list[Book]:
    """按真实书单批量创建图书并挂分类、标签（M2M 走 through 表批量写入）。"""
    categories, tag_map = create_categories_and_tags()
    specs = pick_specs(book_count, rng)

    books: list[Book] = []
    for title, author, category_name, tag_names, description in specs:
        books.append(
            Book(
                title=title,
                author=author,
                isbn=None,                              # 不伪造 ISBN，字段允许 NULL
                cover_url="",                           # 不用随机风景图冒充书封，前端按书名/分类生成文字封面
                description=description,
                category=categories[category_name],
            )
        )

    Book.objects.bulk_create(books, batch_size=200)

    through = Book.tags.through
    links: list[Any] = []
    for book, spec in zip(books, specs, strict=True):
        for tag_name in spec[3]:
            links.append(through(book_id=book.pk, tag_id=tag_map[tag_name].pk))
    through.objects.bulk_create(links, batch_size=500, ignore_conflicts=True)

    print(f"[data] 图书 {len(books)} 本（含分类与标签）")
    return list(Book.objects.all())


def create_users(user_count: int, rng: random.Random) -> list[Any]:
    """创建测试用户（用户名 ``user001`` 起，密码统一 ``pass123456``）。"""
    users: list[Any] = []
    for index in range(1, user_count + 1):
        username = f"user{index:03d}"
        if User.objects.filter(username=username).exists():
            users.append(User.objects.get(username=username))
            continue
        users.append(
            User.objects.create_user(
                username=username,
                password="pass123456",
                email=f"{username}@example.com",
                nickname=f"{rng.choice(SURNAMES)}{rng.choice(GIVEN_NAMES)}",
                bio="图书推荐系统测试账号",
            )
        )
    print(f"[data] 用户 {len(users)} 个（密码统一 pass123456）")
    return users


def create_ratings(users: list[Any], books: list[Book], rng: random.Random) -> int:
    """按"用户偏好分类"生成评分，约 30% 用户保持稀疏（冷启动）。"""
    score_weights = [0.03, 0.07, 0.15, 0.40, 0.35]        # 1-5 星权重，偏正面
    scores = [1, 2, 3, 4, 5]

    by_category: dict[str, list[Book]] = {}
    for book in books:
        category_name = book.category.name if book.category_id else "综合"
        by_category.setdefault(category_name, []).append(book)

    rows: list[Rating] = []
    for user in users:
        roll = rng.random()
        if roll < 0.30:                                    # 冷启动：0-2 条
            count = rng.choice([0, 0, 1, 2])
        elif roll < 0.85:                                  # 普通用户：3-15 条
            count = rng.randint(3, 15)
        else:                                              # 重度用户：16-35 条
            count = rng.randint(16, 35)

        preferred = rng.sample(list(by_category.keys()), k=rng.randint(1, 2))
        picked: set[int] = set()
        while len(picked) < min(count, len(books)):
            pool = by_category[rng.choice(preferred)] if rng.random() < 0.7 else books
            book = rng.choice(pool)
            if book.pk in picked:
                continue
            picked.add(book.pk)
            rows.append(
                Rating(
                    user=user,
                    book=book,
                    score=rng.choices(scores, weights=score_weights, k=1)[0],
                )
            )

    Rating.objects.bulk_create(rows, batch_size=500)
    print(f"[data] 评分 {len(rows)} 条")
    return len(rows)


def create_comments_and_favorites(users: list[Any], rng: random.Random) -> tuple[int, int]:
    """给部分评分补充评论，给部分用户生成收藏。"""
    ratings = list(Rating.objects.select_related("book", "user"))
    comments: list[Comment] = []
    for rating in ratings:
        if rng.random() < 0.02:                            # 约 2% 的评分带评论
            comments.append(
                Comment(user=rating.user, book=rating.book, content=rng.choice(COMMENT_TEMPLATES))
            )
    Comment.objects.bulk_create(comments, batch_size=200)

    books = list(Book.objects.all())
    favorites: list[Any] = []
    through = Favorite
    for user in users:
        if rng.random() < 0.2:                             # 约 20% 用户有收藏
            for book in rng.sample(books, k=min(rng.randint(1, 3), len(books))):
                favorites.append(through(user=user, book=book))
    Favorite.objects.bulk_create(favorites, batch_size=200, ignore_conflicts=True)

    print(f"[data] 评论 {len(comments)} 条、收藏 {len(favorites)} 条")
    return len(comments), len(favorites)


def refresh_books(books: list[Book]) -> None:
    """bulk_create 跳过了信号，这里统一重算评分汇总、清理热门榜与洞察缓存。"""
    for book in books:
        book.refresh_rating_summary()
    cache.delete(book_hot_key())
    bump_version()                                     # 洞察面板按版本号整体失效
    print(f"[data] 已重算 {len(books)} 本书的评分汇总，并清理热门榜 / 洞察缓存")


def ensure_admin() -> None:
    """确保存在后台管理员（admin / admin123456），方便直接看 Admin。"""
    if User.objects.filter(username="admin").exists():
        print("[data] 管理员 admin 已存在，跳过")
        return
    User.objects.create_superuser(
        username="admin",
        password="admin123456",
        email="admin@example.com",
        nickname="管理员",
    )
    print("[data] 已创建后台管理员 admin / admin123456")


def main() -> None:
    """解析参数并依次执行各步骤。"""
    parser = argparse.ArgumentParser(description="生成图书推荐系统的 mock 数据")
    parser.add_argument("--books", type=int, default=200, help="图书数量（默认 200）")
    parser.add_argument("--users", type=int, default=50, help="用户数量（默认 50）")
    parser.add_argument("--seed", type=int, default=42, help="随机种子（默认 42）")
    parser.add_argument("--reset", action="store_true", help="先清空业务数据")
    args = parser.parse_args()

    rng = random.Random(args.seed)

    if args.reset:
        reset_data()

    books = create_books(args.books, rng)
    distribution = "、".join(
        f"{name} {sum(1 for book in books if book.category and book.category.name == name)}"
        for name in CATEGORY_ORDER
    )
    print(f"[data] 分类分布：{distribution}")
    users = create_users(args.users, rng)
    create_ratings(users, books, rng)
    create_comments_and_favorites(users, rng)
    refresh_books(books)
    ensure_admin()

    print("\n=== 完成 ===")
    print(f"图书 {Book.objects.count()} 本 / 用户 {User.objects.count()} 人 / "
          f"评分 {Rating.objects.count()} 条 / 评论 {Comment.objects.count()} 条 / "
          f"收藏 {Favorite.objects.count()} 条")
    print("测试账号：user001 / pass123456    后台：admin / admin123456")


if __name__ == "__main__":
    main()
