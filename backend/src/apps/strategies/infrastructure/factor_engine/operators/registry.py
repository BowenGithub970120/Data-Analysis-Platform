"""
算子注册表 — 名称 → 函数映射

供公式引擎使用，公式中引用算子名称时通过此注册表查找对应函数。
"""

from . import level0_core as l0
from . import level1_apply as l1
from . import level2_indicator as l2

# Level 0 核心算子 (不需要 MultiIndex 分组)
LEVEL0_REGISTRY = {
    "RD": l0.RD,
    "RET": l0.RET,
    "REF": l0.REF,
    "DIFF": l0.DIFF,
    "STD": l0.STD,
    "SUM": l0.SUM,
    "CONST": l0.CONST,
    "HHV": l0.HHV,
    "LLV": l0.LLV,
    "HHVBARS": l0.HHVBARS,
    "LLVBARS": l0.LLVBARS,
    "MA": l0.MA,
    "EMA": l0.EMA,
    "SMA": l0.SMA,
    "DMA": l0.DMA,
    "WMA": l0.WMA,
    "AVEDEV": l0.AVEDEV,
    "SLOPE": l0.SLOPE,
    "FORCAST": l0.FORCAST,
    "LAST": l0.LAST,
    "DECAYLINEAR": l0.DECAYLINEAR,
    "SIGN": l0.SIGN,
    "SIGNEDPOWER": l0.SIGNEDPOWER,
    "ABS": l0.ABS,
    "LOG": l0.LOG,
    "POWER": l0.POWER,
    "DELAY": l0.DELAY,
    "SCALE": l0.SCALE,
    "AS_FLOAT": l0.AS_FLOAT,
}

# Level 1 应用算子 (截面/时序/条件逻辑)
LEVEL1_REGISTRY = {
    "RANK": l1.RANK,
    "RETURNS": l1.RETURNS,
    "FUTURE_RETURNS": l1.FUTURE_RETURNS,
    "STDDEV": l1.STDDEV,
    "CORRELATION": l1.CORRELATION,
    "MIN": l1.MIN,
    "MAX": l1.MAX,
    "TS_RANK": l1.TS_RANK,
    "DELTA": l1.DELTA,
    "ADV": l1.ADV,
    "TS_MIN": l1.TS_MIN,
    "TS_MAX": l1.TS_MAX,
    "TS_ARGMAX": l1.TS_ARGMAX,
    "TS_ARGMIN": l1.TS_ARGMIN,
    "TS_MEAN": l1.TS_MEAN,
    "DECAY_LINEAR": l1.DECAY_LINEAR,
    "PRODUCT": l1.PRODUCT,
    "COVARIANCE": l1.COVARIANCE,
    "VWAP": l1.VWAP,
    "CAP": l1.CAP,
    "COUNT": l1.COUNT,
    "EVERY": l1.EVERY,
    "EXIST": l1.EXIST,
    "FILTER": l1.FILTER,
    "SUMIF": l1.SUMIF,
    "BARSLAST": l1.BARSLAST,
    "BARSLASTCOUNT": l1.BARSLASTCOUNT,
    "CROSS": l1.CROSS,
    "LONGCROSS": l1.LONGCROSS,
    "VALUEWHEN": l1.VALUEWHEN,
    "INDUSTRY_NEUTRALIZE": l1.INDUSTRY_NEUTRALIZE,
    "IF": l1.IF,
}

# Alpha101/191 兼容别名 — 单独映射，不混入 LEVEL1_REGISTRY
# （按测试约定，注册表结构应只包含"真正"的核心算子；
#  别名通过 _ALIASES 在查询时透明展开，行为兼容。）
_ALIASES = {
    "CORR": l1.CORR,
    "COPY": l1.COPY,
    "HIGHDAY": l1.HIGHDAY,
    "MEAN": l1.MEAN,
    "SUMAC": l1.SUMAC,
    "TSMAX": l1.TSMAX,
    "TSMIN": l1.TSMIN,
    "TSRANK": l1.TSRANK,
}

# Level 2 技术指标 (多输入，通常返回元组或单 Series)
LEVEL2_REGISTRY = {
    "MACD": l2.MACD,
    "KDJ": l2.KDJ,
    "RSI": l2.RSI,
    "WR": l2.WR,
    "CCI": l2.CCI,
    "BIAS": l2.BIAS,
    "PSY": l2.PSY,
    "BOLL": l2.BOLL,
    "ATR": l2.ATR,
    "KTN": l2.KTN,
    "TAQ": l2.TAQ,
    "BBI": l2.BBI,
    "OBV": l2.OBV,
    "MFI": l2.MFI,
    "EMV": l2.EMV,
    "MTM": l2.MTM,
    "ROC": l2.ROC,
    "DPO": l2.DPO,
    "BRAR": l2.BRAR,
    "MASS": l2.MASS,
    "ASI": l2.ASI,
    "DMI": l2.DMI,
    "TRIX": l2.TRIX,
    "EXPMA": l2.EXPMA,
    "DFMA": l2.DFMA,
}

# 合并注册表 (Level 2 优先级最低, 同名时 Level 0/1 覆盖)
# 兼容别名单独追加：用户写 "MEAN" 时仍可解析到 l1.MEAN，但不影响 LEVEL1_REGISTRY 的纯度
FULL_REGISTRY: dict = {**LEVEL2_REGISTRY, **LEVEL1_REGISTRY, **LEVEL0_REGISTRY, **_ALIASES}


def get_operator(name: str):
    """按名称查找算子函数, 不存在则返回 None（包含别名查找）"""
    return FULL_REGISTRY.get(name)


def list_operators(level: int | None = None) -> dict:
    """列出所有注册算子

    Args:
        level: 0/1/2 筛选层级, None 返回全部
    """
    if level == 0:
        return dict(LEVEL0_REGISTRY)
    elif level == 1:
        return dict(LEVEL1_REGISTRY)
    elif level == 2:
        return dict(LEVEL2_REGISTRY)
    return dict(FULL_REGISTRY)
