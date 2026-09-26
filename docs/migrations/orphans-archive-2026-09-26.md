# 孤儿库归档（2026-09-26，Q4 裁决执行）

## 这是什么

`data/` 下 8 个 **0 字节** .db 中的 7 个，经证据裁决（`docs/migrations/g04-decision-package-2026-09-26.md` Q4）确认为 **orphan（死文件）** 后移出 `data/`，原相对路径结构原样保留在本目录下。

**为什么移**：它们会让 G04 的迁移树长出 8 个空目录（`migrations/app/cattle_korea/` 等），并让"同名库消歧"更混乱 —— 7 个里每个的**真库**都在 `data/cattle_global/` 或 `data/app/` 另有一份非空版本。

## 已移动的 7 个（原路径 → 本目录下同结构）

| 原路径（data/ 下） | 判据 |
| --- | --- |
| `data/app/cattle_korea.db` | 全仓零引用 + 0 字节 + 备份亦空 |
| `data/app/cattle_paraguay.db` | 同上 |
| `data/cattle_fao.db` | 同上（真库在 `data/cattle_global/cattle_fao.db`） |
| `data/cattle_global/cattle_japan_estat.db` | 同上（真库在 `data/cattle_global/cattle_japan.db`；源名 `japan_estat`） |
| `data/cattle_global/unified.db` | 同上（真库在 `data/app/unified.db`，62 表） |
| `data/cattle_mexico.db` | 同上（真库在 `data/cattle_global/cattle_mexico.db`） |
| `data/cattle_paraguay.db` | 同上（真库在 `data/app/` 与 `data/cattle_global/`） |

## 明确**没有**移动的

- `data/app/data_sources.db`：**保留原位**。`backend/src/apps/crawler/infrastructure/repositories.py:399` 会解析该路径（`settings.DB_DIR_APP / "data_sources.db"`），判定为"待初始化/未激活"—— `sqlite3.connect` 只在被真正调用时才建库，删除后若隐藏调用触发会报"文件不存在"。

## 字节级留档

`deliverables/gstack/_backups/orphans-2026-09-26/`（MANIFEST.md：8 个文件 sha256 + 哪个移哪个留；8 个文件均为 0 字节，sha256 = 空串哈希 `e3b0c442…`）。

## 如何恢复（万一）

把本目录下 `data/` 子树里的文件移回仓库根的同名相对路径即可；随后重跑 `python backend/scripts/scan_db_catalog.py` 刷新联邦目录，并跑 `python backend/scripts/db_layout_check.py` 验证。

## 归档后的动作

- [x] 重跑 `scan_db_catalog.py` 刷新 `data/db_catalog.json`
- [x] `db_layout_check` 四规则全绿
- [ ] 观察期：几天后确认 `data/` 下没有**新生**的 0 字节库（若有，说明存在未发现的建库路径）
