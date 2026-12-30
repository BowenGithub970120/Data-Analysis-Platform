# ─────────────────────────────────────────────────────────────────────────────
# Dockerfile — 后端 API 服务
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.10-slim

WORKDIR /app

# ── 安装系统依赖（精简：仅核心运行时）────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# ── 安装 Python 依赖 ───────────────────────────────────────────────────────
# 依赖真相源 = 仓库根 pyproject.toml。
# backend/requirements.txt 已于 2026-10-28 从版本库移除（2026-12-30 统一到
# pyproject：CI / Docker / pip-audit 三处同源）。
#
# 构建 wheel 需要源码在构建上下文内，故先 COPY pyproject.toml 与 backend/。
COPY pyproject.toml /app/pyproject.toml
COPY backend/ /app/backend/

# 分离依赖：核心运行时 vs 爬虫（可选）
# playwright 浏览器依赖不在生产镜像中安装（如需爬虫，另起 beef_crawler 容器）；
# 可选领域集成用 extras 安装：pip install ".[ml,market-data,crawler]"
RUN pip install --no-cache-dir .

# 创建非特权用户
RUN useradd --create-home --shell /bin/bash appuser
ENV PATH=/home/appuser/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV APP_ENV=production
ENV BACKEND_PORT=8002

# ── 复制应用代码 ───────────────────────────────────────────────────────────
# 注：library/ 已不入版本库（策略模板改为以 DB 为准，见
# backend/src/apps/system/infrastructure/quant_bridge/template_registry.py），
# 故 2026-12-30 移除原 COPY library/ 一行 —— 它让干净检出必然 build 失败。
COPY --chown=appuser:appuser database/ /app/database/
COPY --chown=appuser:appuser supabase/ /app/supabase/

# 健康检查（纯 Python，无须 curl/wget）
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8002/health')"

USER appuser
EXPOSE 8002

# 单 worker：SQLite 是唯一真相源且只有单写者（ADR-034 / ADR-048:16）。
# 2026-12-30 由 --workers 4 改为 1：多 worker 会让同一批采集/写入在多个进程里
# 争同一把写锁，容器化并不能绕过单写者纪律。读并发扩展走 ADR-047 层 2
# （读路径卸载），不在这里用进程数硬扛。
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8002", "--workers", "1"]
