"""宏观分析数据源 ORM 模型 — 持久化上传的 Excel 数据到 SQLite"""

from __future__ import annotations

from sqlalchemy import Column, Float, Integer, String, UniqueConstraint

from backend.src.db.base import Base


class MacroSourceData(Base):
    """宏观分析数据源表（宽表，一行 = 一个月，一列 = 一个指标）"""

    __tablename__ = "macro_source_data"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), nullable=False, index=True, comment="月份，格式 YYYY-MM-DD")

    # ── CPI 核心指标 ──
    cpi_ring = Column(Float, nullable=True, comment="CPI环比")
    food_ring = Column(Float, nullable=True, comment="食品CPI环比")
    non_food_ring = Column(Float, nullable=True, comment="非食品CPI环比")

    # ── 权重 ──
    food_weight = Column(Float, nullable=True, comment="食品权重")
    pork_weight = Column(Float, nullable=True, comment="猪肉权重")

    # ── 食品相关外生变量 ──
    veg = Column(Float, nullable=True, comment="蔬菜批发价格指数")
    pork = Column(Float, nullable=True, comment="猪肉市场价")
    sow = Column(Float, nullable=True, comment="能繁母猪存栏")
    pig_grain = Column(Float, nullable=True, comment="猪粮比价")

    # ── 宏观价格 ──
    crb = Column(Float, nullable=True, comment="CRB商品价格指数")
    crude = Column(Float, nullable=True, comment="布伦特原油期货结算价")
    pmi = Column(Float, nullable=True, comment="制造业PMI")

    # ── 其他外生变量 ──
    ppi_consumer = Column(Float, nullable=True, comment="PPI生活资料当月同比")
    agri_input = Column(Float, nullable=True, comment="农业生产资料价格指数")
    m1 = Column(Float, nullable=True, comment="M1同比")
    soi = Column(Float, nullable=True, comment="南方涛动指数")
    coal = Column(Float, nullable=True, comment="焦煤期货结算价")
    bond10y = Column(Float, nullable=True, comment="10年国债到期收益率")

    # ── 食品子项 CPI 环比（方案A/B 食品子项建模用） ──
    food_oil_ring = Column(Float, nullable=True, comment="CPI食用油环比")
    food_meat_ring = Column(Float, nullable=True, comment="CPI畜肉类环比")
    food_egg_ring = Column(Float, nullable=True, comment="CPI蛋类环比")
    food_pork_ring = Column(Float, nullable=True, comment="CPI猪肉环比（子项模型专用）")
    food_veg_ring = Column(Float, nullable=True, comment="CPI鲜菜环比")
    food_fruit_ring = Column(Float, nullable=True, comment="CPI鲜果环比")
    food_aquatic_ring = Column(Float, nullable=True, comment="CPI水产品环比")
    # ── 新增食品子项 CPI 环比 ──
    food_grain_ring = Column(Float, nullable=True, comment="CPI粮食环比")
    food_dairy_ring = Column(Float, nullable=True, comment="CPI奶类环比")
    food_tobacco_ring = Column(Float, nullable=True, comment="CPI烟酒环比")

    # ── 食品子项外生变量 ──
    peanut_oil = Column(Float, nullable=True, comment="桶装花生油零售价")
    egg_wholesale = Column(Float, nullable=True, comment="鸡蛋批发价")
    beef_wholesale = Column(Float, nullable=True, comment="牛肉批发价")
    veg28 = Column(Float, nullable=True, comment="28种蔬菜批发价（子项模型专用）")
    fruit6 = Column(Float, nullable=True, comment="6种水果批发价")
    aquatic4 = Column(Float, nullable=True, comment="4种水产品批发价")
    # 食品子项权重（方案A sub_synthesis 模式用）
    meat_weight = Column(Float, nullable=True, comment="畜肉类占食品权重比例")
    egg_weight = Column(Float, nullable=True, comment="蛋类占食品权重比例")
    aquatic_weight = Column(Float, nullable=True, comment="水产品占食品权重比例")
    vegetable_weight = Column(Float, nullable=True, comment="鲜菜占食品权重比例")
    fruit_weight = Column(Float, nullable=True, comment="鲜果占食品权重比例")
    oil_weight = Column(Float, nullable=True, comment="食用油占食品权重比例")
    # ── 新增食品子项权重 ──
    grain_weight = Column(Float, nullable=True, comment="粮食占食品权重比例")
    dairy_weight = Column(Float, nullable=True, comment="奶类占食品权重比例")
    tobacco_weight = Column(Float, nullable=True, comment="烟酒占食品权重比例")

    __table_args__ = (
        UniqueConstraint("date", name="uq_macro_source_date"),
        {"comment": "宏观分析数据源表"},
    )
