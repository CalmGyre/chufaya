# 「出发鸭」技术架构设计文档（Architecture）

> **文档状态**：初版定稿 v1.0  
> **创建日期**：2026-12-09  
> **关联需求**：[docs/PRD.md](./PRD.md)（MVP v1.0）  
> **设计原则**：简洁、主流、低运维成本、方便单人开发维护与单机容器化部署。

---

## 1. 技术选型与总体架构

### 1.1 核心技术栈总览

| 层级 | 选型 | 版本建议 | 选型理由 |
| --- | --- | --- | --- |
| **移动端** | **Uni-app**（Vue 3 + TypeScript + Vite） | Vue 3.4+ / Vite 5 | 符合既定约束，打包 Android/iOS 原生 App；配合 Pinia 管理登录态与上传队列，搭配 `uview-plus` 或 `wot-design-uni` 快速构建移动端 UI |
| **端侧能力** | uni-app App 原生插件 / Plus API + `exifr` | - | 支持系统相册多选、相机拍照、原图 EXIF 读取、端侧图片压缩（缩略图 + 展示图）与本地 SQLite/Storage 离线上传队列 |
| **地图与 LBS** | **高德地图（AMap）** | App SDK + Web Service API | 国内 POI 精度高、Uni-app 原生 `map` 组件开箱支持高德；统一使用 **GCJ-02** 坐标系，Web Service 逆地理编码/POI 搜索由后端代理并缓存 |
| **后端框架** | **Python + FastAPI** | Python 3.11+ / FastAPI 0.115+ | 异步高性能、类型注解驱动、自动生成 OpenAPI/Swagger 文档，单人全栈联调效率极高 |
| **ORM 与迁移** | **SQLAlchemy 2.0 (Async) + Alembic** | SQLAlchemy 2.0 / aiomysql | 主流异步 MySQL 方案，模型与 Pydantic Schema 解耦清晰，Alembic 保障表结构平滑演进 |
| **关系型数据库** | **MySQL** | 8.0+ | 稳定主流，原生支持 `JSON` 字段与中文 `ngram` 全文索引（MVP 阶段无需额外引入 Elasticsearch） |
| **缓存与状态** | **Redis** | 7.x | 承载 Refresh Token 会话与黑名单、高德地理编码结果缓存、用户旅行统计缓存与登录限流 |
| **对象存储** | **S3 兼容对象存储（阿里云 OSS / 腾讯云 COS / 自建 MinIO）** | MinIO（开发/低成本单机）或 OSS（生产） | 通过标准 S3 协议（`boto3`）统一封装；客户端**预签名直传**，后端不扛图片流量，极大降低服务器带宽成本 |
| **部署运维** | **Docker + Docker Compose + Nginx** | - | 一套 `docker-compose.yml` 即可在单台 2C4G 云服务器完成全部组件部署与 HTTPS 反代 |

### 1.2 系统总体架构图

```mermaid
flowchart TB
    subgraph Client["移动端 App（Uni-app: Android / iOS）"]
        UI["页面层（8 个核心页面）"]
        Store["状态与队列（Pinia + 本地上传队列）"]
        MediaEngine["端侧媒体引擎<br/>EXIF 解析 / WGS-84→GCJ-02 / 图片压缩"]
        MapSDK["原生高德地图组件（GCJ-02）"]
        UI --> Store
        UI --> MediaEngine
        UI --> MapSDK
    end

    Nginx["Nginx（HTTPS 终结 / 反向代理 / 限流）"]

    subgraph Backend["后端服务（FastAPI + Uvicorn）"]
        API["REST API 路由层（/api/v1）"]
        AuthMid["JWT 鉴权中间件"]
        Service["业务服务层<br/>Auth / Trip / Timeline / ImportCluster / Geo / Footprint"]
        API --> AuthMid --> Service
    end

    subgraph Infra["数据与外部基础设施"]
        MySQL[("MySQL 8.0<br/>核心业务表 + ngram 检索")]
        Redis[("Redis 7<br/>Token 会话 / 地理缓存 / 统计缓存")]
        OSS[("对象存储（OSS / COS / MinIO）<br/>高清展示图 + 缩略图")]
        AMap["高德 Web Service API<br/>逆地理编码 / POI 搜索"]
    end

    Client -->|"HTTPS JSON API"| Nginx --> API
    Client -->|"预签名 URL 直传 / CDN 拉图"| OSS
    Service --> MySQL
    Service --> Redis
    Service -->|"生成预签名 URL / 异步清理"| OSS
    Service -->|"代理调用 + Redis 缓存"| AMap
```

