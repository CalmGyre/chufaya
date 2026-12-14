# 「出发鸭」REST API 接口契约文档（API Spec）

> **文档状态**：初版定稿 v1.0  
> **创建日期**：2026-12-09  
> **关联文档**：[docs/PRD.md](./PRD.md) ｜ [docs/ARCHITECTURE.md](./ARCHITECTURE.md)  
> **接口风格**：RESTful JSON API（FastAPI `/api/v1`）

---

## 1. 全局规范与约定

### 1.1 基础信息
- **Base URL**：`https://api.chufaya.example.com/api/v1`（本地开发：`http://127.0.0.1:8000/api/v1`）
- **数据格式**：请求体与响应体均使用 `application/json; charset=utf-8`
- **鉴权方式**：除登录、注册、刷新 Token 与健康检查接口外，所有接口需携带请求头：
  ```http
  Authorization: Bearer <access_token>
  ```
- **时间格式**：
  - 日期时间统一采用带东八区偏移的 ISO 8601 字符串：`YYYY-MM-DDTHH:mm:ss+08:00`（如 `2026-10-01T14:20:00+08:00`）；
  - 纯日期采用 `YYYY-MM-DD`（如 `2026-10-01`）。
- **地理坐标系**：所有业务接口入参与出参统一使用 **GCJ-02**（火星坐标系）；仅在「批量导入预览」接口允许显式声明 `coord_type: "wgs84"` 由后端统一纠偏。
- **图片 URL 规则**：数据库仅存对象存储 Key（`object_key` / `thumb_key`），接口响应统一拼接完整可访问 URL（`image_url` / `thumb_url`，私有桶场景下返回带短时签名的读取 URL）。

### 1.2 统一响应体结构

#### 成功响应
```json
{
  "code": 0,
  "message": "ok",
  "data": {},
  "request_id": "req_9f3c2a1b8e7d"
}
```

#### 分页数据结构（`data` 内部规范）
```json
{
  "items": [],
  "page": 1,
  "page_size": 20,
  "total": 42,
  "has_more": true
}
```

#### 失败响应
```json
{
  "code": 20002,
  "message": "登录凭证已过期，请刷新或重新登录",
  "data": null,
  "request_id": "req_9f3c2a1b8e7d"
}
```

### 1.3 统一错误码规范

> 原则：HTTP 状态码表达传输/语义类别，业务 `code` 精确定位具体错误，便于移动端做统一拦截处理（如收到 `20002` 自动触发无感刷新 Token）。

| 错误码区间 | 业务码 `code` | 建议 HTTP 状态 | 含义说明 | 客户端推荐处理 |
| --- | --- | --- | --- | --- |
| **成功** | `0` | `200` / `201` | 请求成功 | 正常消费 `data` |
| **通用参数 `1xxxx`** | `10001` | `400` / `422` | 参数校验失败（字段缺失、格式或长度非法） | 提示具体字段错误 |
| | `10002` | `404` | 请求的资源不存在或已被删除 | 返回上一页并刷新列表 |
| | `10003` | `403` | 无权访问该资源（非本人数据） | 提示无权限 |
| | `10004` | `429` | 请求过于频繁（触发限流） | 提示稍后再试 |
| | `10005` | `409` | 数据状态冲突或重复提交 | 提示冲突并刷新最新状态 |
| **账号鉴权 `2xxxx`** | `20001` | `401` | 未携带 Token 或 Token 签名非法 | 跳转登录页 |
| | `20002` | `401` | Access Token 已过期 | 自动调用 `/auth/refresh` 并重放请求 |
| | `20003` | `401` | Refresh Token 无效、已过期或已登出 | 清除本地态并跳转登录页 |
| | `20004` | `400` | 账号或密码错误 | 表单下方提示错误 |
| | `20005` | `429` | 登录失败次数过多，账号临时锁定 15 分钟 | 提示稍后重试 |
| | `20006` | `409` | 该账号已注册 | 提示更换账号或直接登录 |
| | `20007` | `403` | 账号已被禁用 | 提示联系管理员 |
| **旅程模块 `3xxxx`** | `30001` | `404` | 旅程不存在或已删除 | 刷新首页旅程列表 |
| | `30002` | `400` | 旅程起止日期非法（结束日期早于开始日期） | 表单校验提示 |
| **节点/照片 `4xxxx`** | `40001` | `404` | 记忆节点不存在或已删除 | 刷新时间轴 |
| | `40002` | `400` | 节点合并参数非法（少于 2 个节点或跨旅程） | 提示选择同旅程节点 |
| | `40003` | `404` | 照片不存在或已删除 | 刷新当前视图 |
| | `40004` | `400` | 单次导入/随手记/照片墙存档数量超过上限 | 提示分批操作 |
| | `40005` | `400` | 媒体文件格式不支持或文件 Key 非法 | 提示重新选择图片 |
| | `40006` | `404` | 足迹点亮记录不存在或已删除 | 刷新足迹列表 |
| | `40007` | `404` | 城市照片墙存档记录不存在或已删除 | 刷新照片墙 |
| **地理/存储 `5xxxx`** | `50001` | `502` | 高德地图服务暂时不可用或超时 | 降级提示用户手动选点 |
| | `50002` | `400` | 坐标超出国内有效范围或经纬度非法 | 提示重新定位/选点 |
| | `50003` | `502` | 对象存储预签名生成失败 | 提示稍后重试上传 |
| **攻略/语音 `6xxxx`** | `60001` | `404` | 旅游攻略不存在或已删除 | 返回攻略列表刷新 |
| | `60002` | `400` | 语音识别失败或未提供有效语音转写文本 | 提示重新录音或手动补录 |
| **探索/天气 `7xxxx`** | `70001` | `404` | 未找到对应的探索城市 | 更换国内热门城市重试 |
| | `70002` | `502` | 天气服务暂时不可用 | 降级展示内置天气参考 |
| **服务端 `9xxxx`** | `90001` | `500` | 服务器内部未知异常 | 展示通用错误提示并记录 `request_id` |

---

## 2. 接口总览清单

