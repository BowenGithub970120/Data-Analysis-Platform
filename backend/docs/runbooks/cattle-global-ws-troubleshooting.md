# Cattle Global — WebSocket 断连排查 Runbook

**适用版本**: Cattle Global DDD 模式 (v1.x)  
**最后更新**: 2026-08-01  
**作者**: 多库 (Docu) · 技术文档师

---

## 概述

Cattle Global 板块使用 WebSocket 连接向前端实时推送采集进度。WebSocket 端点路径为：

```
ws://{host}:{port}/api/v1/cattle-global/ws/progress
```

采集进度推送链路：

```
Collector._fetch_external() → JobManager.update_source() → WS broadcast → 前端 createCGProgressWS()
```

WS 断连会导致前端无法接收实时进度更新，依赖 30s 兜底超时恢复 UI。

---

## 1. 后端 WS 端点检查

### 1.1 检查 WS 端点是否可达

- [ ] **使用 websocat 或 wscat 测试连接**

  ```bash
  # 安装 websocat（如未安装）
  # cargo install websocat

  # 测试 WS 连接（需要认证 token）
  websocat "ws://localhost:8000/api/v1/cattle-global/ws/progress?token=$TOKEN"
  ```

  连接成功后应收到心跳或欢迎消息。如无法连接，检查以下项。

- [ ] **使用 curl 检查 HTTP 升级响应**

  ```bash
  curl -i -N \
    -H "Connection: Upgrade" \
    -H "Upgrade: websocket" \
    -H "Sec-WebSocket-Version: 13" \
    -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
    -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/ws/progress"
  ```

  期望响应：`HTTP/1.1 101 Switching Protocols`

### 1.2 检查 WS 连接数

- [ ] **查看当前活跃的 WS 连接数**

  ```bash
  # 通过 ss/netstat 查看 ESTABLISHED 连接
  ss -tnp | grep ":8000" | grep -c "ESTAB"

  # 或查看 uvicorn 日志中的连接信息
  tail -f logs/uvicorn.log | grep "websocket"
  ```

  预期连接数 ≤ 并发用户数。如果连接数异常高（> 预期用户数 × 2），可能存在连接泄漏。

### 1.3 检查后端进程状态

- [ ] **确认 uvicorn 进程正常运行**

  ```bash
  ps aux | grep uvicorn
  # 应看到类似:
  # uvicorn backend.main:app --host 0.0.0.0 --port 8000
  ```

- [ ] **检查进程内存和 CPU**

  ```bash
  top -p $(pgrep -f uvicorn)
  ```

  如果内存持续增长，可能存在 WS 连接未正确关闭导致的内存泄漏。

- [ ] **检查后端日志中的 WS 异常**

  ```bash
  grep -i "websocket\|ws_progress\|disconnect" logs/uvicorn.log | tail -50
  ```

  常见日志模式：
  - `WebSocket /ws/progress disconnected` — 正常断连
  - `WebSocket connection closed with code 1006` — 异常关闭
  - `ASGI callable returned without sending handshake` — WS 握手失败

### 1.4 重启 WS 服务（后端侧）

- [ ] **如果需要强制清理所有 WS 连接**

  ```bash
  # 重启 uvicorn 进程（会断开所有 WS 连接）
  kill -HUP $(pgrep -f uvicorn)
  # 或完全重启
  systemctl restart cattle-global-api  # 如果使用 systemd
  ```

---

## 2. 反向代理检查（Nginx）

### 2.1 检查 Nginx WS 配置

如果后端前有 Nginx 反向代理，必须配置 WebSocket 支持。

- [ ] **检查 Nginx 配置中的 WS 相关设置**

  ```nginx
  # 正确的 WS 反向代理配置
  location /api/v1/cattle-global/ws/ {
      proxy_pass http://backend:8000;
      proxy_http_version 1.1;
      proxy_set_header Upgrade $http_upgrade;
      proxy_set_header Connection "upgrade";
      proxy_set_header Host $host;
      proxy_set_header X-Real-IP $remote_addr;
      proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

      # 关键：延长超时时间
      proxy_read_timeout 3600s;
      proxy_send_timeout 3600s;
  }
  ```

