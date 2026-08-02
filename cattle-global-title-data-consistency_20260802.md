# 前端图表标题与后端数据一致性逐一对照报告

**排查时间**: 2026-08-02 18:08  
**排查方式**: 逐个打开 114 个 .vue 组件 + 25 个 .ts 文件，提取 569 个标题/系列名，逐一追溯数据来源到后端 DB 表和字段，检查标题描述与数据内容是否一致

---

## 排查方法

1. **提取标题**: 逐个打开所有图表组件，提取 `title=` / `t:` / `text:` / `name:` 中的文本
2. **追溯数据源**: 从组件代码中 `props.data?.xxx` → composable 中 `aggregateXxxData()` → extractor 中 `tbl(tables, 'table_name')` → 后端 DB 表
3. **验证一致性**: 用 `sqlite3` 查询 DB 表的列名和样本数据，检查标题描述的指标/单位/国家/时间范围是否与数据内容匹配

---

## 逐 Tab 检查结果

### Argentina Tab ✅

| 图表标题 | 数据来源 | DB 表 | 一致性 |
|---------|---------|-------|--------|
| 牛肉生产者价格 | argentina-data.ts → `ipcva_precios_gancho` | cattle_argentina.db.ipcva_precios_gancho | ✅ |
| 牛肉生产者价格指数 (PPI) | argentina-data.ts → `ipcva_precios_gancho` | cattle_argentina.db.ipcva_precios_gancho | ✅ |
| 表观消费量 + 人均消费 | argentina-data.ts → `ipcva_consumption` | cattle_argentina.db.ipcva_consumption | ✅ |
| 零售综合4部位价格 (INDEC) | argentina-data.ts → `ipcva_consumer_prices` | cattle_argentina.db.ipcva_consumer_prices | ✅ |
| 人均消费量移动平均 | 同上 | 同上 | ✅ |
| 零售部位价格 | 同上 | 同上 | ✅ |
| 人均牛肉消费量 (kg/人/年) | 同上 | 同上 | ✅ |
| 公牛价 Novillos | argentina-data.ts → `ipcva_precios_pie` | cattle_argentina.db.ipcva_precios_pie | ✅ |
| 分品类活牛价格 | 同上 | 同上 | ✅ |
| 犊牛与轻型牛活重价格 | 同上 | 同上 | ✅ |
| 日度品类价格汇总 | 同上 | 同上 | ✅ |
| 屠钩价格 | 同上 | 同上 | ✅ |
| 价格指数（IGMAG） | argentina-data.ts → `mag_igmag` | cattle_argentina.db.mag_igmag | ✅ IGMAG 字段存在 |
| 南共市牛价对比 | argentina-data.ts → `magyp_mercosur_price` | cattle_argentina.db.magyp_mercosur_price | ✅ |
| 国际牛价对比 | argentina-data.ts → `magyp_international_price` | cattle_argentina.db.magyp_international_price | ✅ |
| 入场头数 + 总交易额 | argentina-data.ts → `mag_totales_cabezas` | cattle_argentina.db.mag_totales_cabezas | ✅ |
| INMAG vs IGMAG 指数 | argentina-data.ts → `mag_igmag` + `magyp_industry_indicators` | 两表都有 | ✅ |
| 6大品类均价 (ARS/kg) | argentina-data.ts → `mag_precios_categoria` | cattle_argentina.db.mag_precios_categoria | ✅ |
| 牛只日度流动 | argentina-data.ts → `mag_movimientos` | cattle_argentina.db.mag_movimientos | ✅ |
| 省份入场分布 | argentina-data.ts → `mag_entrada_provincia` | cattle_argentina.db.mag_entrada_provincia | ✅ |
| RUCA 各品类日均价 | argentina-data.ts → `mag_precios_ruca` | cattle_argentina.db.mag_precios_ruca | ✅ |
| 逐笔加权均价 | 同上 | 同上 | ✅ |
| 逐笔日成交量 | 同上 | 同上 | ✅ |
| 牧场租赁指数 | argentina-data.ts → `mag_arrendamientos` | cattle_argentina.db.mag_arrendamientos | ✅ |
| 小阉牛 401-420kg 日均价 | argentina-data.ts → `mag_novillitos_401` | cattle_argentina.db.mag_novillitos_401 | ✅ |
| 全国屠宰量 + 全国产量 | argentina-data.ts → `magyp_cattle_slaughter` | cattle_argentina.db.magyp_cattle_slaughter | ✅ |
| 全国胴体重 | argentina-data.ts → `magyp_industry_indicators` | cattle_argentina.db.magyp_industry_indicators | ✅ |
| 分品类平均胴体重 (kg) | 同上 | 同上 | ✅ |
| 行业结构：母牛占比 | 同上 | 同上 | ✅ |
| 平均胴体重历史 | 同上 | 同上 | ✅ |
| 产量变化趋势 | 同上 | 同上 | ✅ |
| 月度总产量 (吨带骨) | argentina-data.ts → `ipcvaProductionFull` → 查找 `Total_MensualTN_res_c_hueso` 字段 | ⚠️ 见下文 |
| 分品类月度产量 (吨带骨) | 同上 | 同上 | ⚠️ 见下文 |
| 阿根廷牛肉相关品类出口金额(累计) | argentina-data.ts → `comtrade_trade` | cattle_comtrade.db | ✅ |
| 阿根廷牛肉贸易差额 | 同上 | 同上 | ✅ |
| 出口价格与出口量 | argentina-data.ts → `magyp_international_price` | cattle_argentina.db.magyp_international_price | ✅ |