| 模块 | Method | 路径 | 说明 |
| --- | --- | --- | --- |
| **账号与用户** | `POST` | `/auth/register` | 账号密码注册并登录 |
| | `POST` | `/auth/login` | 账号密码登录 |
| | `POST` | `/auth/refresh` | 刷新 Access Token（含 RT 轮换） |
| | `POST` | `/auth/logout` | 退出登录（吊销当前会话 Token） |
| | `GET` | `/users/me` | 获取个人资料与旅行汇总统计 |
| | `PATCH` | `/users/me` | 修改昵称、头像 |
| **媒体与同步** | `POST` | `/media/presign` | 批量申请对象存储直传预签名 URL |
| | `POST` | `/photos/sync-complete` | 批量上报照片上传完成/失败状态 |
| | `GET` | `/photos/sync-pending` | 获取待同步/上传失败的照片列表 |
| **旅程管理** | `GET` | `/trips` | 获取旅程列表（进行中置顶 + 年份筛选） |
| | `POST` | `/trips` | 创建旅程 |
| | `GET` | `/trips/{trip_id}` | 获取旅程详情与按天统计摘要 |
| | `PATCH` | `/trips/{trip_id}` | 编辑旅程信息 / 切换进行中状态 |
| | `DELETE` | `/trips/{trip_id}` | 删除旅程（软删除） |
| | `GET` | `/search` | 全局搜索（旅程名 / 地点 / 回忆笔记） |
| **记录与时间轴** | `POST` | `/nodes/quick-record` | 行中快速「随手记」发布 |
| | `POST` | `/trips/{trip_id}/import/preview` | 批量导入 EXIF 解析、纠偏与时空聚类预览 |
| | `POST` | `/trips/{trip_id}/import/commit` | 确认批量导入结果并事务落库 |
| | `GET` | `/trips/{trip_id}/timeline` | 获取旅程按天时间轴 |
| | `PATCH` | `/nodes/{node_id}` | 编辑记忆节点（文字/地点/时间/心情/标签/图片） |
| | `POST` | `/nodes/merge` | 合并同一旅程内的多个节点 |
| | `DELETE` | `/nodes/{node_id}` | 删除记忆节点 |
| **照片与标点** | `GET` | `/trips/{trip_id}/photos/unlocated` | 获取旅程内待标注地点照片列表 |
| | `POST` | `/trips/{trip_id}/photos/batch-locate` | 批量补录缺失照片的地点 |
| | `GET` | `/photos/{photo_id}` | 获取照片大图与元信息详情 |
| | `PATCH` | `/photos/{photo_id}` | 修改单张照片备注或拍摄地点 |
| | `POST` | `/photos/{photo_id}/set-cover` | 将该照片设为旅程封面 |
| | `DELETE` | `/photos/{photo_id}` | 移出旅程并删除云端照片记录 |
| **地理与 POI** | `GET` | `/geo/regeo` | 逆地理编码 + 推荐附近 3~5 个 POI |
| | `GET` | `/geo/poi/search` | 国内 POI 关键词搜索 |
| **足迹地图点亮** | `POST` | `/footprints/cities/light` | 点亮城市足迹（首次创建/重复打卡累加，支持 WGS-84 纠偏） |
| | `GET` | `/footprints/global` | 全局国内足迹标点与聚合统计（支持 `bbox` / 省市过滤） |
| | `GET` | `/footprints/cities` | 已点亮省市列表、全国省份覆盖率与城市中心点 |
| | `PATCH` | `/footprints/cities/{footprint_id}` | 编辑已点亮城市足迹（寄语/日期/坐标/封面） |
| | `DELETE` | `/footprints/cities/{footprint_id}` | 取消点亮城市足迹（软删除） |
| | `GET` | `/trips/{trip_id}/map` | 单次旅程足迹点位与简化路线 |
| **城市旅行照片墙** | `POST` | `/photo-wall/photos` | 单张或批量存档照片至城市照片墙（可选自动点亮该城市） |
| | `GET` | `/photo-wall/cities` | 获取按城市分组的照片墙封面总览 |
| | `GET` | `/photo-wall/photos` | 分页查询城市照片墙存档（支持城市/省份/标签/关键词筛选） |
| | `GET` | `/photo-wall/photos/{photo_id}` | 获取单张照片墙存档详情 |
| | `PATCH` | `/photo-wall/photos/{photo_id}` | 编辑照片墙存档标题、故事、地点、标签与坐标 |
| | `POST` | `/photo-wall/photos/{photo_id}/set-cover` | 设为所属城市照片墙封面（同步足迹封面） |
| | `DELETE` | `/photo-wall/photos/{photo_id}` | 删除照片墙存档（软删除，封面自动递补） |
| **攻略与语音写攻略** | `POST` | `/guides` | 手动创建旅游攻略 |
| | `POST` | `/guides/voice` | 语音写攻略（自动提取城市/天数/预算/标签并生成结构化 Markdown） |
| | `POST` | `/guides/{guide_id}/append-voice` | 向已有攻略追加一段语音口述内容 |
| | `GET` | `/guides` | 分页查询个人旅游攻略列表（城市/状态/来源/关键词筛选） |
| | `GET` | `/guides/{guide_id}` | 获取旅游攻略完整详情 |
| | `PATCH` | `/guides/{guide_id}` | 编辑旅游攻略或切换草稿/发布状态 |
| | `DELETE` | `/guides/{guide_id}` | 删除旅游攻略（软删除） |
| **城市探索与天气推荐** | `GET` | `/explore/cities` | 获取国内城市探索列表（融合个人足迹点亮状态） |
| | `GET` | `/explore/cities/{city}` | 获取单个城市探索聚合详情（天气/景点/美食/个人统计） |
| | `GET` | `/explore/weather` | 查询城市实时天气、未来 3 天预报与出行穿衣指数 |
| | `GET` | `/explore/recommendations` | 基于实时天气的智能推荐（单城景点推荐 / 全国城市推荐榜） |
| **运维** | `GET` | `/healthz` | 服务健康检查（根路径，无 `/api/v1` 前缀） |

---

## 3. 核心接口详细定义

---

### 3.1 账号与用户模块（Auth & User）

#### 1) 账号注册
- **Method & Path**：`POST /api/v1/auth/register`（无需鉴权）
- **请求体**：
```json
{
  "account": "duck_traveler01",
  "password": "MyPassword123",
  "nickname": "爱出发的鸭鸭"
}
```
> 校验规则：`account` 长度 4~32 位（字母/数字/下划线/手机号）；`password` 长度 8~32 位；`nickname` 选填（默认生成 `出发鸭用户_XXXX`）。

- **响应示例（201）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "Bearer",
    "expires_in": 7200,
    "user": {
      "id": 10001,
      "account": "duck_traveler01",
      "nickname": "爱出发的鸭鸭",
      "avatar_url": null
    }
  },
  "request_id": "req_01"
}
```

#### 2) 账号登录
- **Method & Path**：`POST /api/v1/auth/login`（无需鉴权）
- **请求体**：
```json
{
  "account": "duck_traveler01",
  "password": "MyPassword123"
}
```
- **响应示例（200）**：同 `/auth/register`。

#### 3) 刷新令牌
- **Method & Path**：`POST /api/v1/auth/refresh`（无需 Access Token）
- **请求体**：
```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIs..."
}
```
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "access_token": "eyJhbGciOiJIUzI1NiIs_new...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIs_new...",
    "token_type": "Bearer",
    "expires_in": 7200
  },
  "request_id": "req_02"
}
```