---

## 2. 推荐目录结构（Monorepo 单仓模式）

对于单人全栈维护的 MVP 项目，推荐采用 **Monorepo 单仓结构**（前后端目录物理隔离，但共用同一 Git 仓库、文档与部署脚本），具备以下优势：
1. 一次提交即可保持文档、接口契约、后端代码与移动端调用同步；
2. 本地联调与 Docker Compose 一键启停路径统一，无需多仓切换；
3. 未来团队扩大时可按 `mobile/` 与 `backend/` 目录零成本拆仓。

```text
chufaya/                                # 项目根目录
├── docs/                               # 产品与技术文档
│   ├── PRD.md                          # 产品需求文档 v1.0
│   ├── ARCHITECTURE.md                 # 技术架构设计文档（本文档）
│   ├── API.md                          # REST API 接口契约文档
│   └── INTERACTION_LOG.md              # 研发交互记录
│
├── mobile/                             # Uni-app 移动端工程（Vue 3 + TS + Vite）
│   ├── src/
│   │   ├── pages/                      # 对应 PRD 的 8 个核心页面
│   │   │   ├── auth/                   # 登录 / 注册页（Auth）
│   │   │   ├── home/                   # 首页 - 我的旅程（Tab 1）
│   │   │   ├── quick-record/           # 行中快速随手记页（QuickRecord）
│   │   │   ├── trip-form/              # 创建 / 编辑旅程页（TripForm）
│   │   │   ├── import-preview/         # 批量导入与智能分组预览页（PhotoImportPreview）
│   │   │   ├── trip-detail/            # 旅程详情时间轴页（TripDetail）
│   │   │   ├── footprint/              # 足迹地图页（Tab 2，全局 & 单次旅程双模式）
│   │   │   ├── photo-detail/           # 照片大图与元信息详情页（PhotoDetail）
│   │   │   └── profile/                # 我的 / 设置页（Tab 3）
│   │   ├── components/                 # 公共业务组件（LocationPicker、UploadBar、NodeCard 等）
│   │   ├── stores/                     # Pinia 状态（auth.ts、trip.ts、uploadQueue.ts）
│   │   ├── api/                        # 按模块封装的 HTTP 请求（拦截器自动刷新 JWT）
│   │   ├── utils/                      # 工具集（coordTransform.ts、exif.ts、compress.ts）
│   │   ├── static/                     # 静态图标、默认占位图
│   │   ├── App.vue
│   │   ├── main.ts
│   │   ├── pages.json                  # 页面路由与 3 Tab 配置
│   │   └── manifest.json               # App 打包配置、权限声明与高德 SDK Key
│   ├── package.json
│   └── tsconfig.json
│
├── backend/                            # FastAPI 后端工程
│   ├── app/
│   │   ├── main.py                     # FastAPI 实例创建、生命周期（DB/Redis）与全局异常处理
│   │   ├── core/                       # 基础设施与核心配置
│   │   │   ├── config.py               # Pydantic Settings 环境变量管理
│   │   │   ├── security.py             # Argon2id 密码哈希、JWT 签发与校验
│   │   │   ├── database.py             # SQLAlchemy AsyncEngine 与 Session 依赖
│   │   │   ├── redis.py                # Redis 异步客户端封装
│   │   │   ├── storage.py              # S3/OSS 预签名 URL 生成与对象删除封装
│   │   │   └── exceptions.py           # 统一业务异常与错误码定义
│   │   ├── models/                     # SQLAlchemy ORM 模型（1 表 1 文件）
│   │   │   ├── base.py                 # 基类（时间字段、软删除混入）
│   │   │   ├── user.py
│   │   │   ├── trip.py
│   │   │   ├── memory_node.py
│   │   │   └── photo.py
│   │   ├── schemas/                    # Pydantic 请求/响应 DTO（按模块拆分）
│   │   │   ├── common.py               # 统一响应体 ApiResponse、分页模型
│   │   │   ├── auth.py
│   │   │   ├── trip.py
│   │   │   ├── node.py
│   │   │   ├── photo.py
│   │   │   ├── geo.py
│   │   │   └── footprint.py
│   │   ├── api/                        # 路由层（仅做参数绑定、鉴权依赖与响应封装）
│   │   │   ├── deps.py                 # get_db / get_current_user 等公共依赖
│   │   │   └── v1/
│   │   │       ├── router.py           # 汇总 /api/v1 子路由
│   │   │       ├── auth.py
│   │   │       ├── users.py
│   │   │       ├── media.py
│   │   │       ├── trips.py
│   │   │       ├── nodes.py
│   │   │       ├── photos.py
│   │   │       ├── geo.py
│   │   │       ├── footprints.py
│   │   │       └── search.py
│   │   ├── services/                   # 业务逻辑层（事务边界、聚类算法、统计维护）
│   │   │   ├── auth_service.py
│   │   │   ├── trip_service.py
│   │   │   ├── import_service.py       # 批量导入时空聚类与预览落库
│   │   │   ├── node_service.py         # 随手记、时间轴查询、节点合并
│   │   │   ├── photo_service.py        # 照片状态同步、批量标点、封面设置
│   │   │   ├── geo_service.py          # WGS-84→GCJ-02 纠偏、高德 API 代理与缓存
│   │   │   └── footprint_service.py    # 全局/单次旅程地图点位与城市统计
│   │   └── utils/                      # 纯函数工具（coord.py、clustering.py）
│   ├── alembic/                        # 数据库版本迁移脚本
│   ├── tests/                          # Pytest 核心接口与聚类单测
│   ├── pyproject.toml                  # 推荐使用 uv 管理依赖
│   ├── Dockerfile
│   └── .env.example
│
├── deploy/                             # 容器化与单机运维配置
│   ├── docker-compose.yml              # FastAPI + MySQL 8 + Redis 7 + MinIO + Nginx
│   ├── nginx/
│   │   └── chufaya.conf                # HTTPS 反向代理与大请求体限制配置
│   └── mysql/
│       └── my.cnf                      # 启用 ngram_token_size=2 等中文检索优化
│
└── README.md                           # 本地开发启动与部署说明
```

