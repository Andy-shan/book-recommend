# 图书推荐系统（Book Recommend）

一个可本地一键启动的图书推荐系统：Django 4.2 + DRF 提供 API 与推荐算法，Vue 3 + Vite + TypeScript 提供前端，
数据链路覆盖「互联网采集 → 清洗 → 入库 → 挖掘 → Web 可视化」。

- 推荐算法：ItemCF（余弦相似度）+ 贝叶斯热门榜冷启动，推荐结果带 `reason` 可解释字段
- 缓存：Redis（`rec:user:{id}` / `book:hot` / `book:detail:{id}` / `analytics:v{n}:*`），无 Redis 时自动降级 locmem
- 采集：Crossref / OpenAlex / 本地 CSV，限速 + robots 校验，不绕过任何站点反爬
- 可视化：`/analytics` 页用 ECharts 呈现评分分布、分类结构、标签共现、用户分层、相似书对

---

## 1. 环境要求

| 依赖 | 版本 | 必需 | 说明 |
| --- | --- | --- | --- |
| Python | 3.11+（本项目在 3.12.10 验证） | 是 | 后端 |
| Node.js | 18+（本项目在 22.23.2 验证） | 是 | 前端，npm 10+ |
| SQLite | 随 Python 自带 | 是 | 默认数据库，零配置 |
| Docker | 任意版本（含 Compose v2） | 否 | 仅在需要 PostgreSQL 14 + Redis 7 时使用 |
| Redis | 7.x | 否 | 不装也能跑（缓存降级为进程内 locmem） |

> 前端依赖走 npm 官方源；国内网络慢可先 `npm config set registry https://registry.npmmirror.com`。

---

## 2. 目录结构

```
book-recommend/
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── .env.example            # 复制为 .env
│   ├── pytest.ini
│   ├── config/                 # settings / urls / asgi / wsgi / celery / cache_keys
│   ├── apps/
│   │   ├── users/              # 用户、JWT、评分、评论、收藏
│   │   ├── books/              # 图书、分类、标签
│   │   ├── recommend/          # ItemCF、热门榜、推荐缓存与接口
│   │   ├── crawler/            # Crossref / OpenAlex / CSV 采集 + 清洗 + 导入
│   │   └── analytics/          # 统计分析、相似书对、面板缓存
│   └── scripts/
│       ├── catalogue.py        # 200 本真实经典书目（文学占 30%）
│       ├── seed_data.py        # 按书单灌 200 本书 / 50 用户 / 评分
│       └── sample_books.csv    # 采集演示用脏数据样例
├── frontend/
│   ├── package.json
│   ├── vite.config.ts          # 5173，/api 与 /admin 代理到 8000
│   └── src/
│       ├── api/                # axios 封装 + 各模块 API
│       ├── stores/             # Pinia
│       ├── router/
│       ├── views/              # 首页 / 列表 / 详情 / 推荐 / 我的 / 登录 / 注册 / 数据洞察
│       ├── components/
│       ├── plugins/            # ECharts 按需注册
│       └── main.ts
├── docs/                       # 每一步的实现文档（01~09）
├── docker-compose.yml          # PostgreSQL 14 + Redis 7
├── dev.ps1                     # Windows 一键启动脚本
└── README.md
```

---

## 3. 从零启动（不使用 Docker，最快路径）

### 3.1 后端

```powershell
cd D:\个人\图书推荐\backend

# 1) 建虚拟环境并装依赖
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2) 准备环境变量（默认 SQLite + locmem，开箱即用）
Copy-Item .env.example .env

# 3) 建表 + 灌数据（200 本真实书目 / 50 用户 / 约 440 条模拟评分）
python manage.py migrate
python scripts\seed_data.py

# 4) 起服务
python manage.py runserver 127.0.0.1:8000
```

> 如果之前已经跑过 `seed_data.py --reset`，接着执行 `python manage.py clean_books --all`，
> 可把已抓取的 40 条采集记录从原始 payload 回放入库（不联网）。
> 注意：`CACHE_BACKEND=locmem` 是进程内缓存，**改完数据要重启后端**，否则热门榜会读到旧缓存。

macOS / Linux 把 `.\.venv\Scripts\Activate.ps1` 换成 `source .venv/bin/activate` 即可，其余相同。

### 3.2 前端（另开一个终端）

```powershell
cd D:\个人\图书推荐\frontend
npm install
Copy-Item .env.example .env      # VITE_API_BASE=/api，走 Vite 代理
npm run dev
```

打开 http://localhost:5173 。

### 3.3 一键启动（Windows）

