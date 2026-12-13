#!/usr/bin/env bash
set -euo pipefail

# 「出发鸭」服务器后端一键热更新脚本（带 GitHub HTTP/1.1 重试与国内镜像兜底）
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "$ROOT_DIR"

echo "📥 正在拉取最新代码..."
PULLED=0
for i in 1 2 3; do
  if git -c http.version=HTTP/1.1 pull origin main; then
    PULLED=1
    break
  fi
  echo "⚠️ 第 ${i} 次直连 GitHub 拉取失败，2 秒后重试..."
  sleep 2
done

if [ "$PULLED" -ne 1 ]; then
  echo "🔄 切换国内加速镜像拉取 main 分支..."
  git pull https://gh-proxy.com/https://github.com/CalmGyre/chufaya.git main
fi

echo "🚀 正在重建并平滑更新后端 api 容器（保留数据库与照片数据）..."
docker compose --env-file deploy/.env.ip -f deploy/docker-compose.ip.yml up -d --build api
echo "✅ 后端服务更新完成！"