---

## 3. 鉴权与安全方案（JWT + Redis）

针对移动端 App 的长期登录体验（避免频繁重登）与安全性需求，采用 **双 Token（Access Token + Refresh Token）+ Redis 会话管理** 方案。

### 3.1 密码存储安全
- **传输层**：全站强制 HTTPS（TLS 1.2+），禁止明文 HTTP 传输凭据。
- **存储层**：使用 **Argon2id**（`pwdlib[argon2]` 或 `passlib[argon2]`）自动加随机盐哈希存储，绝不明文或简单 MD5 存储密码。
- **防爆破限流**：基于 Redis 对同一账号/IP 的登录失败次数计数（如 15 分钟内连续失败 5 次锁定 15 分钟，返回错误码 `20005`）。

### 3.2 双 Token 设计规范

| Token 类型 | 有效期 | 签名算法 | Payload 核心字段 | 存储位置 |
| --- | --- | --- | --- | --- |
| **Access Token** | **2 小时** | `HS256`（单机简洁） | `sub`(user_id), `jti`, `type="access"`, `iat`, `exp` | 端侧内存 / `uni.setStorageSync` |
| **Refresh Token** | **30 天** | `HS256`（独立密钥） | `sub`(user_id), `jti`, `type="refresh"`, `iat`, `exp` | 端侧本地持久化存储 |

> **为什么同时使用 Redis 管理 Refresh Token？**  
> 纯无状态 JWT 无法主动注销。将有效的 Refresh Token 的 `jti` 写入 Redis（Key：`auth:rt:{user_id}:{jti}`，TTL = 30 天），带来三大好处：
> 1. **真正可控的退出登录**：调用 `/auth/logout` 时删除对应 Refresh Token 的 Redis Key，并将当前 Access Token 的 `jti` 加入短时黑名单（Key：`auth:bl:{jti}`，TTL = 剩余有效期），立即失效；
> 2. **支持多端登录**：不同设备拥有不同 `jti`，换机或多端同时登录互不踢掉（符合 PRD 多端同步要求）；
> 3. **Refresh Token 轮换（Rotation）**：每次刷新签发新的一对 Token 并作废旧 Refresh Token，大幅降低 Token 泄露风险。

### 3.3 鉴权与无感刷新时序图

```mermaid
sequenceDiagram
    participant App as Uni-app 客户端
    participant API as FastAPI 后端
    participant Redis as Redis
    participant DB as MySQL

    App->>API: POST /api/v1/auth/login (account, password)
    API->>DB: 查询用户并校验 Argon2id 密码哈希
    API->>Redis: 写入 auth:rt:{user_id}:{rt_jti} (TTL 30d)
    API-->>App: 返回 access_token + refresh_token + user 信息

    Note over App,API: 正常业务请求
    App->>API: GET /api/v1/trips (Authorization: Bearer <access_token>)
    API->>API: 验签 JWT 并检查是否过期
    API->>Redis: 校验 jti 不在黑名单 auth:bl:{jti}
    API-->>App: 返回业务数据

    Note over App,API: Access Token 过期（返回 401 / 错误码 20002）
    App->>API: POST /api/v1/auth/refresh (refresh_token)
    API->>Redis: 校验 auth:rt:{user_id}:{old_jti} 存在
    API->>Redis: 删除旧 jti，写入新 auth:rt:{user_id}:{new_jti}
    API-->>App: 返回新 access_token + 新 refresh_token
    App->>API: 自动重试原业务请求（对用户完全无感）
```