```powershell
cd D:\个人\图书推荐
.\dev.ps1              # 起后端 + 前端并打开浏览器
.\dev.ps1 -NoBrowser   # 只启动
.\dev.ps1 -Stop        # 停掉 8000 / 5173
```

脚本只做三件事：检查 `.venv` 与 `node_modules`、后台拉起两个进程、等端口 listen 后打印地址。不检查也不修改任何配置。

### 3.4 使用 Docker 起 PostgreSQL + Redis（可选）

```powershell
cd D:\个人\图书推荐
docker compose up -d
docker compose ps          # 两个服务都 healthy 再继续
```

然后把 `backend\.env` 改三行：

```ini
DATABASE_URL=postgres://bookrec:bookrec_dev_pwd@127.0.0.1:5432/bookrec
CACHE_BACKEND=redis
REDIS_URL=redis://127.0.0.1:6379/0
```

再执行 `python manage.py migrate` 与 `python scripts\seed_data.py`（PG 是空库，必须重新初始化）。
想切回零配置模式，把 `DATABASE_URL` 改回 `sqlite:///db.sqlite3`、`CACHE_BACKEND=locmem` 即可，代码零改动。

---

## 4. 环境变量

全部在 `backend/.env`（模板 `backend/.env.example`），用 `django-environ` 读取。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `SECRET_KEY` | 开发用固定串 | 上线必须替换 |
| `DEBUG` | `True` | 生产置 `False` |
| `ALLOWED_HOSTS` | `127.0.0.1,localhost` | 生产加域名 |
| `TZ` | `Asia/Shanghai` | 时区 |
| `DATABASE_URL` | `sqlite:///db.sqlite3` | 支持 `postgres://user:pass@host:5432/db` |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` | 缓存 + 推荐结果 |
| `CELERY_BROKER_URL` | `redis://127.0.0.1:6379/1` | Celery 预留，默认不启用 |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | 前端开发地址 |
| `ACCESS_TOKEN_LIFETIME_MINUTES` | `60` | JWT access 有效期 |
| `REFRESH_TOKEN_LIFETIME_DAYS` | `7` | refresh 有效期 |
| `BOOK_DETAIL_CACHE_TTL` | `3600` | 图书详情缓存 |
| `BOOK_HOT_CACHE_TTL` | `1800` | 热门榜缓存 |
| `REC_CACHE_TTL` | `86400` | 个性化推荐缓存 |
| `CACHE_IGNORE_EXCEPTIONS` | `True` | Redis 挂了不报错，仅缓存失效 |
| `CACHE_BACKEND` | `redis` | `locmem` = 进程内缓存（无 Redis 的本地方案） |
| `ANALYTICS_CACHE_TTL` | `600` | 数据洞察面板缓存 |
| `CRAWLER_USER_AGENT` | `BookRecCrawler/1.0 (...)` | 采集 UA，公开 API 建议带联系方式 |
| `CRAWLER_CONTACT_EMAIL` | `dev@example.com` | 传给 Crossref / OpenAlex 的 mailto |
| `CRAWLER_REQUEST_INTERVAL` | `1.0` | 同域最小请求间隔（秒） |
| `CRAWLER_TIMEOUT` / `CRAWLER_MAX_RETRIES` | `15.0` / `2` | 超时与重试 |

前端只有 `VITE_API_BASE`（默认 `/api`，走 Vite 代理；直连后端可写 `http://127.0.0.1:8000/api`）。

---

## 5. 账号与地址

| 项目 | 地址 / 账号 |
| --- | --- |
| 前端 | http://localhost:5173 |
| 后端 API | http://127.0.0.1:8000/api/ |
| Swagger | http://127.0.0.1:8000/api/schema/swagger-ui/ |
| ReDoc | http://127.0.0.1:8000/api/schema/redoc/ |
| Django Admin | http://127.0.0.1:8000/admin/ ，`admin` / `admin123456` |
| 测试用户 | `user001` … `user050`，密码统一 `pass123456` |

> 上述账号由 `seed_data.py` 生成，仅用于本地演示，**上线前必须改密码并替换 `SECRET_KEY`**。

---

## 6. API 一览

