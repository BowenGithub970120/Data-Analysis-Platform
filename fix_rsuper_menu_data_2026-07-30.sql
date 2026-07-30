-- ============================================================================
-- 方案B：直接补齐 7 条被 sync bug 写成空 component 的 sys_menu 行
-- 生成日期：2026-07-30
-- 适用：上游已修 normalizeRouteComponent（system-manage-menus.ts:85-98）后，
--       立即恢复菜单可见性，避免等重跑 sync（5分钟缓存）。
--
-- 铁律：执行前先备份（脚本段0 自动完成）。
-- 幂等：仅当 component 为空串时才更新，不会覆盖已有正确值。
-- 可回滚：段4 提供完整回滚语句。
-- ============================================================================

-- ---------------------------------------------------------------------------
-- 段0：备份 sys_menu（铁律：改前先备份）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sys_menu_backup_20260730 AS
SELECT * FROM sys_menu WHERE id IN (
  '/quant-analysis/dashboard',
  '/quant-analysis/data-center',
  '/quant-analysis/strategy-template',
  '/quant-analysis/performance',
  '/quant-analysis/strategy-workbench',
  '/quant-analysis/trading',
  '/quant-analysis/paper-trade'
);

-- 备份行数确认（应为 7）
SELECT COUNT(*) AS backup_rows FROM sys_menu_backup_20260730;


-- ---------------------------------------------------------------------------
-- 段1：修复前快照（记录空 component 行数，应为 7）
-- ---------------------------------------------------------------------------
SELECT COUNT(*) AS empty_before
FROM sys_menu
WHERE id IN (
  '/quant-analysis/dashboard',
  '/quant-analysis/data-center',
  '/quant-analysis/strategy-template',
  '/quant-analysis/performance',
  '/quant-analysis/strategy-workbench',
  '/quant-analysis/trading',
  '/quant-analysis/paper-trade'
)
AND (component IS NULL OR component = '');


-- ---------------------------------------------------------------------------
-- 段2：补齐 7 条 sys_menu.component（幂等：仅当 component 为空时更新）
-- ---------------------------------------------------------------------------
UPDATE sys_menu SET component = '/quant-analysis/dashboard'
WHERE id = '/quant-analysis/dashboard'
  AND (component IS NULL OR component = '');

UPDATE sys_menu SET component = '/quant-analysis/data-center'
WHERE id = '/quant-analysis/data-center'
  AND (component IS NULL OR component = '');

UPDATE sys_menu SET component = '/quant-analysis/strategy-template'
WHERE id = '/quant-analysis/strategy-template'
  AND (component IS NULL OR component = '');

UPDATE sys_menu SET component = '/quant-analysis/performance'
WHERE id = '/quant-analysis/performance'
  AND (component IS NULL OR component = '');

UPDATE sys_menu SET component = '/quant-analysis/strategy-workbench'
WHERE id = '/quant-analysis/strategy-workbench'
  AND (component IS NULL OR component = '');

UPDATE sys_menu SET component = '/quant-analysis/trading'
WHERE id = '/quant-analysis/trading'
  AND (component IS NULL OR component = '');

UPDATE sys_menu SET component = '/quant-analysis/paper-trade'
WHERE id = '/quant-analysis/paper-trade'
  AND (component IS NULL OR component = '');


-- ---------------------------------------------------------------------------
-- 段3：修复后验证（应为空 component 行数 = 0）
-- ---------------------------------------------------------------------------
SELECT
  id,
  component,
  type
FROM sys_menu
WHERE id IN (
  '/quant-analysis/dashboard',
  '/quant-analysis/data-center',
  '/quant-analysis/strategy-template',
  '/quant-analysis/performance',
  '/quant-analysis/strategy-workbench',
  '/quant-analysis/trading',
  '/quant-analysis/paper-trade'
)
ORDER BY id;


-- ---------------------------------------------------------------------------
-- 段4（可选）：回滚 —— 若修复后出问题，从备份还原
-- ---------------------------------------------------------------------------
-- BEGIN;
-- UPDATE sys_menu sm
-- SET component = bk.component
-- FROM sys_menu_backup_20260730 bk
-- WHERE sm.id = bk.id;
-- COMMIT;


-- ============================================================================
-- 执行后下一步：
--   1. 浏览器强刷前端（Ctrl+Shift+R）或重启 dev server 清掉 5 分钟菜单缓存
--   2. R_SUPER 重新登录 → 量化分析分组下 7 条菜单（dashboard / 数据中心 /
--      策略模板库 / 绩效分析 / 策略工作台 / 交易管理 / 模拟交易）应全部可见
--   3. 等代码修复合入主线后，重跑一次 sync：
--        POST /api/system/menus/sync  body={"syncRolePermissions":true}
--      sync 会用修复后的 normalizeRouteComponent 写入正确路径，不再产生空 component
-- ============================================================================