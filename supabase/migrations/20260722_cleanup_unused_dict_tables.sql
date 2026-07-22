-- ============================================================
-- P1-3: 清理 Supabase 中未使用的 dict 表
-- ADR-002: 以 SQLite 为唯一字典数据源
-- 这些表在前端代码中零引用，所有字典数据通过 FastAPI → SQLite 访问
-- ============================================================

-- 验证数据量（可选，执行前确认）
-- SELECT COUNT(*) FROM dict;
-- SELECT COUNT(*) FROM dict_type;
-- SELECT COUNT(*) FROM dict_items;
-- SELECT COUNT(*) FROM dict_types;

-- 删除表（CASCADE 自动清理外键约束）
DROP TABLE IF EXISTS dict CASCADE;
DROP TABLE IF EXISTS dict_type CASCADE;
DROP TABLE IF EXISTS dict_items CASCADE;
DROP TABLE IF EXISTS dict_types CASCADE;

-- 验证已清理
-- SELECT table_name FROM information_schema.tables 
-- WHERE table_name IN ('dict', 'dict_type', 'dict_items', 'dict_types');
-- 应返回 0 行