| 模块 | 端点 |
| --- | --- |
| 鉴权 | `POST /api/auth/register/`、`/auth/login/`、`/auth/refresh/`、`/auth/logout/` |
| 用户 | `GET/PATCH /api/me/`、`GET /api/me/summary/` |
| 图书 | `GET /api/books/`（`page`、`page_size`、`search`、`category`、`tag`、`min_rating`、`ordering`）、`GET /api/books/{id}/`、`GET /api/books/hot/?limit=` |
| 分类/标签 | `GET /api/categories/`、`GET /api/tags/` |
| 行为 | `GET/POST /api/ratings/`、`GET/POST /api/comments/`、`GET/POST /api/favorites/`、`DELETE /api/favorites/{book_id}/` |
| 推荐 | `GET /api/recommend/?limit=10` → `{count, results, strategy, cached}` |
| 采集（仅管理员） | `/api/crawler/jobs/`、`/api/crawler/raws/`、`/api/crawler/stats/` |
| 洞察（公开只读） | `/api/analytics/dashboard/` 及 `overview`、`rating-distribution`、`category-distribution`、`tag-cooccurrence`、`user-segments`、`similar-pairs`、`top-books` |

统一约定：前缀 `/api/`；分页返回 `{count, results}`（`?page=&page_size=`）；错误返回 `{code, message, detail}`；JWT 用 `Authorization: Bearer <access>`。

---

## 7. 推荐算法说明

### 7.1 冷启动：贝叶斯热门榜

按 `(avg_rating × n + C × m) / (n + C)` 加权（`C` 为置信人数、`m` 为全局均分），避免「1 人打 5 星」冲榜。缓存 `book:hot`，TTL 30 分钟；评分变化时信号里主动失效。

### 7.2 个性化：ItemCF（余弦相似度）

对「用户 × 图书」评分矩阵按图书列做余弦相似度：

```
sim(i, j) = Σ_u r(u,i)·r(u,j) / (√Σ_u r(u,i)² · √Σ_u r(u,j)²)
```

1. 取目标用户评过分的图书，找每本的 Top-K 邻居（`ITEMCF_NEIGHBOR_K=30`，相似度阈值 `ITEMCF_MIN_SIM=0.1`）；
2. 用「邻居相似度 × 该用户对已评图书的评分」累加，得到候选书打分，剔除已评过的；
3. 取 TopN，`reason` 记录最强的那条邻居证据：`因为你给《X》打了 5 星，这本和它相似度 0.62`；
4. 评分不足（< 3 条）或结果为空时 fallback 到热门榜，`strategy` 字段标明 `itemcf` / `hot`。

超参集中在 `apps/recommend/constants.py`，算法纯函数在 `apps/recommend/services/itemcf.py`（numpy 实现，有 pytest 覆盖）。

### 7.3 缓存链路

```
GET /api/recommend/
  → 读 Redis rec:user:{id}（TTL 24h，命中则 cached=true）
  → 未命中：查评分 → ItemCF 计算 → 写回 Redis → 返回
评分/评论/收藏变更 → 信号 → 失效该用户推荐 key + 图书详情 + 热门榜 + 洞察面板版本号 +1
```

---

## 8. 数据采集与清洗

```powershell
cd backend
# 公开 API（无需 key）
python manage.py crawl_books --source crossref --query "machine learning" --rows 20
python manage.py crawl_books --source openalex --query "data science" --rows 10

# 本地 CSV（豆瓣导出数据请走这条，不要直接爬豆瓣）
python manage.py crawl_books --source csv --file scripts\sample_books.csv

# 只清洗已抓取的原始记录，不重新请求
python manage.py clean_books --job 2
python manage.py clean_books --all --dry-run
```

- **合规边界**：豆瓣 `/subject/` 在站点 robots 中受限，本项目**不做任何反爬绕过**（不伪造 UA、不代理轮换、不破验证码）。需要豆瓣数据时请自己导出 CSV，用 `--source csv` 导入。
- 抓取层 `PoliteHttpClient`：先校验 robots（401/403 视为全站禁止，404 视为允许），同域 1 秒限速，429/5xx 指数退避并尊重 `Retry-After`，UA 可配置且带联系方式。
- 清洗 `services/cleaner.py` 是纯函数：NFKC 归一 + 去零宽字符、剥 HTML、ISBN-10/13 校验位、作者归一、书名指纹去重、10/100 分制评分映射到 1–5、按关键词猜分类、生成标签。
- 导入 `services/importer.py`：ISBN 优先、其次「书名 + 作者」查重，重复记 `duplicate`、无效记 `invalid`，可 `--dry-run`。
- 所有原始记录落 `CrawlRawBook`，任务状态落 `CrawlJob`，可在 Admin 里逐条核对。