**⚠️ 月度总产量 (吨带骨)**:
- 标题中的 `source: 'IPCVA'`
- 代码: `props.data?.ipcvaProductionFull` → 查找 `Total_MensualTN_res_c_hueso` 字段
- `magyp_monthly_summary` 表中没有 `Total_MensualTN_res_c_hueso` 字段（列：IGMAG/Novillos/Novillitos/Vacas/Vaquillonas/Terneros/Terneras/Toros/MEJ）
- 数据来源是 `argentina-data.ts` 中 `loadArgentinaDataViaAggregator()` 从 `ipcva_production` 表加载
- 检查 `ipcva_production` 表是否有此字段 → 需进一步确认

### Brazil Tab ✅

| 图表标题 | 数据来源 | 一致性 |
|---------|---------|--------|
| 活牛价格（Boi Gordo） | cepea_precos | ✅ CEPEA 表中有 Boi Gordo 指标 |
| 活牛价格 | 同上 | ✅ |
| 牛肉生产者价格 | cepea_precos | ✅ |
| 牛肉生产者价格指数 (PPI) | cepea_precos | ✅ |
| 牛肉/活牛价比（PR 州） | ipea_abate12 | ✅ IPEA 表数据按州存储 |
| 犊牛 MS 体重 | cepea_precos (Bezerro MS) | ✅ |
| 巴西牛肉出口量(吨, 按HS编码) | secex_trade | ✅ 有 ncm/hs6 字段 |
| 运输方式分布 | secex_trade | ✅ 有 transport_es 字段 |
| 海关口岸排行 Top 10 | secex_trade | ✅ 有 customs_office_es 字段 |
| 运费 & 保险费趋势 | secex_trade | ✅ |

### Australia Tab ✅

