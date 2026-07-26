#!/bin/sh
set -e

# 运行时注入环境变量：将 env.template.js 中的占位符替换为实际环境变量值
ENV_TEMPLATE="/usr/share/nginx/html/assets/env.template.js"
ENV_OUTPUT="/usr/share/nginx/html/assets/env.js"

if [ -f "$ENV_TEMPLATE" ]; then
  envsubst < "$ENV_TEMPLATE" > "$ENV_OUTPUT"
  echo "[entrypoint] env.js generated from env.template.js"
else
  # 向后兼容：如果没有模板文件则创建空 env.js
  echo 'window.__ENV__ = {};' > "$ENV_OUTPUT"
  echo "[entrypoint] env.template.js not found, created empty env.js"
fi

exec "$@"
