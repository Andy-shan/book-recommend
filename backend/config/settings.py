"""Django 配置。

所有可变项从 ``backend/.env`` 读取（django-environ），代码里不写死：

- 数据库：``DATABASE_URL``（默认 SQLite，改成 ``postgres://...`` 即切 PostgreSQL）
- 缓存：``REDIS_URL``（django-redis）
- 跨域：``CORS_ALLOWED_ORIGINS``
- 各类 TTL：``BOOK_DETAIL_CACHE_TTL`` / ``BOOK_HOT_CACHE_TTL`` / ``REC_CACHE_TTL``

算法超参（K、相似度阈值、推荐条数）见 ``apps/recommend/constants.py``，
与 Django 配置解耦，方便单元测试。
"""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

import environ

# backend/ 目录
BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, True),
    ALLOWED_HOSTS=(list, ["127.0.0.1", "localhost"]),
    CORS_ALLOWED_ORIGINS=(list, ["http://localhost:5173", "http://127.0.0.1:5173"]),
    ACCESS_TOKEN_LIFETIME_MINUTES=(int, 60),
    REFRESH_TOKEN_LIFETIME_DAYS=(int, 7),
    BOOK_DETAIL_CACHE_TTL=(int, 3600),
    BOOK_HOT_CACHE_TTL=(int, 1800),
    REC_CACHE_TTL=(int, 86400),
    CACHE_IGNORE_EXCEPTIONS=(bool, True),
    CACHE_BACKEND=(str, "redis"),
    TZ=(str, "Asia/Shanghai"),
    # 采集：限速间隔（秒）、单请求超时、对 429/5xx 的重试次数
    CRAWLER_REQUEST_INTERVAL=(float, 1.0),
    CRAWLER_TIMEOUT=(float, 15.0),
    CRAWLER_MAX_RETRIES=(int, 2),
    ANALYTICS_CACHE_TTL=(int, 600),
)

# .env 不存在时静默跳过，直接用上面声明的默认值（保证"一键启动"）
ENV_FILE = BASE_DIR / ".env"
if ENV_FILE.exists():
    environ.Env.read_env(str(ENV_FILE))

# --------------------------------------------------------------------------- 基础
SECRET_KEY = env("SECRET_KEY", default="django-insecure-dev-only-change-me-in-production")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

# --------------------------------------------------------------------------- 应用
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # 第三方
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",
    "corsheaders",
    "django_filters",
    # 业务
    "apps.users.apps.UsersConfig",
    "apps.books.apps.BooksConfig",
    "apps.recommend.apps.RecommendConfig",
    "apps.crawler.apps.CrawlerConfig",
    "apps.analytics.apps.AnalyticsConfig",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",   # 必须尽量靠前，且要在 CommonMiddleware 之前
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# --------------------------------------------------------------------------- 数据库
DATABASES = {"default": env.db("DATABASE_URL", default="sqlite:///db.sqlite3")}

if DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3":
    # SQLite 的相对路径按 backend/ 解析，避免受启动时工作目录影响
    name = str(DATABASES["default"].get("NAME") or "db.sqlite3")
    if not os.path.isabs(name):
        DATABASES["default"]["NAME"] = str(BASE_DIR / name)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --------------------------------------------------------------------------- 用户
AUTH_USER_MODEL = "users.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --------------------------------------------------------------------------- 缓存（Redis）
REDIS_URL = env("REDIS_URL", default="redis://127.0.0.1:6379/0")

# 缓存后端开关：
# - redis（默认）：生产 / 本地已装 Redis 或 docker compose 时使用
# - locmem：本机没有 Redis 时的降级方案，语义完全一致（django cache API），
#   只是进程内存储，重启即失效、不可跨进程共享
CACHE_BACKEND = env("CACHE_BACKEND", default="redis")