- [ ] **验证配置已加载**

  ```bash
  nginx -t          # 测试配置语法
  nginx -s reload   # 重新加载
  ```

### 2.2 常见 Nginx 配置问题

| 问题 | 症状 | 修复 |
|------|------|------|
| 缺少 `Upgrade` 头 | WS 连接立即失败，返回 400/426 | 添加 `proxy_set_header Upgrade $http_upgrade;` |
| 缺少 `Connection "upgrade"` | WS 升级失败 | 添加 `proxy_set_header Connection "upgrade";` |
| `proxy_read_timeout` 过短 | WS 在固定时间（如 60s）后断连 | 延长至 ≥ 3600s |
| `proxy_buffering on` | WS 消息延迟或批量发送 | 添加 `proxy_buffering off;` |
| 负载均衡未启用 sticky session | 多实例下 WS 连接到不同后端 | 配置 `ip_hash` 或 sticky cookie |

### 2.3 检查负载均衡器

如果使用 AWS ALB、GCLB 或 HAProxy：

- [ ] **检查 ALB/NLB 的 idle timeout**

  AWS ALB 默认 idle timeout 为 60 秒，会导致 WS 连接在 60s 后断开。建议调整为 ≥ 3600s。

- [ ] **检查 HAProxy 配置**

  ```
  timeout tunnel 3600s  # WebSocket 隧道超时
  timeout client  3600s
  timeout server  3600s
  ```

---

## 3. 客户端排查

### 3.1 浏览器控制台诊断

- [ ] **打开浏览器开发者工具 → Console**

  查看是否有 WS 相关错误：

  ```
  WebSocket connection to 'ws://...' failed
  WebSocket is closed before the connection is established
  ```

- [ ] **检查 Network 面板 → WS 标签**

  1. 筛选类型为 `WS`
  2. 点击 `/ws/progress` 连接
  3. 查看 Messages 标签 — 应有进度消息推送
  4. 查看 Frames 标签 — 查看连接状态码

- [ ] **查看 WS readyState**

  在控制台执行：

  ```javascript
  // 查找页面上的 WebSocket 实例
  // 通常存储在组件状态中，可通过 Vue DevTools 查看
  ```

  | readyState | 值 | 说明 |
  |-----------|-----|------|
  | CONNECTING | 0 | 正在连接 |
  | OPEN       | 1 | 已连接，正常 |
  | CLOSING    | 2 | 正在关闭 |
  | CLOSED     | 3 | 已关闭 |

### 3.2 检查前端 WS 实现

前端 WS 连接由 `cattle-global-ddd.ts` 中的 `createCGProgressWS()` 创建。

- [ ] **检查认证 Token**

  WS 连接需要在 URL 中传递认证 token。确认浏览器中 JWT token 未过期。

  ```javascript
  // 在浏览器控制台检查
  localStorage.getItem("token"); // 或其他 token 存储位置
  ```

- [ ] **检查 Feature Flag**

  ```javascript
  // 确认 DDD 模式已启用
  import.meta.env.VITE_CATTLE_GLOBAL_USE_DDD_MODE === 'true'
  ```

### 3.3 前端手动重连

- [ ] **刷新页面** — 最简单的方式，会重新建立 WS 连接
- [ ] **重新触发采集** — 点击"运行"按钮，前端会自动创建新的 WS 连接
- [ ] **清除缓存** — 如 Pinia Store 中的 5 分钟 TTL 缓存导致展示过期数据

---

## 4. 前端 30s 兜底机制说明

### 4.1 机制原理

`CattleGlobalPanel.vue` 中实现了一个 30 秒兜底超时：

```
建立 WS 连接 → 调用 startCGDDDFetchAll() → 后端返回 { jobId, totalSources }
  → WS 推送 onProgress / onAllCompleted
  → 若 30s 内 WS 无任何消息 → 自动恢复按钮状态
```

### 4.2 用户侧表现

| 场景 | 用户看到的 | 实际情况 |
|------|-----------|---------|
| WS 正常 | 右下角进度条实时更新 | 正常 |
| WS 断连，采集仍在运行 | 进度条停在某个值不动 → 30s 后按钮恢复 → 可再次点击查看状态 | 后端采集正常，仅前端无法接收进度 |
| WS 断连，采集失败 | 同上，但后端采集已失败 | 需要查看日志确认 |

