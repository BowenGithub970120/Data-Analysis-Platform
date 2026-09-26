-- crawler/roujiaosuo_products 初始 schema（0001）
--
-- 来源：实库 sqlite_master 逐字捕获（2026-09-26，G04 全量）。
-- 已验证：对空库 apply 后与实库逐项一致（见提交说明）。

CREATE TABLE products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    厂号 TEXT,
                    产品名称 TEXT,
                    产品分类 TEXT,
                    供货类型 TEXT,
                    产地 TEXT,
                    价格 TEXT,
                    价格单位 TEXT,
                    价格_元_吨 REAL,
                    数量 TEXT,
                    数量单位 TEXT,
                    数量_吨 REAL,
                    仓库 TEXT,
                    更新时间 TEXT,
                    链接 TEXT,
                    爬取时间 TEXT,
                    单位是否修正 INTEGER,
                    原始单位 TEXT,
                    修正后单位 TEXT,
                    UNIQUE(厂号, 产品名称, 产品分类, 供货类型, 产地, 价格, 价格单位, 数量, 数量单位, 仓库, 更新时间)
                );

CREATE INDEX idx_product_name ON products(产品名称);

CREATE INDEX idx_category ON products(产品分类);

CREATE INDEX idx_update_time ON products(更新时间);

CREATE INDEX idx_pname ON products(产品名称);

CREATE INDEX idx_cat ON products(产品分类);

CREATE INDEX idx_utime ON products(更新时间);
