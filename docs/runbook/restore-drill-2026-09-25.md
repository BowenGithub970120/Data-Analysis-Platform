# 恢复演练记录 2026-09-25

- 演练时间：2026-09-25 18:58:06
- 演练库数：48（通过 48 / 失败 0）
- 命令：`python scripts/restore_drill.py --all`
- 方法：备份文件 → 复制到临时目录 → `PRAGMA integrity_check` → 逐表比对行数。**全程只读，未覆盖任何生产库。**

| 库 | 结果 | 备份文件 | 备份时间 | 体积 MB | integrity | 表数 | 源行数 | 备份行数 | 耗时 s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| article_management.db | ✅ | `database/backups/app/article_management/article_management_20260925_185452.db` | 2026-09-25 18:54 | 0.1 | ok | 5 | 24 | 24 | 0.01 |
| base_data.db | ✅ | `database/backups/app/base_data/base_data_20260925_185452.db` | 2026-09-25 18:54 | 0.4 | ok | 6 | 1256 | 1256 | 0.01 |
| beef.db | ✅ | `database/backups/app/beef/beef_20260925_185452.db` | 2026-09-25 18:54 | 0.0 | ok | 1 | 43 | 43 | 0.01 |
| cattle_korea.db | ✅ | `database/backups/app/cattle_korea/cattle_korea_20260925_185452.db` | 2026-09-25 18:54 | 0.0 | ok | 0 | 0 | 0 | 0.0 |
| cattle_paraguay.db | ✅ | `database/backups/app/cattle_paraguay/cattle_paraguay_20260925_185452.db` | 2026-09-25 18:54 | 0.0 | ok | 0 | 0 | 0 | 0.0 |
| customer_management.db | ✅ | `database/backups/app/customer_management/customer_management_20260925_185452.db` | 2026-09-25 18:54 | 1.8 | ok | 2 | 1006 | 1006 | 0.02 |
| data_sources.db | ✅ | `database/backups/app/data_sources/data_sources_20260925_185452.db` | 2026-09-25 18:54 | 0.0 | ok | 0 | 0 | 0 | 0.0 |
| datacenter.db | ✅ | `database/backups/app/datacenter/datacenter_20260925_185452.db` | 2026-09-25 18:54 | 0.0 | ok | 3 | 0 | 0 | 0.0 |
| global_psd.db | ✅ | `database/backups/app/global_psd/global_psd_20260925_185452.db` | 2026-09-25 18:54 | 0.9 | ok | 7 | 3971 | 3971 | 0.02 |
| iam.db | ✅ | `database/backups/app/iam/iam_20260925_185452.db` | 2026-09-25 18:54 | 0.1 | ok | 4 | 18 | 18 | 0.0 |
| logs.db | ✅ | `database/backups/app/logs/logs_20260925_185452.db` | 2026-09-25 18:54 | 51.5 | ok | 10 | 292812 | 292812 | 0.34 |
| market_insight.db | ✅ | `database/backups/app/market_insight/market_insight_20260925_185452.db` | 2026-09-25 18:54 | 22.7 | ok | 6 | 52602 | 52602 | 0.26 |
| market_prices.db | ✅ | `database/backups/app/market_prices/market_prices_20260925_185452.db` | 2026-09-25 18:54 | 784.5 | ok | 3 | 1002852 | 1002852 | 12.0 |
| overseas_live_cattle.db | ✅ | `database/backups/app/overseas_live_cattle/overseas_live_cattle_20260925_185456.db` | 2026-09-25 18:54 | 0.8 | ok | 0 | 0 | 0 | 0.0 |
| profit_analysis.db | ✅ | `database/backups/app/profit_analysis/profit_analysis_20260925_185456.db` | 2026-09-25 18:54 | 0.1 | ok | 3 | 1 | 1 | 0.01 |
| shipping_freight.db | ✅ | `database/backups/app/shipping_freight/shipping_freight_20260925_185456.db` | 2026-09-25 18:54 | 16.9 | ok | 4 | 139324 | 139324 | 0.27 |
| unified.db | ✅ | `database/backups/app/unified/unified_20260925_185456.db` | 2026-09-25 18:54 | 5.7 | ok | 62 | 5483 | 5483 | 0.03 |
| cattle_fao.db | ✅ | `database/backups/data/cattle_fao/cattle_fao_20260925_185456.db` | 2026-09-25 18:54 | 0.0 | ok | 0 | 0 | 0 | 0.0 |
| \_ibge_tmp.db | ✅ | `database/backups/cattle_global/_ibge_tmp/_ibge_tmp_20260925_185456.db` | 2026-09-25 18:54 | 75.3 | ok | 18 | 461832 | 461832 | 0.38 |
| cattle_argentina.db | ✅ | `database/backups/cattle_global/cattle_argentina/cattle_argentina_20260925_185456.db` | 2026-09-25 18:54 | 62.4 | ok | 30 | 327182 | 327182 | 1.12 |
| cattle_australia.db | ✅ | `database/backups/cattle_global/cattle_australia/cattle_australia_20260925_185456.db` | 2026-09-25 18:54 | 203.9 | ok | 21 | 1527755 | 1527755 | 2.39 |
| cattle_brazil.db | ✅ | `database/backups/cattle_global/cattle_brazil/cattle_brazil_20260925_185457.db` | 2026-09-25 18:54 | 81.0 | ok | 19 | 490826 | 490826 | 0.43 |
| cattle_canada.db | ✅ | `database/backups/cattle_global/cattle_canada/cattle_canada_20260925_185457.db` | 2026-09-25 18:54 | 47.4 | ok | 17 | 220267 | 220267 | 0.26 |
| cattle_climate.db | ✅ | `database/backups/cattle_global/cattle_climate/cattle_climate_20260925_185457.db` | 2026-09-25 18:54 | 45.7 | ok | 43 | 516020 | 516020 | 0.28 |
| cattle_comtrade.db | ✅ | `database/backups/cattle_global/cattle_comtrade/cattle_comtrade_20260925_185458.db` | 2026-09-25 18:54 | 11.3 | ok | 4 | 43471 | 43471 | 0.05 |
| cattle_europe.db | ✅ | `database/backups/cattle_global/cattle_europe/cattle_europe_20260925_185458.db` | 2026-09-25 18:54 | 234.6 | ok | 21 | 1330572 | 1330572 | 3.72 |
| cattle_fao.db | ✅ | `database/backups/cattle_global/cattle_fao/cattle_fao_20260925_185459.db` | 2026-09-25 18:55 | 565.1 | ok | 8 | 88910 | 88910 | 0.19 |
| cattle_global.db | ✅ | `database/backups/cattle_global/cattle_global/cattle_global_20260925_185501.db` | 2026-09-25 18:55 | 3.0 | ok | 2 | 31094 | 31094 | 0.04 |
| cattle_japan.db | ✅ | `database/backups/cattle_global/cattle_japan/cattle_japan_20260925_185501.db` | 2026-09-25 18:55 | 6.7 | ok | 7 | 47376 | 47376 | 0.06 |
| cattle_japan_estat.db | ✅ | `database/backups/cattle_global/cattle_japan_estat/cattle_japan_estat_20260925_185501.db` | 2026-09-25 18:55 | 0.0 | ok | 0 | 0 | 0 | 0.0 |
| cattle_korea.db | ✅ | `database/backups/cattle_global/cattle_korea/cattle_korea_20260925_185501.db` | 2026-09-25 18:55 | 0.0 | ok | 4 | 108 | 108 | 0.01 |
| cattle_mexico.db | ✅ | `database/backups/cattle_global/cattle_mexico/cattle_mexico_20260925_185501.db` | 2026-09-25 18:55 | 0.1 | ok | 4 | 87 | 87 | 0.01 |
| cattle_new_zealand.db | ✅ | `database/backups/cattle_global/cattle_new_zealand/cattle_new_zealand_20260925_185501.db` | 2026-09-25 18:55 | 5.8 | ok | 5 | 20688 | 20688 | 0.02 |
| cattle_paraguay.db | ✅ | `database/backups/cattle_global/cattle_paraguay/cattle_paraguay_20260925_185501.db` | 2026-09-25 18:55 | 0.1 | ok | 4 | 531 | 531 | 0.01 |
| cattle_uk.db | ✅ | `database/backups/cattle_global/cattle_uk/cattle_uk_20260925_185501.db` | 2026-09-25 18:55 | 22.6 | ok | 7 | 163777 | 163777 | 0.2 |
| cattle_uruguay.db | ✅ | `database/backups/cattle_global/cattle_uruguay/cattle_uruguay_20260925_185501.db` | 2026-09-25 18:55 | 86.0 | ok | 29 | 455051 | 455051 | 0.36 |
| cattle_usa.db | ✅ | `database/backups/cattle_global/cattle_usa/cattle_usa_20260925_185501.db` | 2026-09-25 18:55 | 211.3 | ok | 60 | 874117 | 874117 | 2.81 |
| unified.db | ✅ | `database/backups/cattle_global/unified/unified_20260925_185502.db` | 2026-09-25 18:55 | 0.0 | ok | 0 | 0 | 0 | 0.01 |
| cattle_global_jobs.db | ✅ | `database/backups/data/cattle_global_jobs/cattle_global_jobs_20260925_185502.db` | 2026-09-25 18:55 | 0.0 | ok | 1 | 0 | 0 | 0.01 |
| cattle_mexico.db | ✅ | `database/backups/data/cattle_mexico/cattle_mexico_20260925_185502.db` | 2026-09-25 18:55 | 0.0 | ok | 0 | 0 | 0 | 0.0 |
| cattle_paraguay.db | ✅ | `database/backups/data/cattle_paraguay/cattle_paraguay_20260925_185502.db` | 2026-09-25 18:55 | 0.0 | ok | 0 | 0 | 0 | 0.0 |
| beef_cattle_articles.db | ✅ | `database/backups/crawler/beef_cattle_articles/beef_cattle_articles_20260925_185502.db` | 2026-09-25 18:55 | 11.9 | ok | 23 | 24186 | 24186 | 0.17 |
| beeftochina_prices.db | ✅ | `database/backups/crawler/beeftochina_prices/beeftochina_prices_20260925_185502.db` | 2026-09-25 18:55 | 0.0 | ok | 0 | 0 | 0 | 0.01 |
| mooket_products.db | ✅ | `database/backups/crawler/mooket_products/mooket_products_20260925_185502.db` | 2026-09-25 18:55 | 478.1 | ok | 3 | 155446 | 155446 | 1.43 |
| roujiaosuo_products.db | ✅ | `database/backups/crawler/roujiaosuo_products/roujiaosuo_products_20260925_185503.db` | 2026-09-25 18:55 | 106.4 | ok | 1 | 262811 | 262811 | 3.62 |
| wechat_miniapp.db | ✅ | `database/backups/crawler/wechat_miniapp/wechat_miniapp_20260925_185504.db` | 2026-09-25 18:55 | 24.0 | ok | 3 | 21750 | 21750 | 0.13 |
| wechat_oa.db | ✅ | `database/backups/crawler/wechat_oa/wechat_oa_20260925_185504.db` | 2026-09-25 18:55 | 79.2 | ok | 1 | 123960 | 123960 | 0.61 |
| scheduler.db | ✅ | `database/backups/scheduler/scheduler/scheduler_20260925_185504.db` | 2026-09-25 18:55 | 0.0 | ok | 1 | 0 | 0 | 0.01 |

## 结论

✅ 全部通过：备份可恢复，本次演练结束。

> 下次演练：本记录日期 + 3 个月。
