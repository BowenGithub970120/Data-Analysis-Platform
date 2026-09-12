# HTTPS 自托管配置（替代腾讯云 CLB/WAF 终结）

交付文档《部署设计》要求生产环境 HTTPS；不上腾讯云时由本目录的 Nginx 反向代理承担 TLS 终结 + HTTP→HTTPS 跳转 + 安全响应头。

## 文件

- `nginx-tls.conf` — Nginx 站点配置（TLS 终结 + 反代后端 8002 + 静态前端）
- `certs/` — 证书目录（放 `fullchain.pem` / `privkey.pem`）

## 快速启用

1. 准备证书（二选一）：
   - 正式域名：Let's Encrypt 免费签发
     ```
     certbot certonly --standalone -d your-domain.com
     cp /etc/letsencrypt/live/your-domain.com/fullchain.pem docker/nginx/certs/
     cp /etc/letsencrypt/live/your-domain.com/privkey.pem  docker/nginx/certs/
     ```
   - 内网/自用：自签（浏览器会告警，仅限信任设备）
     ```
     openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
       -keyout docker/nginx/certs/privkey.pem \
       -out docker/nginx/certs/fullchain.pem \
       -subj "/CN=art.local"
     ```

2. 启动 Nginx（任选其一）：

   ```bash
   # 宿主机直接跑
   nginx -c "$(pwd)/docker/nginx/nginx-tls.conf"

   # 或容器化
   docker run -d --name art-nginx --restart unless-stopped \
     -p 80:80 -p 443:443 \
     -v "$(pwd)/docker/nginx/nginx-tls.conf:/etc/nginx/conf.d/default.conf:ro" \
     -v "$(pwd)/docker/nginx/certs:/etc/nginx/certs:ro" \
     -v "$(pwd)/dist:/srv/art/dist:ro" \
     nginx:1.27-alpine
   ```

3. 验证：
   ```bash
   curl -I http://your-host/          # 应 301 → https
   curl -I https://your-host/healthz  # 应 200
   curl -I https://your-host/readyz   # 应 200（DB 就绪时）
   ```

## 与交付文档的对应

| 文档要求        | 本配置实现                                                 |
| --------------- | ---------------------------------------------------------- |
| TLS 1.2+ 终结   | ssl_protocols TLSv1.2 TLSv1.3                              |
| 80→443 强制跳转 | server 80 → 301                                            |
| HSTS            | Strict-Transport-Security（1 年，含子域）                  |
| 响应头安全基线  | X-Frame-Options / X-Content-Type-Options / Referrer-Policy |
| WebSocket 反代  | /api/v1/cattle-global/ws/progress Upgrade 头               |