**重要声明**：`seed_data.py` 灌入的书名与作者是**真实经典书目的元数据**（来自 `scripts/catalogue.py`，
文学 30%：小说/散文/童话/诗歌），简介为项目自写概述、ISBN 留空不伪造；但**评分、评论、收藏全部是模拟数据**，
不代表任何真实站点的评分，请勿当作豆瓣评分使用。封面不写随机图：`cover_url` 留空，由前端 `BookCover.vue`
按书名/作者/分类生成版式文字封面（有真实封面地址时自动改为显示图片）。

---

## 9. 数据可视化

访问 `/analytics`（无需登录，数据公开只读）：

| 图表 | 口径 |
| --- | --- |
| 评分分布 | 1–5 星条数与占比 |
| 用户分层 | 0 / 1–5 / 6–20 / >20 条评分四层，对应冷启动与 ItemCF 策略 |
| 分类图书占比 | 各分类入库本数（含「未分类」会显式暴露） |
| 各分类平均评分 | 按评分条数加权：`Σ评分 / Σ评分人数` |
| 标签共现热力图 | 同时带两个标签的图书数，对角线为标签自身图书数 |
| 高相似书对 | 余弦相似度 TopN，要求 ≥ 3 个共同评分用户（过滤「1 人共评即 100%」噪声） |
| 高分口碑榜 | ≥ 3 人评分，按平均分降序 |

后端整份面板缓存 10 分钟，评分变动按「版本号 +1」整体失效；前端 ECharts 按需引入（只注册 bar / pie / heatmap）。

---

## 10. 测试

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe -m pytest -q          # 45 passed
.\.venv\Scripts\python.exe manage.py spectacular --validate

cd ..\frontend
npx vue-tsc --noEmit
npm run build
```

覆盖：ItemCF 核心函数、推荐接口缓存与降级、图书/用户接口契约、采集清洗与导入、洞察指标计算。

---

## 11. 常见问题

| 现象 | 原因 / 处理 |
| --- | --- |
| 启动报 `SECRET_KEY` 缺失 | 忘了 `Copy-Item .env.example .env` |
| 接口 500 且日志有 Redis 连接错误 | 没装 Redis 但 `CACHE_BACKEND=redis`：改成 `locmem`，或 `docker compose up -d redis` |
| `127.0.0.1:5173` 打不开、`localhost` 能开 | Vite 默认只监听 `::1`；本项目已在 `vite.config.ts` 设 `host: true`，若改动过请恢复 |
| 前端请求 404 | `VITE_API_BASE` 写错或后端没起；检查 8000 端口与 Vite 代理 |
| 推荐页 401 | 该页需要登录（路由守卫），先登录 `user001 / pass123456` |
| 端口被占 | `.\dev.ps1 -Stop`，或改 `runserver` 端口 + `vite.config.ts` 代理 |
| 采集提示网络超时 | 本机可能无法访问该 API（如 openlibrary）；Crossref / OpenAlex 一般可用，或改用 `--source csv` |
| 装了 Docker 后迁移报 `relation does not exist` | PG 是新库，需重新 `migrate` + `seed_data.py` |

---

## 12. 安全与上线提醒

- `DEBUG=False`、换 `SECRET_KEY`、`ALLOWED_HOSTS` 收窄、`CORS_ALLOWED_ORIGINS` 去掉 localhost；
- Admin 弱密码只用于本地演示；
- `CACHE_IGNORE_EXCEPTIONS` 生产建议关掉，让缓存故障暴露出来；
- 采集遵守目标站点 robots 与服务条款，控制频率，勿用于商业抓取。

文档按步骤拆分在 `docs/`，第 8 步（挖掘与可视化）与第 9 步（部署验收）分别见 `docs/08-数据挖掘与可视化.md`、`docs/09-交付与验收清单.md`。

---

## 13. 版本管理与远程仓库

- 本地仓库分支 `main`，远程为**私有**仓库：<https://github.com/Andy-shan/book-recommend>（默认分支 `main`）。
- 换机器克隆（需先登录有权限的 GitHub 账号）：

```powershell
git clone https://github.com/Andy-shan/book-recommend.git
cd book-recommend
```

- 日常提交与推送：

```powershell
git add -A
git commit -m "feat: 说明本次改动"
git push
```

- 本机访问 GitHub 需要代理：仓库里已设 `http.proxy=http://127.0.0.1:7897`（Clash Verge 的默认端口），推送前确认代理已启动。
- 凭据由 Git Credential Manager 存入 Windows 凭据管理器，**没有**写进 `.git/config`；如需撤销授权，到 GitHub 的 Settings → Applications 移除 “GitHub CLI”。
- `.gitignore` 已排除 `.venv`、`node_modules`、`dist`、`db.sqlite3`、`.env`、`.vite` 等本地文件，数据库与密钥不会进仓库。