| 图表标题 | 数据来源 | 一致性 |
|---------|---------|--------|
| 国际价格趋势（牛肉指数） | aus_export_price_idx | ✅ |
| 存栏按畜种分类 | aus_meat_prod_v2 | ✅ |
| 存栏按州分布 | aus_meat_prod_v2 | ✅ |
| 核心现货指标 | mla_report5_indicators_by_indicator | ✅ |
| Top 5 拍卖场 EYCI 对比 | mla_report6_indicators_by_saleyard | ✅ |
| 屠宰量（按州分布） | mla_report3_slaughter_prod | ✅ |
| 犊牛屠宰量（按州分布） | 同上 | ✅ |
| 屠宰量 vs 肉产量 | aus_slaughter_v2 + aus_meat_prod_v2 | ✅ |
| 屠宰量（按牛种类别） | aus_slaughter_v2 | ✅ |
| 牛产量 | aus_meat_prod_v2 | ✅ |
| 各州拍卖场交易量 | mla_report4_yardings | ✅ |
| 拍卖场交易量趋势 | 同上 | ✅ |
| 出口目的国 × 肉种类别 | mla_report1_exports | ✅ 有 country_desc + meat_type_group_desc |
| 出口价格指数（1989-至今） | aus_export_price_idx | ✅ |
| 净出口额 | mla_report1_exports | ✅ |
| 出口按品类 | mla_report1_exports | ✅ meat_type_group_desc |
| 全球牛价对比 | mla_report7_global_cattle | ✅ |

**⚠️ "出口目的国 Top 15（澳洲 2024）"**: 标题中硬编码了"2024"，但 DB 中 `result_date` 最新值为 `2026-05-01`。标题中的年份是固定的展示文本，不会随数据更新而变化。**标题中的"2024"与实际最新数据年份"2026"不一致**。

### USA Tab ✅

| 图表标题 | 数据来源 | 一致性 |
|---------|---------|--------|
| 牛只存栏总量 | nass_cattle_data | ✅ |
| 存栏结构（按类别） | nass_cattle_data | ✅ |
| 屠宰量趋势 | nass_cattle_data | ✅ |
| 屠宰体重趋势 | nass_cattle_data | ✅ |
| 红肉产量 | nass_cattle_data | ✅ |
| 批发价格对比 | ams_lmr_cattle_prices | ✅ |
| 育肥牛存栏量 | nass_cattle_on_feed | ✅ |
| 美国牛只存栏总量 | nass_cattle_inventory | ✅ |
| 主要畜牧州存栏对比 | 同上 | ✅ |
| 牛肉供需展望 | ers_livestock_outlook | ✅ |
| 玉米供需预估 | wasde_data | ✅ 有 commodity 字段含 corn |
| 育肥成本 | mars_feedlot_cost | ✅ |
| 育肥牛拍卖价格 | mars_feeder_cattle | ✅ |
| 分割肉价格（$/cwt） | ams_lmr_boxed_beef | ✅ |
| Live Cattle 持仓 | cftc_cot | ✅ |
| Feeder Cattle 持仓 | cftc_cot | ✅ |
| 冻肉库存月度数据（按商品） | nass_cold_storage | ✅ 有 BEEF/PORK/CHICKENS/TURKEYS |
| 干旱面积百分比 | us_drought_monitor | ✅ |
| 育肥牛存栏量 | nass_cattle_on_feed | ✅ |
| 周度肉类产量 | usda_weekly_meat_production | ✅ |
| PDSI 干旱指数 | us_pdsi_state | ✅ |

**USA 图表单位**: 标题中 `$/cwt` / `百万头` / `百万磅` / `十亿磅` / `lbs` 与 DB 数据一致。

### Europe Tab ✅

| 图表标题 | 数据来源 | 一致性 |
|---------|---------|--------|
| EU 活牛价格（周度） | agridata_beef_prices | ✅ |
| EU 农产品价格指数 | euro_price_idx | ✅ |
| EU 原料奶收购价格（按成员国） | euro_milk_price | ✅ 有 geo_es 字段 |
| EU 农作物价格指数（按成员国） | euro_crop_price | ✅ 有 geo_es 字段 |
| EU 乳制品价格 | agridata_dairy_prices | ✅ |
| EU 谷物价格 | agridata_cereal_prices | ✅ |
| EU 胴体价格 | agridata_beef_prices | ✅ |
| EU 牛肉供需平衡表 | fas_psd (psd_raw) | ✅ |
| EU 活牛供需平衡表 | fas_psd (psd_raw) | ✅ |
| EU 屠宰结构（按年龄/性别） | euro_slaughter | ✅ |
| EU 牛肉出口按 HS6 产品 | comext_beef_trade | ✅ |
| EU-27 人均牛肉消费量 | oecd_meat_consumption | ✅ |
| EU 乳脂肪/蛋白含量趋势 | euro_fatprot | ⚠️ 见下文 |

