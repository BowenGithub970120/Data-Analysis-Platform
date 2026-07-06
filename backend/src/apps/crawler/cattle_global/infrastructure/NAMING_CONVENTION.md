# Cattle Global 命名规范

## 核心原则

所有 adapter 的命名以 Collector 的 `source_name` 为基准，确保文件名、函数名、SOURCE 常量三者一致。

## Adapter 文件命名

格式：`{country}_{source}.py`

| 数据源 | source_name | 文件名 |
|--------|------------|--------|
| 阿根廷 MAGyP | argentina | `argentina_magyp.py` |
| 阿根廷 SENASA | argentina | `argentina_senasa.py` |
| 澳大利亚 ABS | australia | `australia_abs.py` |
| 澳大利亚 MLA | australia | `australia_mla.py` |
| 巴西 CEPEA | brazil | `brazil_cepea.py` |
| 巴西 SECEX | brazil | `brazil_secex.py` |
| 加拿大 StatCan | canada | `canada_adapter.py` |
| UN Comtrade | comtrade | `comtrade_adapter.py` |
| 欧盟 Eurostat | europe | `eurostat_agri.py`, `eurostat_comext.py`, `eurostat_herds.py` |
| 新西兰 Stats NZ | new_zealand | `new_zealand_adapter.py` |
| 乌拉圭 INAC | uruguay | `uruguay_adapter.py` |
| 美国 USDA | usa | `usa_adapter.py` |
| 全球气候 | climate | `climate_adapter.py` |
| FAO/OECD/OWID | fao/oecd/owid | `remaining_sources.py` |

## Adapter 函数命名

格式：`fetch_{source_name}` 或 `fetch_{source_name}_{subsource}`

示例：
- `fetch_argentina_magyp()`
- `fetch_argentina_senasa()`
- `fetch_australia_abs()`
- `fetch_australia_mla()`
- `fetch_brazil_cepea()`
- `fetch_brazil_secex()`
- `fetch_canada()`
- `fetch_comtrade()`
- `fetch_new_zealand()`
- `fetch_uruguay()`
- `fetch_usa()`

## SOURCE 常量命名

格式：`"{country}_{source}"` (小写+下划线)

示例：
- `SOURCE = "argentina_magyp"`
- `SOURCE = "argentina_senasa"`
- `SOURCE = "australia_abs"`
- `SOURCE = "australia_mla"`
- `SOURCE = "brazil_cepea"`
- `SOURCE = "brazil_secex"`
- `SOURCE = "canada"`
- `SOURCE = "comtrade"`
- `SOURCE = "europe_agri"`
- `SOURCE = "europe_comext"`
- `SOURCE = "europe_herds"`
- `SOURCE = "new_zealand"`
- `SOURCE = "uruguay"`
- `SOURCE = "usa"`

## 新增数据源 Checklist

1. 创建 adapter 文件：`{country}_{source}.py`
2. 定义 `SOURCE` 模块级常量
3. 实现 `async def fetch_{country}_{source}(source_db_path: str) -> dict`
4. 在 `adapters/__init__.py` 中注册 import 和 `__all__`
5. 在对应 Collector 的 `_fetch_external()` 中 import 并调用
6. 在 `shared/config.py` 中添加 API Key 映射（如需要）
7. 在 `backend/core/config.py` 中添加 DB 路径属性

## 违规示例（禁止）

- ❌ 文件名与 source_name 不一致：`abs_cattle.py` (应为 `australia_abs.py`)
- ❌ 函数名缺少国家前缀：`fetch_mla()` (应为 `fetch_australia_mla()`)
- ❌ SOURCE 值使用缩写：`SOURCE = "mla"` (应为 `SOURCE = "australia_mla"`)
- ❌ 在 `__init__.py` 中使用 `as` 别名：`import fetch_comtrade as fetch_comtrade_trade`
