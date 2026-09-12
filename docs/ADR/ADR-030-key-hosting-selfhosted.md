# ADR-030: L4 密钥托管替代方案（自托管，不上腾讯云）

- 状态：Accepted
- 日期：2026-09-12
- 背景：交付文档《安全设计》L4 要求密钥托管（原方案为腾讯云 SSM）。用户决策**不上腾讯云**后，SSM 项不适用，需自托管替代。
- 关联：`deliverables/engineering-assurance/审查-交付文档差距-2026-09-12.md` P2-9

## 现状

- 全部密钥集中在 `backend/.env.local`（不走 git）；`.env.example` 只含占位符。
- 单机自托管部署（docker + 自建 nginx TLS），无 K8s、无多集群。
- 敏感项：Supabase service key / anon key、`STATS_NZ_API_KEY`、COMTRADE API key、LLM API keys、`PROXY_HTTP` 等。

## 选型对比

| 方案 | 运维成本 | 防护强度 | 适配单机自托管 | 结论 |
| --- | --- | --- | --- | --- |
| **A. 现状加固**：`.env.local`（chmod 600）+ 磁盘级加密（BitLocker）+ 备份加密 | 零 | 中（防远程窃取弱于防物理/磁盘） | ✅ | **现阶段采用** |
| **B. doppler**（SaaS secrets，CLI `doppler run` 注入） | 低（免自建，免费档够用） | 中高（集中管理+审计+回滚） | ✅ 但引入外部 SaaS 依赖 | **多机/团队化时升级到 B** |
| C. 自建 Vault | 高（常驻服务+unseal+备份） | 高 | ❌ 单机部署 Vault 是过度设计 | 不采用 |
| D. 加密 env 文件（Fernet + 主密钥） | 中 | 假性安全（主密钥同机存放，鸡生蛋） | ⚠️ | 不采用 |

## 决策

1. **现阶段（单机）采用方案 A**，硬化措施：
   - `backend/.env.local` 权限收紧为仅当前用户可读（Windows: icacls；Linux: chmod 600）；
   - 部署盘启用 BitLocker/LUKS 磁盘加密（防磁盘失窃/镜像泄露）；
   - 备份 `.env.local` 时一并加密（不进 git、不进明文备份包）；
   - `.env.local` 中密钥按季度轮转检查（对照安全设计§密钥轮转 90 天）。
2. **触发升级条件**（满足任一即迁到 doppler 方案 B）：
   - 部署扩到 ≥2 台机器或引入团队协作；
   - 出现密钥泄露事件或合规要求集中审计；
   - 密钥数量/轮转频率超出手工维护成本。
3. 迁移路径（届时执行）：`doppler setup` → secrets 迁入 → 启动命令改为 `doppler run -- uvicorn ...` → 删除 `.env.local` 明文。
4. 代码层不做任何改动：配置读取仍走 `core/config.py` + 环境变量，方案 A/B 对应用透明，未来切换零代码成本。

## 后续动作

- [ ] 部署机执行 `.env.local` 权限收紧 + 磁盘加密确认（部署时人工操作）
- [ ] 密钥清单与轮转记录表（人工维护，建议放离线密码管理器）
