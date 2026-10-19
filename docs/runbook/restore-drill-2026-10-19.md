# 恢复演练记录 2026-10-19

- 演练时间：2026-10-19 17:04:21
- 演练库数：3（通过 2 / 失败 1）
- 命令：`python scripts/restore_drill.py --all`
- 方法：备份文件 → 复制到临时目录 → `PRAGMA integrity_check` → 逐表比对行数。**全程只读，未覆盖任何生产库。**

| 库 | 结果 | 备份文件 | 备份时间 | 体积 MB | integrity | 表数 | 源行数 | 备份行数 | 耗时 s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| base_data.db | ✅ | `C:/Users/Scarcity/Desktop/ART-db-backups/app/base_data/base_data_20261019_033035.db` | 2026-10-19 03:30 | 0.4 | ok | 7 | 1257 | 1257 | 0.02 |
| base_data.db | ❌ | — | — | — | 未找到任何备份文件 | — | — | — | — |
| base_data.db | ✅ | `C:/Users/Scarcity/Desktop/ART-db-backups/app/base_data/base_data_20261019_033035.db` | 2026-10-19 03:30 | 0.4 | ok | 7 | 1257 | 1257 | 0.02 |

## 结论

❌ 存在失败项，需排查后再依赖该备份。

> 下次演练：本记录日期 + 3 个月。