#### 4) 退出登录
- **Method & Path**：`POST /api/v1/auth/logout`
- **请求体**：
```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIs..."
}
```
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": null,
  "request_id": "req_03"
}
```

#### 5) 获取当前用户信息与旅行统计
- **Method & Path**：`GET /api/v1/users/me`
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "id": 10001,
    "account": "duck_traveler01",
    "nickname": "爱出发的鸭鸭",
    "avatar_url": "https://cdn.chufaya.example.com/u/10001/avatar/a1b2.jpg",
    "stats": {
      "trip_count": 6,
      "province_count": 4,
      "city_count": 12,
      "location_count": 45,
      "photo_count": 328,
      "pending_upload_count": 0
    },
    "created_at": "2026-09-01T10:00:00+08:00"
  },
  "request_id": "req_04"
}
```

#### 6) 更新个人资料
- **Method & Path**：`PATCH /api/v1/users/me`
- **请求体**（均为可选字段）：
```json
{
  "nickname": "川西在逃鸭",
  "avatar_key": "u/10001/avatar/c3d4.jpg"
}
```
- **响应示例（200）**：返回更新后的 `user` 对象。

---

### 3.2 媒体直传与同步状态模块（Media & Sync）

#### 1) 批量获取预签名上传 URL
- **Method & Path**：`POST /api/v1/media/presign`
- **说明**：端侧校验并压缩图片/音频后，一次申请最多 50 组（展示图 + 缩略图）直传 PUT URL；服务端强制按当前用户命名空间 `u/{user_id}/...` 生成 Key，校验 MIME 白名单与体积上限（图片 ≤ 10MB，音频 ≤ 20MB）。
- **请求体**：
```json
{
  "scene": "photo_wall",
  "trip_id": null,
  "files": [
    {
      "client_asset_id": "asset_local_001",
      "mime_type": "image/jpeg",
      "file_size": 482190,
      "need_thumb": true
    }
  ]
}
```
> `scene` 枚举：`photo_wall`（城市旅行照片墙）｜`trip_photo`（旅程照片，需传 `trip_id`）｜`avatar`（用户头像）｜`guide_cover`（攻略封面）｜`voice_audio`（语音攻略音频）。

- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "items": [
      {
        "client_asset_id": "asset_local_001",
        "object_key": "u/10001/photo-wall/8a9b0c1d2e3f4a5b.jpg",
        "upload_url": "https://oss.example.com/u/10001/photo-wall/8a9b0c1d2e3f4a5b.jpg?X-Amz-Signature=...",
        "public_url": "https://cdn.chufaya.example.com/u/10001/photo-wall/8a9b0c1d2e3f4a5b.jpg",
        "thumb_key": "u/10001/photo-wall/8a9b0c1d2e3f4a5b_thumb.jpg",
        "thumb_upload_url": "https://oss.example.com/u/10001/photo-wall/8a9b0c1d2e3f4a5b_thumb.jpg?X-Amz-Signature=...",
        "thumb_public_url": "https://cdn.chufaya.example.com/u/10001/photo-wall/8a9b0c1d2e3f4a5b_thumb.jpg",
        "max_file_size": 10485760,
        "expires_in": 900
      }
    ]
  },
  "request_id": "req_05"
}
```

#### 2) 批量确认照片上传状态
- **Method & Path**：`POST /api/v1/photos/sync-complete`
- **请求体**：
```json
{
  "results": [
    {
      "photo_id": 50001,
      "upload_status": "synced",
      "file_size": 384210
    },
    {
      "photo_id": 50002,
      "upload_status": "failed"
    }
  ]
}
```
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "updated_count": 2
  },
  "request_id": "req_06"
}
```

#### 3) 查询未完成同步的照片任务
- **Method & Path**：`GET /api/v1/photos/sync-pending`
- **Query 参数**：`trip_id`（可选，过滤指定旅程）
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "total_pending": 2,
    "items": [
      {
        "photo_id": 50002,
        "trip_id": 2001,
        "client_asset_id": "asset_local_002",
        "object_key": "u/10001/t/2001/9b1c2d.jpg",
        "thumb_key": "u/10001/t/2001/9b1c2d_thumb.jpg",
        "upload_status": "failed"
      }
    ]
  },
  "request_id": "req_07"
}
```

---

### 3.3 旅程管理与全局搜索模块（Trips & Search）

#### 1) 获取旅程列表（首页）
- **Method & Path**：`GET /api/v1/trips`
- **Query 参数**：
  - `year`（可选，如 `2026`）
  - `status`（可选，`ongoing` | `completed`）
  - `page`（默认 `1`），`page_size`（默认 `20`，最大 `50`）
- **排序规则**：默认 `status = 'ongoing'` 置顶，其余按 `start_date DESC, id DESC`。
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "ongoing_trips": [
      {
        "id": 2002,
        "title": "成都秋日慢游",
        "status": "ongoing",
        "start_date": "2026-12-08",
        "end_date": "2026-12-11",
        "day_count": 2,
        "cities": ["成都市"],
        "cover_url": "https://cdn.chufaya.example.com/u/10001/t/2002/c1_thumb.jpg",
        "companion_type": "couple",
        "photo_count": 24,
        "node_count": 5,
        "unlocated_photo_count": 1
      }
    ],
    "available_years": [2026, 2025],
    "items": [
      {
        "id": 2001,
        "title": "国庆甘南自驾",
        "status": "completed",
        "start_date": "2026-10-01",
        "end_date": "2026-10-05",
        "day_count": 5,
        "cities": ["兰州市", "甘南藏族自治州"],
        "cover_url": "https://cdn.chufaya.example.com/u/10001/t/2001/c0_thumb.jpg",
        "companion_type": "friends",
        "photo_count": 68,
        "node_count": 9,
        "unlocated_photo_count": 3
      }
    ],
    "page": 1,
    "page_size": 20,
    "total": 5,
    "has_more": false
  },
  "request_id": "req_08"
}
```

#### 2) 创建旅程
- **Method & Path**：`POST /api/v1/trips`
- **请求体**：
```json
{
  "title": "成都秋日慢游",
  "status": "ongoing",
  "start_date": "2026-12-08",
  "end_date": "2026-12-11",
  "cities": ["成都市", "乐山市"],
  "cover_key": null,
  "companion_type": "couple",
  "description": "吃火锅、看熊猫、逛宽窄巷子"
}
```
> 仅 `title` 必填（1~30 字），其余均为选填。`status` 未传时按 `end_date >= 今日` 自动判定为 `ongoing`，否则 `completed`。