### 3.4 数据隔离与越权防护
- 所有业务接口（旅程、节点、照片、足迹）强制通过 FastAPI 依赖注入 `current_user = Depends(get_current_user)` 提取 `user_id`。
- **绝不信任客户端传入的 `user_id`**：所有数据库查询、更新与软删除均强制附加 `WHERE user_id = :current_user_id AND deleted_at IS NULL`，防止 IDOR 水平越权。

---

## 4. 核心业务技术方案（贴合 PRD 关键难点）

### 4.1 照片压缩与云端异步上传链路
为兼顾「行中随手记 10 秒发布」与「事后批量导入几十上百张照片不卡顿、弱网可重试」，采用 **客户端压缩 + S3 预签名直传 + 乐观写入** 架构：
1. **端侧压缩生成双规格**：
   - **展示图（Display）**：长边限制 `1920px`，JPEG 质量 `0.82`（单张约 200KB~600KB，兼顾高清缩放与流量成本）；
   - **缩略图（Thumbnail）**：长边限制 `480px`，JPEG 质量 `0.75`（单张约 20KB~50KB，保障九宫格与地图气泡秒开）。
2. **乐观落库与上传队列**：
   - 用户点击发布/确认导入时，客户端先向后端申请批量**预签名上传 URL**（`POST /api/v1/media/presign`），拿到 `object_key`、`thumb_key` 与直传 URL；
   - 随即提交元数据（`quick-record` 或 `import/commit`），数据库中照片初始标记 `upload_status = 'pending'`，前端立即渲染本地图片路径；
   - 端侧 `uploadQueue`（并发度控制在 3）后台依次 `PUT` 缩略图与展示图至 OSS/MinIO；每批上传完成后调用 `POST /api/v1/photos/sync-complete` 将状态翻转为 `synced`；
   - 若遇弱网或中断，队列持久化在本地 Storage，App 重启或用户点击“重试”时断点续传。

### 4.2 坐标系纠偏与批量导入时空聚类
- **坐标系统一（GCJ-02）**：
  - 数据库 `memory_nodes` 与 `photos` 表统一存储 **GCJ-02** 经纬度。
  - 手机相册 EXIF 中的 GPS 为 **WGS-84**，批量导入预览接口允许客户端透传原始坐标并标注 `coord_type: "wgs84"`，由后端统一执行标准 WGS-84 → GCJ-02 数学转换（也可端侧预处理并标注 `coord_type: "gcj02"`）。
- **时空聚类规则（`POST /api/v1/trips/{trip_id}/import/preview`）**：
  1. **分流**：无有效经纬度的照片直接归入响应体的 `unlocated_items`（对应「待标注地点专区」）；
  2. **按天切分**：有坐标的照片按拍摄日期（`YYYY-MM-DD`，无 EXIF 时间时回退文件修改时间）分组；
  3. **同日空间聚合**：同一天内按拍摄时间排序，计算相邻照片球面距离（Haversine 公式）。若与当前聚类中心距离 **≤ 300 米** 且时间间隔 **≤ 4 小时**，合并到同一打卡节点；否则开启新节点；
  4. **逆地理编码与缓存**：对每个聚类中心点（而非每张照片）请求高德逆地理编码，大幅减少 API 调用次数；同时将经纬度按精度 `0.001°`（约 110 米网格）作为 Key 缓存在 Redis（TTL 30 天），高频景点零成本命中。

### 4.3 Redis 键设计与缓存策略