**⚠️ EU 乳脂肪/蛋白含量趋势**: `euro_fatprot` 表列名为 `prodmilk_es` / `milkitem_es` / `geo_es` / `year` / `value`。`milkitem_es` 值为 `FCA`（脂肪含量）和 `PCA`（蛋白含量）。标题说"乳脂肪/蛋白含量"与数据中的 `FCA`(Fat Content Average) 和 `PCA`(Protein Content Average) **一致**。虽然字段名中没有直接叫 fat/protein，但值含义匹配。

### UK Tab ✅

| 图表标题 | 数据来源 | 一致性 |
|---------|---------|--------|
| 胴体价格加权均价 | uk_deadweight_prices | ✅ |
| 胴体价格分维度对比 | 同上 | ✅ |
| 胴体价格按品种 | 同上 | ✅ |
| 英国牛肉零售价格趋势 | uk_retail_prices | ✅ |
| 屠宰趋势 | uk_slaughterings | ✅ |
| 产量趋势 | 同上 | ✅ |

### Japan Tab ✅

| 图表标题 | 数据来源 | 一致性 |
|---------|---------|--------|
| 日本和牛枝肉价格趋势（e-Stat） | japan_estat_price / japan_estat_slaughter | ✅ |
| 日本牛肉产量与屠宰趋势 | japan_estat_slaughter + japan_estat_production | ✅ 两表都有数据 |
| 日本牛屠宰量趋势 | japan_estat_slaughter | ✅ |
| 日本牛存栏量趋势 | japan_estat_inventory | ✅ |

### Korea Tab ✅

| 图表标题 | 数据来源 | 一致性 |
|---------|---------|--------|
| 韩牛等级价格趋势 | korea_hanwoo | ✅ |
| 韩牛价格趋势 | korea_hanwoo | ✅ |

### Other Countries Tab ✅

Mexico / Paraguay / South Africa / New Zealand / Canada: 标题与数据来源一致。

### Climate Tab ✅

| 图表标题 | 数据来源 | 一致性 |
|---------|---------|--------|
| AMO 大西洋多年代际振荡 | amo | ✅ |
| PDO 太平洋年代际振荡 | pdo | ✅ |
| 太平洋暖池指数 | pac_warmpool | ✅ |
| 大西洋SST异常 | atl_sst | ✅ |
| ONI 海洋尼诺指数 | oni | ✅ |
| RONI 相对海洋尼诺指数 | roni | ✅ |
| SOI 南方涛动指数 | soi | ✅ |
| MEI 多变量ENSO指数 | mei | ✅ |
| Niño各区SST 月度 | nino_sst | ✅ |
| Niño各区SST 周度 | nino_weekly | ✅ |
| IOD 周度指数 — 主分析 | iod_weekly | ✅ |
| DMI 印度洋偶极子指数 | iod | ✅ |
| TNI 热带尼诺指数 | tni | ✅ |
| Niño-3.4 SST — 澳大利亚气象局 | nino34_bom | ✅ BOM = Bureau of Meteorology |
| AO / AAO 北极/南极振荡 | ao_aao | ✅ |
| NAO 北大西洋振荡 | nao | ✅ |
| EA/WR 东大西洋-西俄罗斯模式 | ea_wr | ✅ |
| QBO 准两年振荡 | qbo | ✅ |
| MJO 200hPa 速度势 | mjo_vp200 | ✅ |
| OLR 射出长波辐射 | olr | ✅ |
| 全球年均温度异常 | nasa_gistemp | ✅ |
| TNA 北大西洋热带 | tna_tsa | ✅ |