### 4.3 如何手动恢复

- [ ] **等待 30 秒** — 按钮自动恢复可点击状态
- [ ] **刷新页面** — 重新建立所有连接
- [ ] **检查采集结果** — 即使 WS 断连，采集结果仍可通过以下方式确认：

  ```bash
  # 查看采集日志
  curl -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/logs/{name}"

  # 查看数据源状态
  curl -H "Authorization: Bearer $TOKEN" \
    "http://localhost:8000/api/v1/cattle-global/sources/{name}"
  ```

---

## 5. 常见原因和修复

### 5.1 防火墙 / 安全组

**症状**: WS 连接立即失败，`WebSocket connection to 'ws://...' failed`

- [ ] **检查服务器防火墙规则**

  ```bash
  # Linux iptables
  iptables -L -n | grep 8000

  # Windows 防火墙
  netsh advfirewall firewall show rule name=all | findstr 8000
  ```

- [ ] **检查云服务商安全组** — 确认入站规则允许 WS 端口（通常与 HTTP 同端口 8000）
- [ ] **检查企业网络代理** — 某些企业代理不支持 WebSocket 协议升级，需要配置直连

### 5.2 负载均衡超时

**症状**: WS 连接在固定时间（如 60s、300s）后断连

- [ ] 检查所有中间层（ALB、Nginx、HAProxy）的超时配置（参考 §2）
- [ ] 添加 WS 层面的心跳/keep-alive（客户端定时发送 ping）

### 5.3 后端重启

**症状**: WS 突然断开，所有连接同时断连

- [ ] 检查后端进程重启时间

  ```bash
  ps -eo pid,lstart,cmd | grep uvicorn
  ```

- [ ] 检查是否因代码热重载（`--reload`）导致 uvicorn 重启
- [ ] 生产环境禁用 `--reload` 参数

### 5.4 认证 Token 过期

**症状**: WS 连接被拒绝，返回 401 或 403

- [ ] 检查 `/ws/progress` 端点的认证依赖（`get_current_user`）是否正确配置
- [ ] 确认 WS URL 中包含有效的 token 参数
- [ ] 刷新页面获取新的 JWT token

### 5.5 高并发连接耗尽

**症状**: 新 WS 连接无法建立，已有连接正常

- [ ] 检查 uvicorn 的 worker 数和最大连接数配置

  ```bash
  # 查看当前启动参数
  ps aux | grep uvicorn
  ```

- [ ] 增加 worker 数或使用 `--limit-max-connections`

  ```bash
  uvicorn backend.main:app --workers 4 --limit-max-connections 1000
  ```

---

## 附录 A: WS 消息格式

### 服务端 → 客户端

```json
// 进度更新
{
  "type": "progress",
  "source": "usa",
  "table": "nass_cattle_inventory",
  "status": "fetching",
  "progress": 12,
  "total": 37,
  "message": "Downloading NASS cattle inventory data..."
}

// 全部完成
{
  "type": "all_completed",
  "jobId": "uuid-string",
  "totalSources": 44,
  "completedSources": 44,
  "failedSources": 0
}

// 错误
{
  "type": "error",
  "source": "canada",
  "message": "ConnectionError: VPN proxy unreachable"
}
```

### 客户端 → 服务端

客户端通常不发送消息，仅接收推送。WS 连接建立后服务端自动开始推送。

## 附录 B: 诊断命令速查

```bash
# 测试 WS 端点连通性
websocat "ws://localhost:8000/api/v1/cattle-global/ws/progress?token=$TOKEN"

# 查看当前活跃连接
ss -tnp | grep ":8000"

# 检查 Nginx WS 配置
grep -A 10 "location.*ws" /etc/nginx/sites-enabled/*

# 查看后端 WS 日志
grep -i "websocket" logs/uvicorn.log | tail -20

# 检查进程状态
ps aux | grep uvicorn

# 检查内存使用
free -h && ps -eo pid,rss,cmd | grep uvicorn

# 手动触发采集测试 WS 推送
curl -X POST -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/api/v1/cattle-global/fetch/brazil"
```