- **响应示例（201）**：返回创建后的完整 `trip` 对象。

#### 3) 获取旅程详情概览
- **Method & Path**：`GET /api/v1/trips/{trip_id}`
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "id": 2001,
    "title": "国庆甘南自驾",
    "status": "completed",
    "start_date": "2026-10-01",
    "end_date": "2026-10-05",
    "day_count": 5,
    "cities": ["兰州市", "甘南藏族自治州"],
    "cover_photo_id": 50001,
    "cover_url": "https://cdn.chufaya.example.com/u/10001/t/2001/c0.jpg",
    "companion_type": "friends",
    "description": "一路草原和寺庙，天气绝佳",
    "photo_count": 68,
    "node_count": 9,
    "unlocated_photo_count": 3,
    "pending_upload_count": 0,
    "days": [
      { "day_index": 1, "date": "2026-10-01", "node_count": 3, "photo_count": 18 },
      { "day_index": 2, "date": "2026-10-02", "node_count": 2, "photo_count": 15 }
    ]
  },
  "request_id": "req_09"
}
```

#### 4) 编辑旅程信息 / 切换状态
- **Method & Path**：`PATCH /api/v1/trips/{trip_id}`
- **请求体**（部分更新）：
```json
{
  "title": "成都乐山美食四日游",
  "status": "completed",
  "cities": ["成都市", "乐山市"]
}
```
- **响应示例（200）**：返回更新后的 `trip` 详情对象。

#### 5) 删除旅程
- **Method & Path**：`DELETE /api/v1/trips/{trip_id}`
- **说明**：事务内软删除该旅程及其下所有 `memory_nodes` 与 `photos`，并刷新用户统计缓存。
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": { "deleted_trip_id": 2001 },
  "request_id": "req_10"
}
```

#### 6) 全局搜索
- **Method & Path**：`GET /api/v1/search`
- **Query 参数**：
  - `q`（必填，关键词，1~50 字，如 `宽窄巷子`、`火锅`）
  - `limit`（可选，每类返回上限，默认 `10`）
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "trips": [
      {
        "id": 2002,
        "title": "成都秋日慢游",
        "start_date": "2026-12-08",
        "cities": ["成都市"],
        "cover_url": "https://cdn.chufaya.example.com/u/10001/t/2002/c1_thumb.jpg"
      }
    ],
    "nodes": [
      {
        "node_id": 30012,
        "trip_id": 2002,
        "trip_title": "成都秋日慢游",
        "day_index": 1,
        "happened_at": "2026-12-08T19:15:00+08:00",
        "location_name": "宽窄巷子",
        "city": "成都市",
        "content_snippet": "晚上的宽窄巷子人不多，拐角那家牛肉火锅绝了！",
        "thumb_url": "https://cdn.chufaya.example.com/u/10001/t/2002/p1_thumb.jpg"
      }
    ]
  },
  "request_id": "req_11"
}
```

---

### 3.4 行中随手记、批量导入与时间轴模块（QuickRecord, Import & Timeline）

#### 1) 行中快速「随手记」发布
- **Method & Path**：`POST /api/v1/nodes/quick-record`
- **说明**：
  - 若传 `trip_id`，直接归入该旅程；
  - 若 `trip_id` 为 `null` 且 `auto_create_trip = true`，优先归入当前最新一条 `ongoing` 旅程；若无进行中旅程，自动创建一条今日旅程（如 `2026.12.09 成都之旅`）。
- **请求体**：
```json
{
  "trip_id": 2002,
  "auto_create_trip": true,
  "happened_at": "2026-12-09T11:05:00+08:00",
  "content": "刚出炉的蛋烘糕配盖碗茶，太安逸了！",
  "mood": "foodie",
  "tags": ["food", "gem"],
  "location": {
    "poi_id": "B001C8271F",
    "location_name": "人民公园鹤鸣茶社",
    "province": "四川省",
    "city": "成都市",
    "district": "青羊区",
    "address": "少城路12号人民公园内",
    "lng": 104.056321,
    "lat": 30.656982
  },
  "photos": [
    {
      "client_asset_id": "cam_20261209_01",
      "object_key": "u/10001/t/2002/p10.jpg",
      "thumb_key": "u/10001/t/2002/p10_thumb.jpg",
      "width": 1440,
      "height": 1920,
      "taken_at": "2026-12-09T11:04:12+08:00"
    }
  ]
}
```
> 注：`photos` 最多 9 张（允许 0 张纯文字随记）；`location` 可为 `null`（未授予定位且未手选时）。

- **响应示例（201）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "trip_id": 2002,
    "created_new_trip": false,
    "node": {
      "id": 30015,
      "day_index": 2,
      "record_date": "2026-12-09",
      "happened_at": "2026-12-09T11:05:00+08:00",
      "content": "刚出炉的蛋烘糕配盖碗茶，太安逸了！",
      "mood": "foodie",
      "tags": ["food", "gem"],
      "has_location": true,
      "location_name": "人民公园鹤鸣茶社",
      "photos": [
        {
          "id": 50088,
          "client_asset_id": "cam_20261209_01",
          "upload_status": "pending",
          "thumb_url": "https://cdn.chufaya.example.com/u/10001/t/2002/p10_thumb.jpg",
          "image_url": "https://cdn.chufaya.example.com/u/10001/t/2002/p10.jpg"
        }
      ]
    }
  },
  "request_id": "req_12"
}
```

