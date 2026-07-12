"""供需平衡表数据模型(2026-07-11 迁移自 C:\\Users\\Scarcity\\Desktop\\beef_balance_sheet\\)

参考 USDA FAS PS&D (Production, Supply & Distribution) 数据框架。
原项目为模拟数据(10 国 × 牛肉层 + 活牛层),本次迁移保留牛肉层+活牛层,+ 中国独立公式引擎
(活牛层需要 USDA NASS 数据源,后续单独接入)。

字段定义(牛肉供需平衡表,千吨 CWE):
    production             产量
    imports                进口量
    beginning_stocks       期初库存
    total_supply           总供给 = production + beginning_stocks + imports
    domestic_consumption   国内消费量
    exports                出口量
    total_demand           总需求 = domestic_consumption + exports
    ending_stocks          期末库存 = total_supply - total_demand

恒等式:
    total_supply = production + beginning_stocks + imports
    total_demand = domestic_consumption + exports
    ending_stocks = total_supply - total_demand
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Country(str, Enum):
    """主要牛肉生产/消费国(10 国 PS&D + 中国独立公式 = 11 个市场)"""

    USA = "美国"
    BRAZIL = "巴西"
    ARGENTINA = "阿根廷"
    URUGUAY = "乌拉圭"
    AUSTRALIA = "澳大利亚"
    NEW_ZEALAND = "新西兰"
    EU = "欧盟"  # EU-27 口径
    INDIA = "印度"  # 含水牛肉 (carabeef)
    MEXICO = "墨西哥"
    RUSSIA = "俄罗斯"


class DataSource(str, Enum):
    """数据来源标识"""

    USDA_PSD = "USDA FAS PS&D"
    USDA_ERS = "USDA ERS"
    USDA_NASS = "USDA NASS"
    CHINA_CALC = "USDA + China Calculator"
    SIMULATED = "Simulated"  # fallback when no API key


# ISO 代码 → Country 枚举映射(用于 API 路由)
ISO_TO_COUNTRY: dict[str, Country] = {
    "US": Country.USA,
    "BR": Country.BRAZIL,
    "AR": Country.ARGENTINA,
    "UY": Country.URUGUAY,
    "AU": Country.AUSTRALIA,
    "NZ": Country.NEW_ZEALAND,
    "EU": Country.EU,
    "IN": Country.INDIA,
    "MX": Country.MEXICO,
    "RU": Country.RUSSIA,
}

COUNTRY_TO_ISO: dict[Country, str] = {v: k for k, v in ISO_TO_COUNTRY.items()}


@dataclass
class BalanceSheetRecord:
    """
    单条牛肉供需平衡表记录 (千吨 CWE)

    字段:
        country             国家/地区(中文)
        year                年份
        production          产量
        imports             进口量
        beginning_stocks    期初库存
        total_supply        总供给 = production + beginning_stocks + imports
        domestic_consumption 国内消费量
        exports             出口量
        total_demand        总需求 = domestic_consumption + exports
        ending_stocks       期末库存 = total_supply - total_demand
        source              数据来源
        notes               备注
        is_forecast         是否为预测值
    """

    country: str
    year: int
    production: float = 0.0
    imports: float = 0.0
    beginning_stocks: float = 0.0
    total_supply: float = 0.0
    domestic_consumption: float = 0.0
    exports: float = 0.0
    total_demand: float = 0.0
    ending_stocks: float = 0.0
    source: str = DataSource.SIMULATED.value
    notes: str | None = None
    is_forecast: bool = False

    def compute_balance(self) -> None:
        """计算 total_supply / total_demand / ending_stocks,确保恒等式成立"""
        self.total_supply = round(self.production + self.beginning_stocks + self.imports, 1)
        self.total_demand = round(self.domestic_consumption + self.exports, 1)
        self.ending_stocks = round(self.total_supply - self.total_demand, 1)

    def to_dict(self) -> dict:
        """转字典(中文键)便于导出/JSON 序列化"""
        return {
            "country": self.country,
            "year": self.year,
            "production": self.production,
            "imports": self.imports,
            "beginning_stocks": self.beginning_stocks,
            "total_supply": self.total_supply,
            "domestic_consumption": self.domestic_consumption,
            "exports": self.exports,
            "total_demand": self.total_demand,
            "ending_stocks": self.ending_stocks,
            "source": self.source,
            "notes": self.notes or "",
            "is_forecast": self.is_forecast,
        }

    @classmethod
    def field_names_cn(cls) -> list[str]:
        """中文字段名列表(导出用)"""
        return [
            "国家",
            "年份",
            "产量(千吨)",
            "进口量(千吨)",
            "期初库存(千吨)",
            "总供给(千吨)",
            "国内消费量(千吨)",
            "出口量(千吨)",
            "总需求(千吨)",
            "期末库存(千吨)",
            "数据来源",
            "备注",
            "是否预测",
        ]


@dataclass
class BalanceSheet:
    """一国多年的供需平衡表"""

    country: str
    records: list[BalanceSheetRecord] = field(default_factory=list)

    def add_record(self, record: BalanceSheetRecord) -> None:
        self.records.append(record)
        self.records.sort(key=lambda r: r.year)