if CACHE_BACKEND == "locmem":
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "bookrec-locmem",
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": REDIS_URL,
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
                # 开发环境允许 Redis 未启动：缓存读写静默失败，业务自动降级为"直接查库"
                "IGNORE_EXCEPTIONS": env("CACHE_IGNORE_EXCEPTIONS"),
            },
            "TIMEOUT": 300,
        }
    }

# 缓存 TTL（秒）
BOOK_DETAIL_CACHE_TTL = env("BOOK_DETAIL_CACHE_TTL")
BOOK_HOT_CACHE_TTL = env("BOOK_HOT_CACHE_TTL")
REC_CACHE_TTL = env("REC_CACHE_TTL")

# --------------------------------------------------------------------------- 采集（crawler）
# UA 里留联系方式是公开 API 的常见礼貌约定（Crossref/OpenAlex 都支持 mailto）
CRAWLER_USER_AGENT = env(
    "CRAWLER_USER_AGENT",
    default="BookRecCrawler/1.0 (+https://example.com/bookrec; dev@example.com)",
)
CRAWLER_CONTACT_EMAIL = env("CRAWLER_CONTACT_EMAIL", default="dev@example.com")
CRAWLER_REQUEST_INTERVAL = env("CRAWLER_REQUEST_INTERVAL")   # 同域名最小请求间隔（秒）
CRAWLER_TIMEOUT = env("CRAWLER_TIMEOUT")                     # 单请求超时（秒）
CRAWLER_MAX_RETRIES = env("CRAWLER_MAX_RETRIES")             # 429/5xx 重试次数

# --------------------------------------------------------------------------- 数据挖掘
# 聚合结果（评分分布、标签共现、相似书对…）缓存 TTL，评分变化会按版本号整体失效
ANALYTICS_CACHE_TTL = env("ANALYTICS_CACHE_TTL")

# --------------------------------------------------------------------------- DRF
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ),
    "DEFAULT_PAGINATION_CLASS": "config.pagination.StandardPagination",
    "PAGE_SIZE": 10,
    "EXCEPTION_HANDLER": "config.exceptions.custom_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
    "DATETIME_FORMAT": "%Y-%m-%d %H:%M:%S",
}

# --------------------------------------------------------------------------- JWT
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env("ACCESS_TOKEN_LIFETIME_MINUTES")),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env("REFRESH_TOKEN_LIFETIME_DAYS")),
    "ROTATE_REFRESH_TOKENS": False,
    "BLACKLIST_AFTER_ROTATION": False,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# --------------------------------------------------------------------------- 文档
SPECTACULAR_SETTINGS = {
    "TITLE": "图书推荐系统 API",
    "DESCRIPTION": (
        "图书推荐系统后端接口。\n\n"
        "**鉴权**：登录/注册获取 `access` 后，请求头带 `Authorization: Bearer <access>`。\n\n"
        "**分页**：`?page=&page_size=`，返回 `{count, results}`。\n\n"
        "**错误体**：`{code, message, detail}`。"
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": "/api",
    "TAGS": [
        {"name": "auth", "description": "注册 / 登录 / 刷新"},
        {"name": "books", "description": "图书、分类、标签、热门榜"},
        {"name": "recommend", "description": "个性化推荐"},
        {"name": "users", "description": "个人资料、评分、评论、收藏"},
        {"name": "crawler", "description": "数据采集与清洗（仅管理员）"},
        {"name": "analytics", "description": "数据挖掘与可视化（公开只读）"},
    ],
}

# --------------------------------------------------------------------------- CORS
CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")
CORS_ALLOW_CREDENTIALS = False          # JWT 走请求头，不需要携带 Cookie
CORS_ALLOW_HEADERS = [
    "accept",
    "authorization",
    "content-type",
    "user-agent",
    "x-csrftoken",
    "x-requested-with",
]

# --------------------------------------------------------------------------- 国际化
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = env("TZ")
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------------- 静态文件
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# --------------------------------------------------------------------------- Celery（异步预留）
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 300
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"

# --------------------------------------------------------------------------- 日志
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "[{asctime}] {levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "apps": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django.db.backends": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}