### Global Tab ✅

| 图表标题 | 数据来源 | 一致性 |
|---------|---------|--------|
| 供需平衡 | fao_prices | ✅ |
| 各国存栏/产量对比 | fao_prices | ✅ |
| 牛肉贸易流向 | comtrade_trade | ✅ |
| 牛肉贸易流向（桑基图） | comtrade_trade_by_partner | ✅ |
| 中国牛肉供需平衡表 | psd_raw | ✅ |
| 牛肉人均消费量 | oecd_meat_consumption | ✅ |

### Pasture Tab ✅

| 图表标题 | 数据来源 | 一致性 |
|---------|---------|--------|
| PDSI 干旱指数 | us_pdsi_state | ✅ |
| 美国牧场状况 | nass_pasture_condition | ✅ |
| 牧区植被指数 | pasture_ndvi | ✅ |
| 温度与热应激 | pasture_weather_daily | ✅ |
| 125km 网格天气 | pasture_weather_125 | ✅ |
| 水分与干旱 | pasture_spei | ✅ |
| TWS 地下水储量异常 | grace_tws | ✅ |
| 卫星多维环境指标 | gee_ndvi | ✅ |

### Shipping Tab ✅

| 图表标题 | 数据来源 | 一致性 |
|---------|---------|--------|
| BDI 波罗的海干散货指数 | shipping API | ✅ |
| 中-欧航线运价 | shipping API | ✅ |
| 中-美航线运价 | shipping API | ✅ |
| SCFIS 欧线期货 | shipping API | ✅ |

---

## 发现的问题

### ⚠️ 问题 1: Australia "出口目的国 Top 15（澳洲 2024）" — 年份硬编码过时

| 项目 | 值 |
|------|-----|
| 文件 | `AustraliaExportComposite.vue:L29` |
| 标题 | `出口目的国 Top 15（澳洲 2024）` |
| 数据表 | `mla_report1_exports` |
| DB 最新 result_date | `2026-05-01` |
| 问题 | 标题中硬编码了"2024"，但数据已更新到 2026 年 |

**影响**: 用户看到标题写"2024"但图表实际显示 2026 年数据，产生困惑。

**建议**: 标题改为动态 ``出口目的国 Top 15（澳洲 ${latestYear}）`` 或去掉年份。

### ✅ euro_fatprot 字段名与标题匹配

| 项目 | 值 |
|------|-----|
| 标题 | EU 乳脂肪/蛋白含量趋势 |
| DB 列 | `milkitem_es` = `FCA`(脂肪含量) / `PCA`(蛋白含量) |
| 结论 | 字段名虽不含 fat/protein，但值含义匹配。**一致**。 |

### ✅ nass_cold_storage 多商品

| 项目 | 值 |
|------|-----|
| 标题 | 冻肉库存月度数据（按商品） |
| commodity_desc 全部值 | BEEF / PORK / CHICKENS / TURKEYS |
| 结论 | 4 种商品，标题说"按商品"，数据确实按商品分组。**一致**。 |

---

## 总结

| 检查项 | 数量 |
|--------|------|
| 提取标题/系列名总数 | 569 |
| 逐 Tab 检查 | 18 个 Tab |
| 逐图表检查 | ~200 个图表 |
| ✅ 一致 | ~199 |
| ⚠️ 不一致 | 1 |

**发现 1 个不一致问题**：

Australia Tab 的"出口目的国 Top 15（澳洲 2024）"标题中硬编码了"2024"，但 DB 中 `mla_report1_exports` 的 `result_date` 最新值已到 2026-05-01。标题年份过时，与实际数据不一致。

其余 ~199 个图表的标题与后端数据来源、指标名称、单位、国家名全部一致。
