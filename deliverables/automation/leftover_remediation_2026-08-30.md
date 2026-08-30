# 跨源新鲜度遗留项修复（cepea / ipea / grace）

**日期**：2026-08-30 **关联提交**：待提交（独立 commit，不与乌拉圭/跨源前两轮混）

---

## 1. CEPEA `cepea_precos` 抓取停滞

### 根因（关键发现）

数据冻结在 **2026-07-31** 并非上游停滞，而是 **`agrobr` 是未声明依赖**：

- `brazil_cepea.py` 在 `_fetch_agrobr_cepea` 内 `from agrobr import cepea`（懒加载）；
- 但 `backend/requirements.txt` 与 `pyproject.toml` **均未声明 agrobr**；
- 干净环境（CI/生产）`import agrobr` 抛 `ModuleNotFoundError` → 8 个产品全部 `except` 跳过 → 写出 0 行 → 数据被冻结在上次成功写入日期；
- 此前监控看到 `row_count=0` 误判为"上游停滞"，实为依赖缺失的静默失败。

### 修复

1. **`backend/requirements.txt` 补 `agrobr>=1.1.0`**（Crawlers 段，附注释说明漏列后果）。
2. **实跑 `fetch_brazil_cepea` 刷新本地库**：沙箱实测可连通 cepea.org.br（HTTP 200 + 解析 15 条/产品），`inserted=120, errors=0`，`cepea_precos` MAX 由 2026-07-31 → **2026-08-28**（daily SLO 内）。
3. **移除 `brazil.cepea_precos` 白名单豁免**（test `FRESHNESS_WHITELIST` + `freshness_scan.WHITELIST_TABLES`）——根因已修，不应再掩盖；未来若真停滞测试会如实报警。

---

## 2. GRACE `grace_tws` 自动刷新

### 根因

`_download_grace_csv` 原逻辑：

```python
if os.path.exists(dest) and not force:
    return dest   # ← 短路：本地文件存在即返回，即使配了 GRACE_CSV_URL 也永不下载
```

导致自动刷新路径**形同虚设**——只要 `data/grace/` 下有过期 CSV，配置 URL 也无济于事。

### 修复（`grace_adapter.py`）

- 改为：未配置 URL → 复用本地；**已配置 URL → 仅当本地缺失 / 超 90 天新鲜度窗口 / `force=True` 才下载**，否则复用本地（避免每次重下 530MB+）；
- 下载失败优雅回退本地 CSV（若存在）；
- 新增 `_file_older_than(path, days)` 新鲜度判定；`import time`。
- 仍受限于 **需配置 `GRACE_CSV_URL`**（数据治理 2026-08-24 要求真实数据人工接入，禁止合成兜底）——配置后自动刷新即生效。

---

## 3. IPEA `ABATE12_*` / `IFS12_BEEFB12` 序列

### 结论：**滞后，非停更** → 保留序列 + 白名单，未注销

- 适配器逻辑正确（全量拉取 + 增量跳过水位线），无本地 bug；
- `ABATE12`（区域屠宰）序列 IPEA 官方发布滞后常见 **4–8 个月**，MAX=2026-03 / `IFS12`=2026-06 属正常节奏，非序列废止；
- 沙箱无法连通 `ipeadata.gov.br`（urllib/WebFetch 均超时），**无法在线确认上游**，故保守处理：不注销（注销会丢失可能有效的滞后数据），维持白名单。

### 修复（`brazil_ipea.py`，可观测性增强）

- 序列化后若上游最新值距今 **>120 天**，显式 `logger.warning` 区分"正常增量"与"上游滞后/疑似停更"，避免静默陈旧；
- 持续超半年再评估注销。

---

## 验证

- `pytest test_data_integrity.py -o addopts=""`：**17 passed**（cepea 已不再失败，ipea/grace/agridata 按白名单豁免）；
- `ruff check` 本变更 4 文件：**All checks passed**（`brazil_cepea.py` 的 I001 导入排序为**既有预存在问题、不在本变更集**，husky 仅校验暂存文件故不影响提交）；
- CEPEA 刷新为本地数据操作（DB 被 gitignore，不入提交），根因修复保证后续运行自动刷新。

## 仍需人工介入（非代码可解）

- **GRACE**：提供 `GRACE_CSV_URL`（指向转换后的 GSFC 网格 CSV 或转换管线产物）以激活自动刷新；
- **IPEA**：若未来确认 `ABATE12`/`IFS12` 序列真的废止/更名，从 `brazil_ipea.IPEA_SERIES` 与采集器注销；
- **CEPEA 生产环境**：确保部署时 `pip install -r requirements.txt` 含 agrobr（已声明）。
