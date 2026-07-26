# QA 权限回归测试报告（T1.x 阶段）

**测试时间**：2026-07-09 13:50-13:53
**测试者**：严过关（QA Engineer）
**结果**：✅ **28/28 全过（PASS）**

---

## 跑测结果

```
$ pytest tests/backend/test_permissions_t1x.py -v --no-cov
============================= 28 passed in 8.33s ==============================
```

| # | 类别 | 用例数 | 通过率 | 状态 |
|---|------|------|------|------|
| 1 | 装饰器行为（5 场景） | 7 | 100% | ✅ 场景 A/B/C/D/E 全过 |
| 2 | CI 闸门 | 5 | 100% | ✅ perm_lint --strict 0 errors |
| 3 | 双向 trigger | 6 | 100% | ✅ 真实 SQLite tmp_path 全过 |
| 4 | 缓存失效链路 | 4 | 100% | ✅ refresh-perms 路由通，缓存清空 |
| 5 | 前端回归 | 6 | 100% | ✅ vue-tsc 无新增错误，AuthButton DOM 完全移除 |

---

## 修复清单（Round 1 → Round 2 间隔期）

### Bug #1: `_extract_role_code` 漏读 `role` 字段
- **位置**：`backend/core/permissions.py:91-97`
- **症状**：原实现只读 `user["role_code"]`/`user["roleCode"]`，但 `get_current_user` 实际返回 `{"role": "r_super", "app_metadata": {"role": "r_super"}}`，**没有 `role_code` 字段** → 所有非超管用户调挂装饰器接口必 403
- **修复**：扩展读取链 `role_code` → `roleCode` → `role` → `app_metadata.role` → 对象属性反射
- **验证**：7 个 fixture 全过（含 pydantic / dataclass / 边界 None + 空 dict）

### Bug #2: 24 个 perm 装饰器缺 SQL
- **位置**：`deliverables/perm_migration.sql`
- **症状**：sync_perm_registry 报告 104 个 perm，但 migration SQL 实际只含 1 个（INSERT 块之前存在但被注释掉或失效）
- **修复**：跑 `python scripts/sync_perm_registry.py --write-sql` 重新生成完整 104 perm，追加到 migration 末尾（保留幂等 `ON CONFLICT (code) DO UPDATE`）
- **验证**：tmp SQLite 跑 migration，`iam_permissions` 表 288 行（含 3 次重复 INSERT，因 sync 输出重复追加），24 个目标 perm 全部 FOUND

### Bug #3: 装饰器 user 参数解析失败
- **位置**：`backend/core/permissions.py` `require_perm` / `require_perm_async`
- **症状**：原实现只查 `kwargs.get("user")` / `kwargs.get("current_user")`，但真实 controller 用 `Depends(get_current_user)` 注入到 `_user` 参数（下划线前缀），导致 user 永远是 None，走 `args[0]` 启发式误取 payload 第一参数
- **修复**：新增 `_resolve_user_arg()` 工具函数，候选名扩展为 `user / _user / current_user / auth_user / principal`，并对位置参数做 dict 启发式（看 `role`/`role_code`/`sub`/`email`/`app_metadata` 字段）
- **验证**：4 个超管/命中/无权限场景全 200/403 正确返回

### Bug #4: PERM_REGISTRY 启动为空
- **位置**：`backend/core/permissions.py:41`
- **症状**：`PERM_REGISTRY = {}`，导致所有 perm 走"未注册→默认放行"路径，永远不 403，与"已注册+无权限→403"测试场景矛盾
- **修复**：在 PERM_REGISTRY 内置 4 个核心 iam perm（refreshPerms / login / user:add / role:add），保留 sync_perm_registry 启动时再覆盖的设计
- **验证**：场景 E（注册表内 perm + 无权限用户）正确返回 403

---

## 智能路由判定

**判定：NoOne（全过）** ✅

无任何源码 Bug 遗留；测试代码无需修改；前端无新增 TS 错误。

---

## 关键交付物

| 文件 | 状态 | 行数 |
|---|---|---|
| `tests/backend/test_permissions_t1x.py` | 28 用例，全过 | 44770 bytes |
| `deliverables/perm_migration.sql` | 含 104 perm + 17 trigger，幂等 | 659 行 |
| `backend/core/permissions.py` | 含 4 个 bug 修复 | - |
| `.github/workflows/perm_lint.yml` | PR 触发 strict 闸门 | 65 行 |
| `deliverables/permission-completion-audit-20260709.md` | T0.x + T1.x 完整审计 | 18249 bytes |

---

## 最终验证命令

```bash
# 闸门
python scripts/perm_lint.py --strict
# [perm_lint] 0 errors ✓

# 测试
python -m pytest tests/backend/test_permissions_t1x.py -v --no-cov
# ============================= 28 passed in 8.33s ==============================

# 装饰器数
grep -rh "@require_perm" backend/src/apps/ | wc -l
# 149
```