#### 2) 批量导入：EXIF 解析与智能聚类预览
- **Method & Path**：`POST /api/v1/trips/{trip_id}/import/preview`
- **说明**：端侧仅读取相册 EXIF 元数据提交（单次上限 200 张），**不写数据库**；后端完成 `WGS-84 → GCJ-02` 纠偏、时空聚类与逆地理编码后返回前端分拣台预览。
- **请求体**：
```json
{
  "distance_threshold_m": 300,
  "items": [
    {
      "client_asset_id": "album_001",
      "taken_at": "2026-10-01T09:15:00+08:00",
      "lng": 103.823557,
      "lat": 36.058039,
      "coord_type": "wgs84"
    },
    {
      "client_asset_id": "album_002",
      "taken_at": "2026-10-01T09:22:00+08:00",
      "lng": 103.824102,
      "lat": 36.058310,
      "coord_type": "wgs84"
    },
    {
      "client_asset_id": "album_003",
      "taken_at": "2026-10-01T12:10:00+08:00",
      "lng": null,
      "lat": null,
      "coord_type": null
    }
  ]
}
```
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "summary": {
      "total_count": 3,
      "day_count": 1,
      "located_group_count": 1,
      "unlocated_count": 1
    },
    "unlocated_items": [
      {
        "client_asset_id": "album_003",
        "taken_at": "2026-10-01T12:10:00+08:00"
      }
    ],
    "days": [
      {
        "day_index": 1,
        "date": "2026-10-01",
        "groups": [
          {
            "temp_group_id": "grp_1",
            "happened_at": "2026-10-01T09:15:00+08:00",
            "time_range": "09:15 - 09:22",
            "location": {
              "poi_id": "B023B0A12C",
              "location_name": "中山桥",
              "province": "甘肃省",
              "city": "兰州市",
              "district": "城关区",
              "address": "滨河中路北侧",
              "lng": 103.828912,
              "lat": 36.059801
            },
            "photo_assets": [
              {
                "client_asset_id": "album_001",
                "taken_at": "2026-10-01T09:15:00+08:00",
                "lng": 103.828850,
                "lat": 36.059750
              },
              {
                "client_asset_id": "album_002",
                "taken_at": "2026-10-01T09:22:00+08:00",
                "lng": 103.829395,
                "lat": 36.060021
              }
            ]
          }
        ]
      }
    ]
  },
  "request_id": "req_13"
}
```

#### 3) 批量导入：确认提交落库
- **Method & Path**：`POST /api/v1/trips/{trip_id}/import/commit`
- **说明**：用户在预览页完成合并/删图/批量标点，并先拿到预签名 `object_key` / `thumb_key` 后调用本接口。事务内写入 `memory_nodes` 与 `photos`，若旅程未设置日期/城市/封面则自动回填。
- **请求体**：
```json
{
  "nodes": [
    {
      "happened_at": "2026-10-01T09:15:00+08:00",
      "location": {
        "poi_id": "B023B0A12C",
        "location_name": "中山桥",
        "province": "甘肃省",
        "city": "兰州市",
        "district": "城关区",
        "address": "滨河中路北侧",
        "lng": 103.828912,
        "lat": 36.059801
      },
      "photos": [
        {
          "client_asset_id": "album_001",
          "object_key": "u/10001/t/2001/a1.jpg",
          "thumb_key": "u/10001/t/2001/a1_thumb.jpg",
          "width": 1920,
          "height": 1280,
          "taken_at": "2026-10-01T09:15:00+08:00",
          "lng": 103.828850,
          "lat": 36.059750
        }
      ]
    },
    {
      "happened_at": "2026-10-01T12:10:00+08:00",
      "location": null,
      "photos": [
        {
          "client_asset_id": "album_003",
          "object_key": "u/10001/t/2001/a3.jpg",
          "thumb_key": "u/10001/t/2001/a3_thumb.jpg",
          "width": 1440,
          "height": 1920,
          "taken_at": "2026-10-01T12:10:00+08:00",
          "lng": null,
          "lat": null
        }
      ]
    }
  ]
}
```
- **响应示例（201）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "trip_id": 2001,
    "created_node_count": 2,
    "created_photo_count": 2,
    "photo_id_map": {
      "album_001": 50101,
      "album_003": 50102
    }
  },
  "request_id": "req_14"
}
```

#### 4) 获取旅程按天时间轴
- **Method & Path**：`GET /api/v1/trips/{trip_id}/timeline`
- **Query 参数**：
  - `order`：`asc`（默认，按时间正序）| `desc`（倒序）
  - `day_index`（可选，仅拉取第 N 天）
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "trip_id": 2001,
    "days": [
      {
        "day_index": 1,
        "date": "2026-10-01",
        "located_node_count": 2,
        "nodes": [
          {
            "id": 30001,
            "happened_at": "2026-10-01T09:15:00+08:00",
            "time_text": "09:15",
            "has_location": true,
            "location": {
              "poi_id": "B023B0A12C",
              "location_name": "中山桥",
              "province": "甘肃省",
              "city": "兰州市",
              "district": "城关区",
              "lng": 103.828912,
              "lat": 36.059801
            },
            "content": "黄河铁桥清晨光线特别柔和。",
            "mood": "amazed",
            "tags": ["scenery"],
            "photo_count": 2,
            "photos": [
              {
                "id": 50101,
                "thumb_url": "https://cdn.chufaya.example.com/u/10001/t/2001/a1_thumb.jpg",
                "image_url": "https://cdn.chufaya.example.com/u/10001/t/2001/a1.jpg",
                "width": 1920,
                "height": 1280,
                "upload_status": "synced"
              }
            ]
          }
        ]
      }
    ]
  },
  "request_id": "req_15"
}
```

#### 5) 编辑记忆节点
- **Method & Path**：`PATCH /api/v1/nodes/{node_id}`
- **请求体**（均为可选，支持修改地点并自动同步更新该节点下无独立坐标的照片）：
```json
{
  "happened_at": "2026-10-01T09:30:00+08:00",
  "content": "补记：桥头牛肉面非常好吃！",
  "mood": "happy",
  "tags": ["scenery", "food"],
  "location": {
    "poi_id": "B023B0A12C",
    "location_name": "中山桥",
    "province": "甘肃省",
    "city": "兰州市",
    "district": "城关区",
    "address": "滨河中路北侧",
    "lng": 103.828912,
    "lat": 36.059801
  },
  "photo_order": [50102, 50101]
}
```
- **响应示例（200）**：返回更新后的 `node` 对象。

#### 6) 合并相邻记忆节点
- **Method & Path**：`POST /api/v1/nodes/merge`
- **请求体**：
```json
{
  "trip_id": 2001,
  "target_node_id": 30001,
  "source_node_ids": [30002, 30003]
}
```
> 规则：将 `source_node_ids` 下的所有照片迁移至 `target_node_id`，回忆文字按换行自动拼接（若均非空），原 `source_node_ids` 软删除。

- **响应示例（200）**：返回合并后的 `target_node` 对象。

#### 7) 删除记忆节点
- **Method & Path**：`DELETE /api/v1/nodes/{node_id}`
- **说明**：软删除节点及其下挂载照片，重算所属旅程统计。
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": { "deleted_node_id": 30001 },
  "request_id": "req_16"
}
```

---

### 3.5 照片管理与缺失地点补录模块（Photos）