| 业务场景 | Redis Key 规范 | 数据结构 | TTL | 说明 |
| --- | --- | --- | --- | --- |
| Refresh Token 白名单 | `auth:rt:{user_id}:{jti}` | String (`"1"`) | 30 天 | 校验刷新合法性，支持多端独立登出 |
| Access Token 黑名单 | `auth:bl:{jti}` | String (`"1"`) | 剩余有效期 | 主动登出后令未过期的 Access Token 立即失效 |
| 登录失败限流 | `auth:login_fail:{account}` | String (计数器) | 15 分钟 | 连续失败 5 次触发临时锁定 |
| 逆地理编码缓存 | `geo:regeo:{lat_3dp}:{lng_3dp}` | String (JSON) | 30 天 | 坐标保留 3 位小数（~110m 网格）缓存高德省市区 + 附近 POI |
| POI 搜索缓存 | `geo:poi:{md5(city+keyword)}` | String (JSON) | 24 小时 | 缓存高频国内景点搜索结果，节省高德配额 |
| 用户旅行汇总统计 | `user:stats:{user_id}` | Hash / JSON | 10 分钟 | 缓存 `trip_count / city_count / photo_count`，增删旅程/足迹/照片时主动失效 |
| 城市天气与预报缓存 | `explore:weather:{adcode}` | String (JSON) | 30 分钟 | 缓存高德天气实时数据与 3 天预报，降低外部天气 API 调用频次 |

---

## 5. 核心数据库表结构设计（MySQL 8.0）

- **统一约定**：
  - 存储引擎 `InnoDB`，字符集 `utf8mb4`，排序规则 `utf8mb4_0900_ai_ci`（完整支持 Emoji 表情与中文）。
  - 主键统一采用 `BIGINT UNSIGNED AUTO_INCREMENT`（简洁高效，单机无需分布式雪花 ID）。
  - 时间字段统一使用 `DATETIME` 存储北京时间（或应用层统一按 `+08:00` / UTC 标准化处理，本文档与 API 约定**数据库存 UTC，接口统一序列化为带 `+08:00` 时区的 ISO 8601 字符串**，跨时区无歧义）。
  - 删除策略采用**逻辑软删除**（`deleted_at DATETIME NULL`），便于防误删与对象存储异步回收。
  - **外键约束策略**：逻辑关联为主（应用层事务保障一致性），不在 DB 层强加物理 `FOREIGN KEY` 约束，降低迁移与批处理锁表风险。

### 5.1 实体关系图（ER 图）

```mermaid
erDiagram
    users ||--o{ trips : "拥有"
    trips ||--o{ memory_nodes : "包含"
    memory_nodes ||--o{ photos : "挂载"
    users ||--o{ memory_nodes : "归属(冗余防越权)"
    users ||--o{ photos : "归属(冗余防越权)"

    users {
        bigint id PK
        varchar account UK
        varchar password_hash
        varchar nickname
        varchar avatar_key
        tinyint status
        datetime last_login_at
        datetime created_at
        datetime updated_at
        datetime deleted_at
    }

    trips {
        bigint id PK
        bigint user_id
        varchar title
        varchar status
        date start_date
        date end_date
        json cities_json
        bigint cover_photo_id
        varchar cover_key
        varchar companion_type
        varchar description
        int photo_count
        int node_count
        int unlocated_photo_count
        datetime created_at
        datetime updated_at
        datetime deleted_at
    }

    memory_nodes {
        bigint id PK
        bigint user_id
        bigint trip_id
        datetime happened_at
        date record_date
        text content
        varchar mood
        json tags_json
        varchar poi_id
        varchar location_name
        varchar province
        varchar city
        varchar district
        varchar address
        decimal lng
        decimal lat
        tinyint has_location
        int photo_count
        int sort_order
        varchar source
        datetime created_at
        datetime updated_at
        datetime deleted_at
    }

    photos {
        bigint id PK
        bigint user_id
        bigint trip_id
        bigint node_id
        varchar client_asset_id
        varchar object_key
        varchar thumb_key
        int width
        int height
        int file_size
        varchar mime_type
        datetime taken_at
        varchar caption
        decimal lng
        decimal lat
        varchar province
        varchar city
        varchar location_name
        tinyint has_location
        varchar upload_status
        int sort_order
        datetime created_at
        datetime updated_at
        datetime deleted_at
    }
```

---

### 5.2 表 1：用户表（`users`）

