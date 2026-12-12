# 「出发鸭」旅行照片整理与回忆留存 App（Monorepo）

面向旅游爱好者与生活记录者的个人旅行照片整理与回忆留存应用。项目遵循 [docs/PRD.md](./docs/PRD.md)、[docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) 与 [docs/API.md](./docs/API.md) 采用 Monorepo 单仓模式组织。

## 📱 下载 Android APK

可直接前往本仓库的 **[GitHub Releases 页面](https://github.com/CalmGyre/chufaya/releases/latest)** 下载最新版本的 `chufaya-*.apk` 安装包（由 GitHub Actions 自动打包发布）。

- **切换后端地址**：安装打开后，可在 **登录页底部** 或 **「我的」→「⚙ 系统与同步设置」** 中自定义局域网或公网 FastAPI 后端地址（如 `http://192.168.x.x:8000` 或 `https://api.example.com`），保存后即刻生效。
- **发布新版本 APK**：推送版本标签（例如 `git tag v1.0.1 && git push origin v1.0.1`），或在 GitHub 仓库 **Actions → Build and Release Android APK** 中手动点击 `Run workflow` 即可自动构建并更新 Release。

## 目录结构

```text
├── docs/                  # 产品需求、技术架构、API 契约与交互日志
├── backend/               # FastAPI + SQLAlchemy 2.0 Async + Alembic + Redis 后端工程
├── mobile/                # Uni-app (Vue 3 + TypeScript + Vite + Pinia) 移动端工程
├── deploy/                # 生产单机部署配置（docker-compose / Nginx / MySQL my.cnf）
├── docker-compose.yml     # 本地开发一键启动数据库（MySQL 8 + Redis 7 + MinIO）
└── .env.example           # 本地基础设施环境变量示例
```

## 本地一键启动指南

### 1. 一键启动数据库与基础设施（MySQL 8.0 + Redis 7 + MinIO）

```powershell
# 1) 在项目根目录复制环境变量（可选，均有本地默认值）
Copy-Item .env.example .env

# 2) 一键启动 MySQL、Redis、MinIO
docker compose up -d

# 查看容器健康状态
docker compose ps
```

### 2. 启动后端服务（FastAPI）

```powershell
cd backend
Copy-Item .env.example .env

# 安装依赖（推荐 uv）
# 注意：Windows 下若项目所在路径包含中文字符（如 Desktop\大三作业\出发鸭），
# 建议将虚拟环境指定到纯英文路径以避免 Python DLL 加载异常：
$env:UV_PROJECT_ENVIRONMENT = "$env:LOCALAPPDATA\chufaya-backend-venv"
uv sync --python 3.12

# 启动 FastAPI 开发服务（默认 http://127.0.0.1:8000）
& "$env:UV_PROJECT_ENVIRONMENT\Scripts\python.exe" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

> 若项目位于纯英文路径，可直接使用 `uv sync` 与 `uv run uvicorn app.main:app --reload --port 8000`。

启动后可访问：
- 健康检查（统一响应包装）：`http://127.0.0.1:8000/health`
- 运维探活接口：`http://127.0.0.1:8000/healthz`
- Swagger API 文档：`http://127.0.0.1:8000/docs`

运行后端代码检查与测试：

```powershell
$py = "$env:LOCALAPPDATA\chufaya-backend-venv\Scripts\python.exe"
& $py -m ruff check app tests
& $py -m pytest -v
```

### 3. 启动移动端（Uni-app）

```powershell
cd mobile

# 安装依赖
npm install

# 本地 H5 预览启动（默认 http://127.0.0.1:5173）
npm run dev:h5

# TypeScript 类型检查与生产编译验证
npm run type-check
npm run build:h5

# App 端开发编译（配合 HBuilderX / 手机基座调试）
npm run dev:app
```
