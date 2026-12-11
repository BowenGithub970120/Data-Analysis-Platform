"""中国牛肉供需平衡表 - 公式计算引擎

从 C:\\Users\\Scarcity\\Desktop\\projects\\backend\\services\\beef_calculator.py 迁移 (2026-07-11)
精确复刻 Excel 中所有公式逻辑。

输出按"理论产能循环 / 多余淘汰测算 / 期末存栏 / 牛肉供需测算" 4 段拆分,
每段为 {label, category, data, isPercent, isCalculated, formula} 列表,
供前端 BalanceTable 直接渲染 (含输入参数/公式计算两种状态指示)。

年份范围: 2010-2020 历史, 2021-2024 实际, 2025-2029 预测 (共 20 年)
"""

from __future__ import annotations

from pydantic import BaseModel

# ── 年度范围 (2010-2020 历史, 2021-2024 实际, 2025-2029 预测, 共 20 年) ──
# 年份不带 E 后缀；E 后缀由前端根据 forecastStartYear 动态追加
YEARS: list[str] = [
    "2010",
    "2011",
    "2012",
    "2013",
    "2014",
    "2015",
    "2016",
    "2017",
    "2018",
    "2019",
    "2020",
    "2021",
    "2022",
    "2023",
    "2024",
    "2025",
    "2026",
    "2027",
    "2028",
    "2029",
]


class YearInput(BaseModel):
    """每年度的基础输入参数(Excel 中非公式单元格)"""

    期初存栏: float
    期初奶用母牛存栏: float
    期初肉用母牛存栏: float
    期初育肥公牛存栏: float
    实际新生犊牛量: float
    损失量: float
    净损失: float
    实际期末奶用母牛存栏: float
    实际期末肉用母牛存栏: float
    实际期末育肥公牛存栏: float
    总屠宰量千头: float
    胴体重: float
    进口量: float
    出口量: float
    国内消费量: float
    供需缺口: float


class YearCalculated(BaseModel):
    """每年度的全部计算结果"""

    # 理论产能循环
    理论新生犊牛奶用: float = 0
    直接淘汰量奶用: float = 0
    小母牛补充奶用: float = 0
    小公牛转育肥奶用: float = 0
    理论新生犊牛肉用: float = 0
    直接淘汰量肉用: float = 0
    小母牛补肉用: float = 0
    小公牛补育肥肉用: float = 0
    理论新生犊牛总量: float = 0
    理论奶用母牛淘汰: float = 0
    理论肉用母牛淘汰: float = 0
    理论育肥公牛出栏: float = 0
    理论总屠宰量: float = 0
    理论期末奶用母牛存栏: float = 0
    理论期末肉用母牛存栏: float = 0
    理论期末育肥公牛存栏: float = 0
    理论期末总存栏: float = 0
    # 多余淘汰测算
    多余犊牛淘汰: float = 0
    多余淘汰比例犊牛: float = 0
    多余奶用母牛屠宰量: float = 0
    多余淘汰比例奶用母牛: float = 0
    多余肉用母牛屠宰量: float = 0
    多余淘汰比例肉用母牛: float = 0
    多余育肥公牛屠宰量: float = 0
    多余淘汰比例育肥公牛: float = 0
    多余淘汰总量: float = 0
    # 期末存栏
    净损失: float = 0
    实际总屠宰量: float = 0
    实际总屠宰量yoy: float | None = None
    实际期末存栏: float = 0
    实际期末存栏yoy: float | None = None
    实际期末奶用yoy: float | None = None
    实际期末肉用yoy: float | None = None
    实际期末育肥yoy: float | None = None
    # 牛肉供需测算
    牛肉总产量: float = 0
    牛肉总产量yoy: float | None = None
    总供给: float = 0
    总供给yoy: float | None = None
    进口量yoy: float | None = None
    国内消费量yoy: float | None = None
    供需缺口: float = 0
    供需缺口yoy: float | None = None