```sql
CREATE TABLE `users` (
    `id`            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '用户主键ID',
    `account`       VARCHAR(64)     NOT NULL COMMENT '登录账号（字母/数字/手机号格式）',
    `password_hash` VARCHAR(255)    NOT NULL COMMENT 'Argon2id 加盐密码哈希',
    `nickname`      VARCHAR(50)     NOT NULL COMMENT '用户昵称',
    `avatar_key`    VARCHAR(255)    DEFAULT NULL COMMENT '头像对象存储 Key',
    `status`        TINYINT         NOT NULL DEFAULT 1 COMMENT '账号状态：1=正常, 0=禁用',
    `last_login_at` DATETIME        DEFAULT NULL COMMENT '最近登录时间（UTC）',
    `created_at`    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间（UTC）',
    `updated_at`    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间（UTC）',
    `deleted_at`    DATETIME        DEFAULT NULL COMMENT '软删除时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_users_account` (`account`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户基础信息表';
```

---

### 5.3 表 2：旅程表（`trips`）

```sql
CREATE TABLE `trips` (
    `id`                    BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '旅程主键ID',
    `user_id`               BIGINT UNSIGNED NOT NULL COMMENT '所属用户ID',
    `title`                 VARCHAR(60)     NOT NULL COMMENT '旅程名称（业务上限30字）',
    `status`                VARCHAR(16)     NOT NULL DEFAULT 'ongoing' COMMENT '状态：ongoing=进行中, completed=已结束',
    `start_date`            DATE            DEFAULT NULL COMMENT '开始日期（可由导入照片自动推断）',
    `end_date`              DATE            DEFAULT NULL COMMENT '结束日期（可由导入照片自动推断）',
    `cities_json`           JSON            DEFAULT NULL COMMENT '目的地城市数组，如 ["成都市","乐山市"]',
    `cover_photo_id`        BIGINT UNSIGNED DEFAULT NULL COMMENT '封面照片ID（可选）',
    `cover_key`             VARCHAR(255)    DEFAULT NULL COMMENT '封面图对象存储 Key（冗余便于列表直出）',
    `companion_type`        VARCHAR(20)     DEFAULT NULL COMMENT '同行标签：solo/couple/friends/family/group',
    `description`           VARCHAR(400)    DEFAULT NULL COMMENT '旅程简介（业务上限200字）',
    `photo_count`           INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '冗余统计：照片总数',
    `node_count`            INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '冗余统计：已定位打卡地点数',
    `unlocated_photo_count` INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '冗余统计：待标注地点照片数',
    `created_at`            DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间（UTC）',
    `updated_at`            DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间（UTC）',
    `deleted_at`            DATETIME        DEFAULT NULL COMMENT '软删除时间',
    PRIMARY KEY (`id`),
    KEY `idx_trips_user_list` (`user_id`, `deleted_at`, `status`, `start_date` DESC, `id` DESC),
    KEY `idx_trips_user_year` (`user_id`, `deleted_at`, `start_date`),
    FULLTEXT KEY `ft_trips_search` (`title`, `description`) WITH PARSER ngram
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='旅程主表';
```

> **索引说明**：
> - `idx_trips_user_list`：覆盖首页「进行中旅程置顶 + 按开始日期倒序分页」核心查询；
> - `idx_trips_user_year`：加速首页按年份筛选（`start_date BETWEEN '2026-01-01' AND '2026-12-31'`）；
> - `ft_trips_search`：使用 MySQL 8.0 内置 `ngram` 分词器支持中文关键词检索。

---

### 5.4 表 3：行程记忆节点表（`memory_nodes`）

> 说明：每个记忆节点代表行程中某天某时间点的一次打卡/记录（可挂载 0~N 张照片）。批量导入时缺失地点的照片会按自然日归入 `has_location = 0` 的节点，确保在时间轴上自然呈现「点击补充拍摄地点」引导。

```sql
CREATE TABLE `memory_nodes` (
    `id`            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '记忆节点主键ID',
    `user_id`       BIGINT UNSIGNED NOT NULL COMMENT '所属用户ID（冗余用于权限隔离与全局足迹查询）',
    `trip_id`       BIGINT UNSIGNED NOT NULL COMMENT '所属旅程ID',
    `happened_at`   DATETIME        NOT NULL COMMENT '发生/拍摄时间（UTC，用于排序与计算Day N）',
    `record_date`   DATE            NOT NULL COMMENT '发生自然日（北京时间 YYYY-MM-DD，用于按天分组）',
    `content`       TEXT            DEFAULT NULL COMMENT '回忆随记文字（业务上限500字）',
    `mood`          VARCHAR(20)     DEFAULT NULL COMMENT '心情枚举：happy/amazed/relaxed/foodie/tired/moved',
    `tags_json`     JSON            DEFAULT NULL COMMENT '场景标签数组，如 ["scenery","food","gem"]',
    `poi_id`        VARCHAR(64)     DEFAULT NULL COMMENT '高德 POI ID',
    `location_name` VARCHAR(120)    DEFAULT NULL COMMENT '展示地点/POI名称，如 宽窄巷子',
    `province`      VARCHAR(50)     DEFAULT NULL COMMENT '所属省份，如 四川省',
    `city`          VARCHAR(50)     DEFAULT NULL COMMENT '所属城市，如 成都市（直辖市填北京市等）',
    `district`      VARCHAR(50)     DEFAULT NULL COMMENT '所属区县，如 青羊区',
    `address`       VARCHAR(255)    DEFAULT NULL COMMENT '详细地址',
    `lng`           DECIMAL(10, 7)  DEFAULT NULL COMMENT '经度（GCJ-02 坐标系）',
    `lat`           DECIMAL(10, 7)  DEFAULT NULL COMMENT '纬度（GCJ-02 坐标系）',
    `has_location`  TINYINT(1)      NOT NULL DEFAULT 0 COMMENT '是否已标注有效地点：1=是, 0=否',
    `photo_count`   INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '冗余统计：节点下照片数',
    `sort_order`    INT             NOT NULL DEFAULT 0 COMMENT '同时间排序权重',
    `source`        VARCHAR(20)     NOT NULL DEFAULT 'quick_record' COMMENT '来源：quick_record/batch_import/manual',
    `created_at`    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间（UTC）',
    `updated_at`    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间（UTC）',
    `deleted_at`    DATETIME        DEFAULT NULL COMMENT '软删除时间',
    PRIMARY KEY (`id`),
    KEY `idx_nodes_trip_timeline` (`trip_id`, `deleted_at`, `record_date`, `happened_at`, `sort_order`),
    KEY `idx_nodes_user_geo` (`user_id`, `deleted_at`, `has_location`, `province`, `city`),
    KEY `idx_nodes_user_coords` (`user_id`, `deleted_at`, `has_location`, `lng`, `lat`),
    FULLTEXT KEY `ft_nodes_search` (`location_name`, `city`, `content`) WITH PARSER ngram
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='行程时间轴记忆节点表';
```

> **索引说明**：
> - `idx_nodes_trip_timeline`：覆盖旅程详情页时间轴按天查询、单次旅程地图路线串联；
> - `idx_nodes_user_geo`：覆盖索引加速全局足迹「已点亮省市列表」及城市数统计；
> - `idx_nodes_user_coords`：加速足迹地图按可视区域（Bounding Box）查询点位；
> - `ft_nodes_search`：支持首页搜索景点名、城市名与回忆正文。

---

### 5.5 表 4：照片元数据表（`photos`）

```sql
CREATE TABLE `photos` (
    `id`              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '照片主键ID',
    `user_id`         BIGINT UNSIGNED NOT NULL COMMENT '所属用户ID',
    `trip_id`         BIGINT UNSIGNED NOT NULL COMMENT '所属旅程ID',
    `node_id`         BIGINT UNSIGNED NOT NULL COMMENT '所属记忆节点ID',
    `client_asset_id` VARCHAR(128)    DEFAULT NULL COMMENT '端侧相册资源唯一标识/摘要（用于防重复导入与本地缓存映射）',
    `object_key`      VARCHAR(255)    NOT NULL COMMENT '高清展示图对象存储 Key',
    `thumb_key`       VARCHAR(255)    NOT NULL COMMENT '缩略图对象存储 Key',
    `width`           INT UNSIGNED    DEFAULT NULL COMMENT '展示图宽度（px）',
    `height`          INT UNSIGNED    DEFAULT NULL COMMENT '展示图高度（px）',
    `file_size`       INT UNSIGNED    DEFAULT NULL COMMENT '展示图文件大小（Bytes）',
    `mime_type`       VARCHAR(32)     NOT NULL DEFAULT 'image/jpeg' COMMENT '图片 MIME 类型',
    `taken_at`        DATETIME        DEFAULT NULL COMMENT '原始拍摄时间（UTC，来自 EXIF）',
    `caption`         VARCHAR(300)    DEFAULT NULL COMMENT '单张照片备注文字',
    `lng`             DECIMAL(10, 7)  DEFAULT NULL COMMENT '照片经度（GCJ-02）',
    `lat`             DECIMAL(10, 7)  DEFAULT NULL COMMENT '照片纬度（GCJ-02）',
    `province`        VARCHAR(50)     DEFAULT NULL COMMENT '所属省份',
    `city`            VARCHAR(50)     DEFAULT NULL COMMENT '所属城市',
    `location_name`   VARCHAR(120)    DEFAULT NULL COMMENT '照片拍摄地点名',
    `has_location`    TINYINT(1)      NOT NULL DEFAULT 0 COMMENT '是否有有效地点：1=是, 0=否',
    `upload_status`   VARCHAR(16)     NOT NULL DEFAULT 'pending' COMMENT '云端同步状态：pending/synced/failed',
    `sort_order`      INT             NOT NULL DEFAULT 0 COMMENT '节点内展示顺序',
    `created_at`      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间（UTC）',
    `updated_at`      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间（UTC）',
    `deleted_at`      DATETIME        DEFAULT NULL COMMENT '软删除时间',
    PRIMARY KEY (`id`),
    KEY `idx_photos_node_sort` (`node_id`, `deleted_at`, `sort_order`, `id`),
    KEY `idx_photos_trip_unlocated` (`trip_id`, `deleted_at`, `has_location`, `taken_at`),
    KEY `idx_photos_user_sync` (`user_id`, `deleted_at`, `upload_status`),
    KEY `idx_photos_trip_client` (`trip_id`, `client_asset_id`, `deleted_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='照片元数据与同步状态表';
```

> **数据一致性维护规范**：
> - 任何导致照片增删、地点补录、节点合并或删除的写操作，均在同一个 **MySQL 事务** 中同步重算受影响 `memory_nodes.photo_count` 与 `trips` 的 `photo_count / node_count / unlocated_photo_count / cities_json / start_date / end_date`，同时失效 Redis 中对应的 `user:stats:{user_id}`。
> - 图片物理文件清理（软删除超过 7 天或孤儿 `pending` 文件）由后台轻量定时任务（如每日凌晨脚本）异步清理对象存储，避免阻塞主业务请求。

### 5.6 扩展核心业务表（v1.1：足迹点亮 / 城市照片墙 / 语音攻略）

为支撑「足迹地图点亮」「城市旅行照片墙存档」「旅游攻略管理与语音写攻略」三大独立高频业务闭环，在 Alembic 迁移 `20261209_0002` 中新增 3 张核心表（均遵循 `InnoDB` + `utf8mb4_0900_ai_ci` + UTC 时间戳 + 逻辑软删除 + `user_id` 强隔离规范）：

1. **`city_footprints`（用户城市足迹地图点亮表）**：记录用户点亮的省市、行政区划代码 `adcode`、GCJ-02 中心经纬度、首访/近访日期、累计打卡次数 `visit_count`、点亮来源（`manual` / `photo_wall` / `trip`）、足迹寄语与封面 Key；建立 `(user_id, city, deleted_at)`、`(user_id, deleted_at, province, city)`、`(user_id, deleted_at, lng, lat)` 复合索引。
2. **`city_photo_walls`（城市旅行照片墙存档表）**：记录归档至各城市的旅行照片展示图/缩略图 Key、标题、故事备注、拍摄地点、拍摄时间、GCJ-02 经纬度、标签 `tags_json`、城市封面标识 `is_city_cover` 及关联 `footprint_id`；归档时可联动自动点亮对应城市足迹。
3. **`travel_guides`（个人旅游攻略与语音攻略表）**：记录目标省市、标题、摘要、Markdown 正文、行程天数、预算、同行方式、标签 `tags_json`、亮点 `highlights_json`、创作来源（`manual` / `voice`）、语音音频 Key/时长/转写原稿 `voice_transcript` 及草稿/发布状态 `status`。

---

## 6. 单人部署与运维方案

为满足「低成本、好维护」原则，初期直接采用 **单台云服务器（2C4G + 50GB SSD）+ Docker Compose** 部署：

1. **生产环境容器编排（`deploy/docker-compose.yml`）**：
   - `nginx`：统一监听 `80/443`，Let's Encrypt 免费 HTTPS 证书自动续期，反代 `/api/` 至 FastAPI，若使用自建 MinIO 则同时反代对象存储域名；
   - `api`：FastAPI + Uvicorn（2~4 Workers），健康检查 `GET /healthz`；
   - `mysql`：MySQL 8.0（挂载数据卷 + 每日 `mysqldump` 定时备份脚本）；
   - `redis`：Redis 7（开启 AOF 持久化，内存上限 `256mb` + `allkeys-lru`）；
   - `minio`（可选）：开发测试或极低成本部署时使用；正式上线推荐直接切换至阿里云 OSS / 腾讯云 COS（按量计费且自带 CDN 加速，改环境变量即可零代码切换）。
2. **环境配置隔离**：所有密钥（JWT Secret、DB 密码、高德 Web Service Key、OSS AK/SK）均通过 `.env` 注入，严禁提交至 Git 仓库。
3. **可观测性（极简够用）**：
   - FastAPI 接入 `structlog` 或标准 JSON 日志，每条请求生成 `X-Request-ID` 贯穿响应体与错误日志；
   - 预留 `GET /healthz` 接口检测 MySQL 与 Redis 连通性，配合 UptimeRobot 免费监控告警。