#### 1) 获取旅程待标注地点照片列表
- **Method & Path**：`GET /api/v1/trips/{trip_id}/photos/unlocated`
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "total": 3,
    "items": [
      {
        "id": 50102,
        "node_id": 30002,
        "taken_at": "2026-10-01T12:10:00+08:00",
        "thumb_url": "https://cdn.chufaya.example.com/u/10001/t/2001/a3_thumb.jpg",
        "upload_status": "synced"
      }
    ]
  },
  "request_id": "req_17"
}
```

#### 2) 批量补录照片地点
- **Method & Path**：`POST /api/v1/trips/{trip_id}/photos/batch-locate`
- **说明**：将选中的多张待标点照片统一赋予同一地点。若原节点全部照片均已移出，自动清理空节点；否则拆分创建或归入目标地点节点。
- **请求体**：
```json
{
  "photo_ids": [50102, 50103, 50104],
  "target_node_id": null,
  "location": {
    "poi_id": "B023B0Z999",
    "location_name": "甘肃省博物馆",
    "province": "甘肃省",
    "city": "兰州市",
    "district": "七里河区",
    "address": "西津西路3号",
    "lng": 103.776411,
    "lat": 36.065412
  }
}
```
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "updated_photo_count": 3,
    "node_id": 30020,
    "remaining_unlocated_count": 0
  },
  "request_id": "req_18"
}
```

#### 3) 获取照片大图与元信息详情
- **Method & Path**：`GET /api/v1/photos/{photo_id}`
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "id": 50101,
    "trip_id": 2001,
    "trip_title": "国庆甘南自驾",
    "node_id": 30001,
    "day_index": 1,
    "image_url": "https://cdn.chufaya.example.com/u/10001/t/2001/a1.jpg",
    "thumb_url": "https://cdn.chufaya.example.com/u/10001/t/2001/a1_thumb.jpg",
    "width": 1920,
    "height": 1280,
    "taken_at": "2026-10-01T09:15:00+08:00",
    "caption": "晨雾中的铁桥",
    "node_content": "黄河铁桥清晨光线特别柔和。",
    "has_location": true,
    "location": {
      "location_name": "中山桥",
      "province": "甘肃省",
      "city": "兰州市",
      "lng": 103.828850,
      "lat": 36.059750
    },
    "upload_status": "synced",
    "is_trip_cover": true
  },
  "request_id": "req_19"
}
```

#### 4) 编辑单张照片（备注 / 地点纠偏）
- **Method & Path**：`PATCH /api/v1/photos/{photo_id}`
- **请求体**：
```json
{
  "caption": "黄河第一桥打卡",
  "location": {
    "poi_id": "B023B0A12C",
    "location_name": "中山桥",
    "province": "甘肃省",
    "city": "兰州市",
    "district": "城关区",
    "lng": 103.828912,
    "lat": 36.059801
  }
}
```
- **响应示例（200）**：返回更新后的照片详情对象。

#### 5) 设为旅程封面
- **Method & Path**：`POST /api/v1/photos/{photo_id}/set-cover`
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "trip_id": 2001,
    "cover_photo_id": 50101,
    "cover_url": "https://cdn.chufaya.example.com/u/10001/t/2001/a1_thumb.jpg"
  },
  "request_id": "req_20"
}
```

#### 6) 移出旅程（删除照片记录）
- **Method & Path**：`DELETE /api/v1/photos/{photo_id}`
- **说明**：仅软删除云端照片记录并移出旅程，不影响用户手机本地相册原图。若该照片为当前旅程封面，自动递补为下一张照片或置空。
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": { "deleted_photo_id": 50101 },
  "request_id": "req_21"
}
```

---

### 3.6 国内地理编码与 POI 检索模块（Geo / LBS）

#### 1) 单点逆地理编码与附近 POI 推荐
- **Method & Path**：`GET /api/v1/geo/regeo`
- **Query 参数**：
  - `lng`（必填，GCJ-02 经度）
  - `lat`（必填，GCJ-02 纬度）
  - `radius`（可选，搜索半径米，默认 `500`）
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "province": "四川省",
    "city": "成都市",
    "district": "青羊区",
    "formatted_address": "四川省成都市青羊区少城街道少城路12号",
    "recommended_pois": [
      {
        "poi_id": "B001C8271F",
        "location_name": "人民公园鹤鸣茶社",
        "address": "少城路12号人民公园内",
        "distance_m": 45,
        "lng": 104.056321,
        "lat": 30.656982
      },
      {
        "poi_id": "B001C798AA",
        "location_name": "成都人民公园",
        "address": "祠堂街9号",
        "distance_m": 120,
        "lng": 104.056910,
        "lat": 30.657420
      }
    ]
  },
  "request_id": "req_22"
}
```

#### 2) 国内 POI 关键词搜索
- **Method & Path**：`GET /api/v1/geo/poi/search`
- **Query 参数**：
  - `keyword`（必填，如 `宽窄巷子`）
  - `city`（可选，限定城市提升准确度，如 `成都市`）
  - `lng` / `lat`（可选，优先返回附近匹配项）
  - `page_size`（默认 `10`，最大 `20`）
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "items": [
      {
        "poi_id": "B001C78C21",
        "location_name": "宽窄巷子",
        "province": "四川省",
        "city": "成都市",
        "district": "青羊区",
        "address": "金河路口宽窄巷子",
        "lng": 104.052815,
        "lat": 30.663419
      }
    ]
  },
  "request_id": "req_23"
}
```

---

### 3.7 国内足迹地图模块（Footprints）

#### 1) 全局足迹地图标点
- **Method & Path**：`GET /api/v1/footprints/global`
- **Query 参数**：
  - `province` / `city`（可选，过滤省市）
  - `bbox`（可选，地图可视区 `min_lng,min_lat,max_lng,max_lat`）
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "summary": {
      "province_count": 4,
      "city_count": 12,
      "location_count": 45
    },
    "markers": [
      {
        "node_id": 30015,
        "trip_id": 2002,
        "trip_title": "成都秋日慢游",
        "day_index": 2,
        "record_date": "2026-12-09",
        "location_name": "人民公园鹤鸣茶社",
        "province": "四川省",
        "city": "成都市",
        "lng": 104.056321,
        "lat": 30.656982,
        "photo_count": 4,
        "cover_thumb_url": "https://cdn.chufaya.example.com/u/10001/t/2002/p10_thumb.jpg",
        "content_summary": "刚出炉的蛋烘糕配盖碗茶，太安逸了！",
        "preview_photos": [
          {
            "id": 50088,
            "thumb_url": "https://cdn.chufaya.example.com/u/10001/t/2002/p10_thumb.jpg"
          }
        ]
      }
    ]
  },
  "request_id": "req_24"
}
```

