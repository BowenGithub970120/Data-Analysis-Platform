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
COPY backend/requirements.txt /tmp/requirements.txt

# 分离依赖：核心运行时 vs 爬虫（可选）
# playwright 浏览器依赖不在生产镜像中安装（如需爬虫，另起 beef_crawler 容器）
RUN pip install --no-cache-dir --user -r /tmp/requirements.txt

# 创建非特权用户
RUN useradd --create-home --shell /bin/bash appuser
ENV PATH=/home/appuser/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV APP_ENV=production
ENV BACKEND_PORT=8002

# ── 复制应用代码 ───────────────────────────────────────────────────────────
COPY --chown=appuser:appuser backend/ /app/backend/
COPY --chown=appuser:appuser database/ /app/database/
COPY --chown=appuser:appuser library/ /app/library/
COPY --chown=appuser:appuser supabase/ /app/supabase/

# 健康检查（纯 Python，无须 curl/wget）
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8002/health')"

USER appuser
EXPOSE 8002

# Multi-worker via uvicorn (4 workers for CPU concurrency)
# Redis rate limiter (process-shared) avoids in-memory race conditions
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8002", "--workers", "4"]