def calculate_year(
    year: str,
    inp: YearInput,
    next_year_input: YearInput | None,
    prev_calc: YearCalculated | None,
) -> YearCalculated:
    """计算单个年度的所有派生值"""
    # 从 config 读取逐年理论淘汰比率（延迟导入避免循环依赖）
    from backend.src.apps.crawler.cattle_global.infrastructure.services.china_industry_config import (
        THEORETICAL_CULL_RATES,
    )

    CALF_RATE: float = THEORETICAL_CULL_RATES["CALF_RATE"][year]  # 0.55
    NORMAL_CULL_RATE: float = THEORETICAL_CULL_RATES["NORMAL_CULL_RATE"][year]  # 0.10
    HEIFER_RATE: float = THEORETICAL_CULL_RATES["HEIFER_RATE"][year]  # 0.50
    BULL_RATE: float = THEORETICAL_CULL_RATES["BULL_RATE"][year]  # 0.50
    DAIRY_CULL_RATE: float = THEORETICAL_CULL_RATES["DAIRY_CULL_RATE"][year]  # 0.20
    BEEF_CULL_RATE: float = THEORETICAL_CULL_RATES["BEEF_CULL_RATE"][year]  # 0.25
    FATTENING_OUT_RATE: float = THEORETICAL_CULL_RATES["FATTENING_OUT_RATE"][year]  # 0.65

    r = YearCalculated()

    # ── 一、理论产能循环 ──
    r.理论新生犊牛奶用 = inp.期初奶用母牛存栏 * CALF_RATE
    r.直接淘汰量奶用 = r.理论新生犊牛奶用 * NORMAL_CULL_RATE
    r.小母牛补充奶用 = (r.理论新生犊牛奶用 - r.直接淘汰量奶用) * HEIFER_RATE
    r.小公牛转育肥奶用 = (r.理论新生犊牛奶用 - r.直接淘汰量奶用) * BULL_RATE

    r.理论新生犊牛肉用 = inp.期初肉用母牛存栏
    r.直接淘汰量肉用 = r.理论新生犊牛肉用 * NORMAL_CULL_RATE
    r.小母牛补肉用 = (r.理论新生犊牛肉用 - r.直接淘汰量肉用) * HEIFER_RATE
    r.小公牛补育肥肉用 = (r.理论新生犊牛肉用 - r.直接淘汰量肉用) * BULL_RATE

    r.理论新生犊牛总量 = r.小母牛补充奶用 + r.小公牛转育肥奶用 + r.小母牛补肉用 + r.小公牛补育肥肉用

    r.理论奶用母牛淘汰 = inp.期初奶用母牛存栏 * DAIRY_CULL_RATE
    r.理论肉用母牛淘汰 = inp.期初肉用母牛存栏 * BEEF_CULL_RATE
    r.理论育肥公牛出栏 = inp.期初育肥公牛存栏 * FATTENING_OUT_RATE
    r.理论总屠宰量 = r.理论奶用母牛淘汰 + r.理论肉用母牛淘汰 + r.理论育肥公牛出栏

    r.理论期末奶用母牛存栏 = inp.期初奶用母牛存栏 + r.小母牛补充奶用 - r.理论奶用母牛淘汰
    r.理论期末肉用母牛存栏 = inp.期初肉用母牛存栏 + r.小母牛补肉用 - r.理论肉用母牛淘汰
    r.理论期末育肥公牛存栏 = inp.期初育肥公牛存栏 + r.小公牛转育肥奶用 + r.小公牛补育肥肉用 - r.理论育肥公牛出栏
    r.理论期末总存栏 = r.理论期末奶用母牛存栏 + r.理论期末肉用母牛存栏 + r.理论期末育肥公牛存栏

    # ── 二、多余淘汰测算 ──
    r.多余犊牛淘汰 = r.理论新生犊牛总量 - inp.实际新生犊牛量
    母牛合计 = inp.期初奶用母牛存栏 + inp.期初肉用母牛存栏
    r.多余淘汰比例犊牛 = r.多余犊牛淘汰 / 母牛合计 if 母牛合计 != 0 else 0

    # 下一年期初存栏：有 next_year_input 时取它，否则（最后一个预测年）用当前年 input 的期末字段
    if next_year_input:
        next_dairy = next_year_input.期初奶用母牛存栏
        next_beef = next_year_input.期初肉用母牛存栏
        next_fattening = next_year_input.期初育肥公牛存栏
    else:
        next_dairy = inp.实际期末奶用母牛存栏
        next_beef = inp.实际期末肉用母牛存栏
        next_fattening = inp.实际期末育肥公牛存栏

    r.多余奶用母牛屠宰量 = r.理论期末奶用母牛存栏 - next_dairy
    r.多余淘汰比例奶用母牛 = r.多余奶用母牛屠宰量 / inp.期初奶用母牛存栏 if inp.期初奶用母牛存栏 != 0 else 0

    r.多余肉用母牛屠宰量 = r.理论期末肉用母牛存栏 - next_beef
    r.多余淘汰比例肉用母牛 = r.多余肉用母牛屠宰量 / inp.期初肉用母牛存栏 if inp.期初肉用母牛存栏 != 0 else 0

    r.多余育肥公牛屠宰量 = r.理论期末育肥公牛存栏 - r.多余犊牛淘汰 - next_fattening
    r.多余淘汰比例育肥公牛 = r.多余育肥公牛屠宰量 / inp.期初育肥公牛存栏 if inp.期初育肥公牛存栏 != 0 else 0

    r.多余淘汰总量 = r.多余奶用母牛屠宰量 + r.多余肉用母牛屠宰量 + r.多余育肥公牛屠宰量

    # ── 三、期末存栏 ──
    # 净损失 = (损失量千头 × 胴体重kg / 1000)千吨 - (进口量 - 出口量)千吨
    net_loss = (inp.损失量 * inp.胴体重 / 1000) - (inp.进口量 - inp.出口量)
    r.净损失 = net_loss
    r.实际总屠宰量 = r.理论总屠宰量 + r.多余淘汰总量 - net_loss
    r.实际总屠宰量yoy = (
        (r.实际总屠宰量 - prev_calc.实际总屠宰量) / prev_calc.实际总屠宰量
        if prev_calc and prev_calc.实际总屠宰量 != 0
        else None
    )

    r.实际期末存栏 = r.理论期末总存栏 - r.多余淘汰总量 - r.多余犊牛淘汰
    r.实际期末存栏yoy = (
        (r.实际期末存栏 - prev_calc.实际期末存栏) / prev_calc.实际期末存栏
        if prev_calc and prev_calc.实际期末存栏 != 0
        else None
    )

    # ── 四、牛肉供需测算 ──
    r.牛肉总产量 = (inp.总屠宰量千头 * inp.胴体重) / 1000
    r.牛肉总产量yoy = (
        (r.牛肉总产量 - prev_calc.牛肉总产量) / prev_calc.牛肉总产量
        if prev_calc and prev_calc.牛肉总产量 != 0
        else None
    )

    r.总供给 = r.牛肉总产量 + inp.进口量
    r.总供给yoy = (r.总供给 - prev_calc.总供给) / prev_calc.总供给 if prev_calc and prev_calc.总供给 != 0 else None

    # ── 供需缺口硬约束 ──
    # 供需缺口必须由公式计算，禁止从 API 取值或硬编码非零值。
    # 公式: 牛肉总产量 + 进口量 - 出口量 - 国内消费量
    # YearInput.供需缺口 在所有年份中必须为 0（占位值），由本函数重新计算。
    r.供需缺口 = r.牛肉总产量 + inp.进口量 - inp.出口量 - inp.国内消费量
    r.供需缺口yoy = (
        (r.供需缺口 - prev_calc.供需缺口) / prev_calc.供需缺口 if prev_calc and prev_calc.供需缺口 != 0 else None
    )

    return r


