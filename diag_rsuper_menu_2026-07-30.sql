-- ============================================================================
-- R_SUPER 菜单显示不全 · 诊断 + 修复脚本（第三轮 · 锁定上游根因）
-- 生成日期：2026-07-30
-- 重要：第一版 fix_rsuper_menu_2026-07-30.sql 基于"假设C(数据不全)"，已被你跑出的
--       SQL 推翻（R_SUPER 关联 59 条 = sys_menu 总数 59，数据完整）。该文件的"回填"
--       段已不需要执行。本文件取代之。
--
-- 【最终根因·第三轮定性】上游 sync bug：
--   normalizeRouteComponent（system-manage-menus.ts:86）不识别函数式组件，
--   所有 `() => import('@/views/...')` 路由被同步成 `sys_menu.component = ''`，
--   然后被 filterEmptyMenus（menu-processor.ts:290）静默 DROP。
--   影响：quant-analysis.ts 中 7 条懒加载菜单全部丢失（不只 R_SUPER 受害）。
--
-- 修复方向（按推荐度）：
--   A. 代码修复 + 重跑 sync（治本推荐）
--   B. 直接 SQL 补 sys_menu.component（短期止血，下次 sync 仍会被覆盖）
--   C. 改 filterEmptyMenus 让空 component 叶子也保留（运行时补丁，可能点了空白）
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 段 1：诊断（必跑）—— 列出 R_SUPER 关联 59 条菜单的关键字段并标注可疑项
-- ----------------------------------------------------------------------------
WITH super_role AS (
  SELECT id AS role_id FROM roles WHERE role_code = 'R_SUPER'
),
menus AS (
  SELECT
    m.id, m.parent_id, m.type, m.component,
    m.meta->>'isHide'   AS is_hide,
    m.meta->>'isEnable' AS is_enable,
    m.sort
  FROM sys_menu m
  JOIN sys_role_menu srm ON srm.menu_id = m.id
  JOIN super_role sr ON sr.role_id = srm.role_id
)
SELECT
  m.id, m.parent_id, m.type, m.component, m.is_hide, m.is_enable,
  CASE WHEN m.parent_id IS NOT NULL
        AND m.parent_id NOT IN (SELECT id FROM menus)
       THEN 'ORPHAN:父不在集合(被提升为根,层级错位,不丢失)' ELSE 'ok' END AS parent_check,
  CASE WHEN m.type = 'menu'
        AND (m.component IS NULL OR m.component = '' OR m.component = '/index/index')
       THEN 'DROP:filterEmptyMenus(叶子且component空/Layout)' ELSE '' END AS fe_drop,
  CASE WHEN m.is_hide = 'true'
       THEN 'HIDE:渲染层SidebarSubmenu(isHide=true,含R_SUPER)' ELSE '' END AS render_hide,
  CASE WHEN m.type = 'button'
       THEN 'EXPECTED:RPC通常不返回按钮(非菜单项)' ELSE '' END AS rpc_note
FROM menus m
ORDER BY m.sort, m.id;

-- ----------------------------------------------------------------------------
-- 段 2：诊断计数（一眼看出缺口来源）
-- ----------------------------------------------------------------------------
WITH super_role AS (
  SELECT id AS role_id FROM roles WHERE role_code = 'R_SUPER'
),
menus AS (
  SELECT m.* FROM sys_menu m
  JOIN sys_role_menu srm ON srm.menu_id = m.id
  JOIN super_role sr ON sr.role_id = srm.role_id
)
SELECT
  COUNT(*)                                                                    AS total_linked,
  COUNT(*) FILTER (WHERE m.type = 'button')                                  AS cnt_button,
  COUNT(*) FILTER (WHERE m.meta->>'isHide' = 'true')                         AS cnt_hidden,
  COUNT(*) FILTER (WHERE m.type = 'menu'
        AND (m.component IS NULL OR m.component = '' OR m.component = '/index/index'))
                                                                              AS cnt_empty_component_drop,
  COUNT(*) FILTER (WHERE m.type <> 'button'
        AND m.meta->>'isHide' <> 'true'
        AND NOT (m.type = 'menu'
                 AND (m.component IS NULL OR m.component = '' OR m.component = '/index/index')))
                                                                              AS expected_visible
FROM menus m;

-- ----------------------------------------------------------------------------
-- 段 3：修复（方案 B · 数据止血）—— 改前先备份（铁律）
--   说明：本段只覆盖"安全且对所有角色一致"的数据修正；
--         "empty_component_drop" 的叶子需要真实 component（数据层无法凭空生成），
--         请改用 方案 A（前端超管豁免）或修正对应路由的 component。
-- ----------------------------------------------------------------------------

-- 3.1 备份（必跑）
CREATE TABLE IF NOT EXISTS sys_menu_bak_20260730 AS SELECT * FROM sys_menu;

-- 3.2 清除 R_SUPER 关联菜单中"误设的 isHide" —— 让超管能看到本应可见的隐藏项
--      ⚠️ 请先看过段1的 render_hide 列，确认这些 isHide 确实是"误设/应让超管可见"再执行
UPDATE sys_menu
SET meta = jsonb_set(meta, '{isHide}', 'false')
WHERE id IN (
  SELECT srm.menu_id
  FROM sys_role_menu srm
  JOIN roles r ON r.id = srm.role_id
  WHERE r.role_code = 'R_SUPER'
)
AND meta->>'isHide' = 'true';

-- 3.3 将"误标为 menu 但实际是容器(在别处作为 parent_id 出现)"的行改回 folder，
--     避免其因无 component 被 filterEmptyMenus 砍掉
UPDATE sys_menu
SET type = 'folder'
WHERE type = 'menu'
  AND id IN (SELECT DISTINCT parent_id FROM sys_menu WHERE parent_id IS NOT NULL);

-- 3.4 复查：执行后应无 fe_drop / render_hide 标注项（empty_component 类除外，需走方案A）
-- （重跑段1即可核对）

-- ----------------------------------------------------------------------------
-- 段 4：回滚（如需撤销）
-- ----------------------------------------------------------------------------
-- ROLLBACK:
--   UPDATE sys_menu SET (id,parent_id,type,component,meta,sort) =
--     (b.id,b.parent_id,b.type,b.component,b.meta,b.sort)
--   FROM sys_menu_bak_20260730 b WHERE sys_menu.id = b.id;
--   -- 或极端情况直接还原：DELETE FROM sys_menu; INSERT INTO sys_menu SELECT * FROM sys_menu_bak_20260730;

-- ============================================================================
-- 下一步建议
--   1) 跑完段1/段2，确认 cnt_empty_component_drop 与 cnt_hidden 的具体菜单。
--   2) 若 empty_component_drop > 0：这些菜单"页面点不开/空白"，必须用
--      方案 A（前端 filterEmptyMenus 对 R_SUPER 豁免）或修正路由 component，
--      纯数据层无法解决。
--   3) 方案 C（治本）：云端 RPC 对 R_SUPER 直接返回 sys_menu 全量，与 API 层
--      SUPER_ROLE_CODES 语义对齐；需配合方案 A/B 才有效。
-- ============================================================================
