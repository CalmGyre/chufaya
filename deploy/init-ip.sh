#!/usr/bin/env bash
set -euo pipefail

# 「出发鸭」公网 IP 无域名一键部署脚本
# 用法：bash deploy/init-ip.sh <你的服务器公网IP> [API端口,默认8000] [MinIO端口,默认9000]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

PUBLIC_IP="${1:-}"
API_PORT="${2:-8000}"
MINIO_API_PORT="${3:-9000}"

if [ -z "$PUBLIC_IP" ]; then
  read -rp "请输入你的服务器公网 IP（例如 1.2.3.4）: " PUBLIC_IP
fi

PUBLIC_IP="$(echo "$PUBLIC_IP" | xargs)"
if [ -z "$PUBLIC_IP" ]; then
  echo "❌ 未提供公网 IP，已取消。"
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "❌ 未检测到 Docker，请先安装 Docker 和 Docker Compose 插件。"
  exit 1
fi

gen_secret() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex "$1"
  else
    tr -dc 'a-f0-9' </dev/urandom | head -c $(( $1 * 2 ))
  fi
}

ENV_IP_FILE="${SCRIPT_DIR}/.env.ip"
BACKEND_ENV_FILE="${ROOT_DIR}/backend/.env"

if [ -f "$ENV_IP_FILE" ] && [ -f "$BACKEND_ENV_FILE" ]; then
  echo "ℹ️ 检测到已有配置 (${ENV_IP_FILE} 与 ${BACKEND_ENV_FILE})，将保留现有密码与数据，仅更新公网 IP 并重启服务。"
  sed -i.bak "s|^PUBLIC_IP=.*|PUBLIC_IP=${PUBLIC_IP}|" "$ENV_IP_FILE" && rm -f "${ENV_IP_FILE}.bak"
  sed -i.bak "s|^API_PORT=.*|API_PORT=${API_PORT}|" "$ENV_IP_FILE" && rm -f "${ENV_IP_FILE}.bak"
  sed -i.bak "s|^MINIO_API_PORT=.*|MINIO_API_PORT=${MINIO_API_PORT}|" "$ENV_IP_FILE" && rm -f "${ENV_IP_FILE}.bak"
  sed -i.bak "s|^S3_ENDPOINT_URL=.*|S3_ENDPOINT_URL=http://${PUBLIC_IP}:${MINIO_API_PORT}|" "$BACKEND_ENV_FILE" && rm -f "${BACKEND_ENV_FILE}.bak"
  sed -i.bak "s|^S3_PUBLIC_BASE_URL=.*|S3_PUBLIC_BASE_URL=http://${PUBLIC_IP}:${MINIO_API_PORT}/chufaya-media|" "$BACKEND_ENV_FILE" && rm -f "${BACKEND_ENV_FILE}.bak"
else
  echo "🔐 正在生成随机高强度生产密码与 JWT 密钥..."
  MYSQL_ROOT_PASSWORD="$(gen_secret 16)"
  MYSQL_PASSWORD="$(gen_secret 16)"
  REDIS_PASSWORD="$(gen_secret 16)"
  MINIO_ROOT_USER="chufaya_minio"
  MINIO_ROOT_PASSWORD="$(gen_secret 16)"
  JWT_ACCESS_SECRET="$(gen_secret 24)"
  JWT_REFRESH_SECRET="$(gen_secret 24)"
  S3_BUCKET="chufaya-media"

  cat > "$ENV_IP_FILE" <<EOF
PUBLIC_IP=${PUBLIC_IP}
API_PORT=${API_PORT}
MINIO_API_PORT=${MINIO_API_PORT}
MINIO_CONSOLE_PORT=9001

MYSQL_ROOT_PASSWORD=${MYSQL_ROOT_PASSWORD}
MYSQL_DATABASE=chufaya
MYSQL_USER=chufaya
MYSQL_PASSWORD=${MYSQL_PASSWORD}

REDIS_PASSWORD=${REDIS_PASSWORD}

MINIO_ROOT_USER=${MINIO_ROOT_USER}
MINIO_ROOT_PASSWORD=${MINIO_ROOT_PASSWORD}
S3_BUCKET=${S3_BUCKET}
EOF

  cat > "$BACKEND_ENV_FILE" <<EOF
# 自动生成的「出发鸭」公网 IP 生产配置
APP_NAME=出发鸭 API
APP_ENV=production
APP_DEBUG=false
APP_VERSION=1.0.0
API_V1_PREFIX=/api/v1
CORS_ORIGINS=["http://localhost","https://localhost","capacitor://localhost","http://${PUBLIC_IP}:${API_PORT}"]

MYSQL_HOST=mysql
MYSQL_PORT=3306
MYSQL_USER=chufaya
MYSQL_PASSWORD=${MYSQL_PASSWORD}
MYSQL_DATABASE=chufaya
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20
DB_ECHO=false

REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=${REDIS_PASSWORD}

JWT_ACCESS_SECRET=${JWT_ACCESS_SECRET}
JWT_REFRESH_SECRET=${JWT_REFRESH_SECRET}
JWT_ALGORITHM=HS256
JWT_ACCESS_EXPIRE_MINUTES=120
JWT_REFRESH_EXPIRE_DAYS=30

S3_ENDPOINT_URL=http://${PUBLIC_IP}:${MINIO_API_PORT}
S3_ACCESS_KEY=${MINIO_ROOT_USER}
S3_SECRET_KEY=${MINIO_ROOT_PASSWORD}
S3_BUCKET=${S3_BUCKET}
S3_REGION=cn-east-1
S3_PUBLIC_BASE_URL=http://${PUBLIC_IP}:${MINIO_API_PORT}/${S3_BUCKET}
S3_PRESIGN_EXPIRE_SECONDS=900

# 以下第三方 Key 为可选配置，按需补充后执行 docker compose 重启即可
AMAP_WEB_KEY=
OPEN_METEO_ENABLED=true
LLM_API_KEY=
ASR_API_KEY=
EOF

  chmod 600 "$ENV_IP_FILE" "$BACKEND_ENV_FILE"
fi

echo "🚀 正在构建并启动 MySQL + Redis + MinIO + FastAPI 后端..."
cd "$ROOT_DIR"
docker compose --env-file "$ENV_IP_FILE" -f deploy/docker-compose.ip.yml up -d --build

echo ""
echo "========================================================"
echo "✅ 启动命令已执行完成！请等待约 15~30 秒让数据库初始化完成。"
echo ""
echo "1) 务必在云服务器安全组 + 系统防火墙放行入站 TCP 端口："
echo "   - ${API_PORT}（后端 API）"
echo "   - ${MINIO_API_PORT}（照片上传与访问）"
echo ""
echo "2) 验证后端是否就绪："
echo "   curl http://${PUBLIC_IP}:${API_PORT}/health"
echo "   看到 \"status\":\"ok\" 即表示部署成功！"
echo ""
echo "3) 手机 APK 内填写的后端地址："
echo "   http://${PUBLIC_IP}:${API_PORT}"
echo ""
echo "4) 如需打包「朋友免配置直连版」APK，可在 GitHub Actions 填入："
echo "   api_base_url = http://${PUBLIC_IP}:${API_PORT}/api/v1"
echo "========================================================"