#### 2) 已点亮省市列表（城市抽屉飞转）
- **Method & Path**：`GET /api/v1/footprints/cities`
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "province_count": 2,
    "city_count": 3,
    "provinces": [
      {
        "province": "四川省",
        "city_count": 2,
        "cities": [
          {
            "city": "成都市",
            "trip_count": 2,
            "location_count": 11,
            "photo_count": 56,
            "center_lng": 104.056321,
            "center_lat": 30.656982
          },
          {
            "city": "乐山市",
            "trip_count": 1,
            "location_count": 4,
            "photo_count": 22,
            "center_lng": 103.765568,
            "center_lat": 29.552106
          }
        ]
      }
    ]
  },
  "request_id": "req_25"
}
```

#### 3) 单次旅程足迹地图与路线
- **Method & Path**：`GET /api/v1/trips/{trip_id}/map`
- **Query 参数**：`day_index`（可选，不传返回全程路线与标点）
- **响应示例（200）**：
```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "trip_id": 2001,
    "day_index": 1,
    "days_available": [1, 2, 3, 4, 5],
    "waypoints": [
      {
        "seq": 1,
        "node_id": 30001,
        "day_index": 1,
        "happened_at": "2026-10-01T09:15:00+08:00",
        "location_name": "中山桥",
        "province": "甘肃省",
        "city": "兰州市",
        "lng": 103.828912,
        "lat": 36.059801,
        "photo_count": 6,
        "cover_thumb_url": "https://cdn.chufaya.example.com/u/10001/t/2001/a1_thumb.jpg",
        "content_summary": "黄河铁桥清晨光线特别柔和。",
        "preview_photos": [
          {
            "id": 50101,
            "thumb_url": "https://cdn.chufaya.example.com/u/10001/t/2001/a1_thumb.jpg"
          }
        ]
      },
      {
        "seq": 2,
        "node_id": 30020,
        "day_index": 1,
        "happened_at": "2026-10-01T14:00:00+08:00",
        "location_name": "甘肃省博物馆",
        "province": "甘肃省",
        "city": "兰州市",
        "lng": 103.776411,
        "lat": 36.065412,
        "photo_count": 3,
        "cover_thumb_url": "https://cdn.chufaya.example.com/u/10001/t/2001/a3_thumb.jpg",
        "content_summary": "铜奔马打卡成功！",
        "preview_photos": [
          {
            "id": 50102,
            "thumb_url": "https://cdn.chufaya.example.com/u/10001/t/2001/a3_thumb.jpg"
          }
        ]
      }
    ],
    "polyline": [
      { "lng": 103.828912, "lat": 36.059801 },
      { "lng": 103.776411, "lat": 36.065412 }
    ]
  },
  "request_id": "req_26"
}
```

---

### 3.8 扩展核心业务模块（v1.1 新增：足迹点亮 / 城市照片墙 / 语音写攻略 / 城市探索与天气推荐）

> 以下接口均需携带 `Authorization: Bearer <access_token>`，严格按当前登录用户做数据隔离与逻辑软删除。

#### 3.8.1 足迹地图点亮扩展接口（`/api/v1/footprints`）

1. **点亮城市足迹**：`POST /api/v1/footprints/cities/light`（返回 `201`）
   - 请求体：`{ "province": "四川省", "city": "成都市", "lng": 104.065735, "lat": 30.659462, "coord_type": "gcj02", "visited_date": "2026-10-05", "note": "火锅与大熊猫", "cover_key": null }`（内置热门城市可省略 `lng`/`lat`，自动补全中心坐标；`coord_type: "wgs84"` 自动纠偏为 GCJ-02）
   - 响应 `data`：`{ "is_newly_lit": true, "footprint": { "footprint_id": 1, "province": "四川省", "city": "成都市", "adcode": "510100", "center_lng": 104.065735, "center_lat": 30.659462, "visit_count": 1, "photo_count": 0, "first_visited_date": "2026-10-05", "last_visited_date": "2026-10-05", "light_source": "manual", "note": "火锅与大熊猫", "cover_url": null }, "summary": { "province_count": 1, "city_count": 1, "total_china_provinces": 34, "province_coverage_rate": 0.0294, "photo_count": 0 } }`
2. **编辑已点亮城市足迹**：`PATCH /api/v1/footprints/cities/{footprint_id}`（`200`，部分更新 `visited_date` / `note` / `cover_key` / `lng` / `lat`）
3. **取消点亮城市足迹**：`DELETE /api/v1/footprints/cities/{footprint_id}`（`200`，返回 `{ "deleted_footprint_id": 1 }`）
4. **已点亮省市列表与全局标点**：`GET /api/v1/footprints/cities`、`GET /api/v1/footprints/global`（支持 `province` / `city` / `bbox` 过滤，自动聚合该城照片墙存档数量与前 3 张缩略图预览）。

#### 3.8.2 城市旅行照片墙存档模块（`/api/v1/photo-wall`）

1. **单张或批量存档照片**：`POST /api/v1/photo-wall/photos`（返回 `201`，单次上限 50 张，支持 `auto_light_city: true` 自动点亮对应城市足迹）
   - 请求体：`{ "province": "四川省", "city": "成都市", "auto_light_city": true, "photos": [{ "object_key": "...", "thumb_key": "...", "title": "鹤鸣茶社", "caption": "...", "location_name": "人民公园", "taken_at": "2026-10-02T14:30:00+08:00", "lng": 104.056321, "lat": 30.656982, "mime_type": "image/jpeg", "tags": ["慢游"], "is_city_cover": false }] }`
   - 响应 `data`：`{ "province": "四川省", "city": "成都市", "footprint_id": 1, "city_auto_lit": true, "archived_count": 1, "items": [...] }`
2. **城市照片墙分组封面总览**：`GET /api/v1/photo-wall/cities`（Query：`province`、`q`）
3. **分页查询照片墙存档**：`GET /api/v1/photo-wall/photos`（Query：`city`、`province`、`tag`、`q`、`order=desc|asc`、`page`、`page_size`）
4. **单张详情 / 编辑 / 设为城市封面 / 删除**：
   - `GET /api/v1/photo-wall/photos/{photo_id}`
   - `PATCH /api/v1/photo-wall/photos/{photo_id}`
   - `POST /api/v1/photo-wall/photos/{photo_id}/set-cover`
   - `DELETE /api/v1/photo-wall/photos/{photo_id}`（删除当前封面时自动递补同城最新照片）

#### 3.8.3 旅游攻略管理与语音写攻略模块（`/api/v1/guides`）

1. **手动创建旅游攻略**：`POST /api/v1/guides`（返回 `201`，支持 `title`、`city`、`province`、`summary`、`content`、`days`、`budget`、`companion_type`、`tags`、`highlights`、`cover_key`、`status`）
2. **语音写攻略**：`POST /api/v1/guides/voice`（返回 `201`）
   - 请求体：`{ "transcript": "这周末和朋友去成都玩了三天，人均花了1500块...", "audio_key": "u/1/voice/v1.m4a", "duration_sec": 45, "save_as_draft": true }`
   - 说明：自动从语音口述稿识别城市、省份、天数、人均预算、同行方式、主题标签与实用避坑贴士，生成结构化 Markdown 攻略正文；`save_as_draft=false` 时仅返回结构化预览不入库；无有效转写文本返回 `400 / 60002`。
3. **追加语音口述段落**：`POST /api/v1/guides/{guide_id}/append-voice`（返回 `200`，向已有攻略追加结构化语音章节并合并新提取的标签、亮点与累计语音时长）
4. **攻略分页查询 / 详情 / 编辑 / 删除**：
   - `GET /api/v1/guides`（Query：`city`、`status`、`source_type`、`q`、`page`、`page_size`）
   - `GET /api/v1/guides/{guide_id}`
   - `PATCH /api/v1/guides/{guide_id}`
   - `DELETE /api/v1/guides/{guide_id}`

#### 3.8.4 城市探索与天气智能推荐模块（`/api/v1/explore`）

1. **国内城市探索列表**：`GET /api/v1/explore/cities`（Query：`province`、`tag`、`season`、`q`、`only_unvisited`，自动融合当前用户的足迹点亮与照片墙统计状态 `is_lit` / `visit_count` / `photo_count`）
2. **单城探索聚合详情**：`GET /api/v1/explore/cities/{city}`（返回城市画像、实时天气与出行指数、按天气打分排序的景点列表、当地美食、出行贴士与个人攻略数）
3. **城市实时天气与预报**：`GET /api/v1/explore/weather?city=杭州市`（优先命中 Redis `explore:weather:{adcode}` 30 分钟缓存，其次请求高德天气 API，未配置 Key 时平滑降级至内置区域天气基线，返回 `weather_category`、`travel_suitability_score`、`umbrella_needed`、`outdoor_suitable`、`dressing_advice`、`packing_checklist` 与 3 天 `forecast`）
4. **天气智能推荐**：`GET /api/v1/explore/recommendations`（Query：`city`、`preference`、`exclude_visited`、`limit`）
   - 传 `city`（`mode="city"`）：结合该城实时天气与偏好智能重排室内/室外景点（雨雪/酷暑/极寒优先推荐室内展馆与骑楼美食，晴好舒适优先推荐户外风景与 Citywalk），输出定制穿衣与装备清单；
   - 不传 `city`（`mode="national"`）：综合全国各城实时天气适宜度、当季匹配度、偏好标签与是否未点亮，输出推荐出行城市 Top N 榜单与推荐理由。

#### 3.8.5 v2.0 旅游爱好者体验升级扩展接口

1. **心愿单、多次感想时间轴与旅行勋章（`/api/v1/footprints`）**：
   - `POST /api/v1/footprints/wishlist`：将未去过城市加入「想去心愿单」（点亮该城时自动转正为 `visited`）；
   - `GET /api/v1/footprints/wishlist` / `DELETE /api/v1/footprints/wishlist/{footprint_id}`：查询/移出心愿单；
   - `POST /api/v1/footprints/cities/{footprint_id}/thoughts` / `DELETE /api/v1/footprints/cities/{footprint_id}/thoughts/{thought_id}`：追加与删除城市多次重游感想时间轴条目（支持日期、心情、同行人）；
   - `GET /api/v1/footprints/achievements`：获取 10 枚趣味旅行成就勋章及旅人称号；
   - `GET /api/v1/footprints/global` 新增 Query `year`（按年份过滤），响应扩展 `wishlist_markers`、`achievements` 与 `summary.years`。
2. **EXIF GPS 批量逆地理编码与 POI 搜索（`/api/v1/geo`）**：
   - `POST /api/v1/geo/regeo`：批量将 EXIF GPS（自动 `WGS-84 → GCJ-02`）解析为省/市/区/景点（高德 API + Redis 7 天缓存 + 本地兜底）；
   - `GET /api/v1/geo/poi?q=...&city=...`：检索国内景区与地点 POI。
3. **单次旅程与 Day 1/Day N 时间轴（`/api/v1/trips`）**：
   - `POST /api/v1/trips`、`GET /api/v1/trips`、`GET /api/v1/trips/{trip_id}`、`PATCH /api/v1/trips/{trip_id}`、`DELETE /api/v1/trips/{trip_id}`；
   - `POST /api/v1/trips/{trip_id}/nodes`（支持 `auto_light_city` 联动点亮城市）、`DELETE /api/v1/trips/{trip_id}/nodes/{node_id}`；
   - `POST /api/v1/trips/{trip_id}/generate-guide`：一键将旅程 `Day 1 → Day N` 时间轴节点与沿途城市照片墙自动组装为可编辑/分享的 Markdown 旅游攻略草稿（返回 `201` + `GuideDetailItem`）。
4. **全站一站式旅行搜索（`/api/v1/search`）**：
   - `GET /api/v1/search?q=...&limit=6`（支持游客免登录与登录态双模式）：一次检索内置 36 城宝藏库（含城市名、景点名与地道美食）；登录后同步聚合返回个人足迹/心愿单（`footprints`）、旅程（`trips`）、城市照片墙（`photos`）与旅游攻略（`guides`）。
5. **AI 语音攻略、云端 ASR、图文插图与公开只读分享（`/api/v1/guides`）**：
   - `POST /api/v1/guides/voice` 新增 `use_ai_polish`（配置 `LLM_API_KEY` 时启用大模型智能润色）与 `photo_ids`（关联个人照片墙插图）；
   - `POST /api/v1/guides/transcribe-audio`：Base64 音频上传云端 ASR 转写（需配置 `ASR_API_KEY`）；
   - `POST /api/v1/guides/{guide_id}/share`：生成公开只读分享码并自动发布；
   - `GET /api/v1/guides/shared/{share_code}`：免登录查看好友分享的只读攻略。
6. **游客免登录 36 城探索与周末出行推荐（`/api/v1/explore`）**：
   - `/explore/cities`、`/explore/cities/{city}`、`/explore/weather`、`/explore/recommendations` 全面开放游客免登录浏览；
   - `/explore/recommendations` 新增 `origin_city`（出发地距离与高铁/直飞耗时）、`trip_scope`（`weekend` / `short` / `long`）与 `window`（`now` / `weekend` 未来 3 天），并自动置顶心愿单好天气城市（`wishlist_good_weather: true`）。

---

### 3.9 运维健康检查

#### 服务健康检查
- **Method & Path**：`GET /healthz`（无需鉴权）
- **响应示例（200）**：
```json
{
  "status": "ok",
  "mysql": "up",
  "redis": "up",
  "version": "1.0.0"
}
```