def calculate_all(inputs: dict[str, YearInput]) -> dict[str, YearCalculated]:
    """计算所有年度的完整数据"""
    result: dict[str, YearCalculated] = {}
    prev_calc: YearCalculated | None = None
    prev_input: YearInput | None = None

    for i, year in enumerate(YEARS):
        next_year = YEARS[i + 1] if i + 1 < len(YEARS) else None
        next_input = inputs[next_year] if next_year else None

        calc = calculate_year(year, inputs[year], next_input, prev_calc)

        # 补充需要上年输入的 yoy 计算
        if prev_input:
            if prev_input.实际期末奶用母牛存栏 != 0:
                calc.实际期末奶用yoy = (
                    inputs[year].实际期末奶用母牛存栏 - prev_input.实际期末奶用母牛存栏
                ) / prev_input.实际期末奶用母牛存栏
            if prev_input.实际期末肉用母牛存栏 != 0:
                calc.实际期末肉用yoy = (
                    inputs[year].实际期末肉用母牛存栏 - prev_input.实际期末肉用母牛存栏
                ) / prev_input.实际期末肉用母牛存栏
            if prev_input.实际期末育肥公牛存栏 != 0:
                calc.实际期末育肥yoy = (
                    inputs[year].实际期末育肥公牛存栏 - prev_input.实际期末育肥公牛存栏
                ) / prev_input.实际期末育肥公牛存栏
            if prev_input.进口量 != 0:
                calc.进口量yoy = (inputs[year].进口量 - prev_input.进口量) / prev_input.进口量
            if prev_input.国内消费量 != 0:
                calc.国内消费量yoy = (inputs[year].国内消费量 - prev_input.国内消费量) / prev_input.国内消费量

        result[year] = calc
        prev_calc = calc
        prev_input = inputs[year]

    return result
