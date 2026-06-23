# Page: 库存管理-库存概览
# 功能：计算每日库存指标，获取库存数量+金额数据，并直接生成双轴图表所需的left_data/right_data
# 功能：获取每日入库/出库数量（吨）明细数据
# 功能：计算资金占用仪表盘初始数据
# 功能：准备迷你折线图数据
# 功能：初始化卡片数据
# 功能：计算环比(qoq)、同比(yoy)

import logging
from datetime import datetime

import pandas as pd
from dateutil.relativedelta import relativedelta

from backend.services.computation.inventory_data_computation import (
    CONFIG,
    ComparisonCalculator,
    InventoryCalculator,
    InventoryDataLoader,
    TransactionDataTransformer,
    calculate_turnover,
    calculate_weighted_inventory_age,
    get_inventory_summary,
    logger,
    safe_numeric,
)

# 配置日志级别（不影响其他模块）
logging.getLogger(__name__).setLevel(logging.CRITICAL + 1)

# ===== 懒加载数据（避免模块导入时就加载）=====
_combined_df_cache = None


def get_combined_df() -> pd.DataFrame:
    """懒加载合并数据（单例模式）"""
    global _combined_df_cache
    if _combined_df_cache is None:
        logger.info("🔄 首次加载库存数据...")
        raw_data = InventoryDataLoader().load_data()
        _combined_df_cache = TransactionDataTransformer().combine_transaction_data(raw_data)
        logger.info(f"[OK] 库存数据加载完成：{len(_combined_df_cache)} 条记录")
    return _combined_df_cache


# 初始化日期范围（用于模块级别的初始化）
end_date = datetime.now().strftime("%Y-%m-%d")
start_date = (datetime.now() - relativedelta(days=180)).strftime("%Y-%m-%d")


def calculate_daily_inventory_metrics(start_date=None, end_date=None):
    """
    增强版每日库存指标计算函数（重构版：使用 ComparisonCalculator）
    1. 保留原有每日基础指标（库存数量、金额、入库/出库数量）
    2. 使用 ComparisonCalculator 计算环比(WoW)、同比(YoY)

    关键改进：
    1. 使用懒加载的 combined_df，避免重复加载数据
    2. 环比/同比计算逻辑移到 computation 模块的 ComparisonCalculator
    3. 职责清晰：计算在 computation，格式化在 show
    4. 优化：直接在 DataFrame 上操作，避免多次转换
    """
    # ===== 1. 使用懒加载的数据 =====
    combined_df = get_combined_df()
    if combined_df.empty:
        logger.warning("库存原始数据为空，返回空列表")
        return []

    # ===== 2. 计算每日基础库存指标（复用原有逻辑）=====
    calculator = InventoryCalculator(combined_df)

    # 计算重量（吨）维度的每日统计
    weight_stats = calculator.calculate_daily_stats(target_field="weight")
    weight_stats = calculator.fill_missing_dates(weight_stats, start_date, end_date)

    # 计算金额维度的每日统计（新增，若有金额字段）
    value_stats = calculator.calculate_daily_stats(target_field="total_rmb_value")
    value_stats = calculator.fill_missing_dates(value_stats, start_date, end_date)

    # ===== 3. 优化：直接在 DataFrame 上操作，避免多次转换 =====
    # 合并两个统计结果
    metrics_df = pd.DataFrame(
        {
            "日期": weight_stats.index.strftime(CONFIG.date_format),
            "库存数量(吨)": weight_stats["daily_net_inventory"].round(4),
            "入库数量(吨)": weight_stats["daily_inbound"].round(4),
            "出库数量(吨)": weight_stats["daily_outbound"].round(4),
            "库存金额(元)": value_stats["daily_net_inventory"].reindex(weight_stats.index, fill_value=0.0).round(2),
        }
    )

    # ===== 4. 使用 ComparisonCalculator 计算环比(WoW)、同比(YoY) =====

    # 计算环比
    metrics_df = ComparisonCalculator.calculate_wow(metrics_df, value_col="库存数量(吨)", date_col="日期")

    # 计算同比
    metrics_df = ComparisonCalculator.calculate_yoy(metrics_df, value_col="库存数量(吨)", date_col="日期")

    # 重命名列以匹配前端期望 + 格式化数值（一次性完成）
    metrics_df = metrics_df.rename(
        columns={
            "wow_value": "qoq_weight",
            "wow_quality": "qoq_quality",
            "yoy_value": "yoy_weight",
            "yoy_quality": "yoy_quality",
        }
    )

    # 格式化数值列
    metrics_df["qoq_weight"] = metrics_df["qoq_weight"].round(2)
    metrics_df["yoy_weight"] = metrics_df["yoy_weight"].round(2)

    # 转换为字典列表
    return metrics_df.to_dict("records")


def get_inventory_dual_axis_data(
    start_date: str | datetime | None = None,
    end_date: str | datetime | None = None,
    initial_quantity: float = 0.0,  # 初始库存数量（吨）
    initial_amount: float = 0.0,  # 初始库存金额
    group_by_columns: list[str] | None = None,
) -> tuple[list[dict], list[dict]]:
    """
    合并版：计算库存数量+金额数据，并直接生成双轴图表所需的left_data/right_data

    关键修复：
    1. 使用懒加载的 combined_df，避免重复加载数据
    2. 删除了重复的数据加载和转换逻辑

    :param start_date: 起始日期
    :param end_date: 结束日期
    :param initial_quantity: 初始库存数量（吨）
    :param initial_amount: 初始库存金额
    :param group_by_columns: 分组列（如['warehouse', 'category']）
    :return: (left_data, right_data) - 分别对应库存数量(吨)、库存金额的字典列表
    """
    # ========== 1. 使用懒加载的数据 ==========
    combined_df = get_combined_df()

    if combined_df.empty:
        logger.warning("原始库存数据为空，返回空列表")
        return [], []

    # ========== 2. 分别计算库存数量(吨)和库存金额 ==========
    # 2.1 计算库存数量（吨）：基于 weight 字段
    quantity_stats = get_inventory_summary(
        combined_df=combined_df,
        target_field="weight",
        start_date=start_date,
        end_date=end_date,
        initial_inventory=initial_quantity,
        group_by_columns=group_by_columns,
    )

    # 2.2 计算库存金额：基于 total_rmb_value 字段
    amount_stats = get_inventory_summary(
        combined_df=combined_df,
        target_field="total_rmb_value",
        start_date=start_date,
        end_date=end_date,
        initial_inventory=initial_amount,
        group_by_columns=group_by_columns,
    )

    # ========== 3. 合并两个指标的结果（按日期+分组列） ==========
    merge_keys = ["operation_date"] + (group_by_columns if group_by_columns else [])

    # 仅保留核心字段：日期、分组列、实际库存值
    quantity_cols = [col for col in merge_keys + ["actual_net_inventory"] if col in quantity_stats.columns]
    amount_cols = [col for col in merge_keys + ["actual_net_inventory"] if col in amount_stats.columns]

    # 确保列存在
    if not quantity_cols or not amount_cols:
        return [], []

    # 准备合并数据
    quantity_df = quantity_stats[quantity_cols].copy()
    quantity_df.rename(columns={"actual_net_inventory": "库存数量(吨)"}, inplace=True)

    amount_df = amount_stats[amount_cols].copy()
    amount_df.rename(columns={"actual_net_inventory": "库存金额"}, inplace=True)

    # 合并数据
    merged_df = pd.merge(quantity_df, amount_df, on=merge_keys, how="outer")

    # ========== 4. 数据格式化 ==========
    # 日期字段重命名为'date'（适配图表xField）
    if "operation_date" in merged_df.columns:
        merged_df.rename(columns={"operation_date": "date"}, inplace=True)
    elif "date" not in merged_df.columns:
        return [], []

    # 空值填充 + 数值精度处理
    if "库存数量(吨)" in merged_df.columns:
        merged_df["库存数量(吨)"] = merged_df["库存数量(吨)"].fillna(0.0).round(4)
    else:
        merged_df["库存数量(吨)"] = 0.0

    if "库存金额" in merged_df.columns:
        merged_df["库存金额"] = merged_df["库存金额"].fillna(0.0).round(2)
    else:
        merged_df["库存金额"] = 0.0

    # ========== 5. 校验并生成图表数据格式 ==========
    if merged_df.empty or "date" not in merged_df.columns:
        # 返回空列表而不是抛出异常
        return [], []

    # 左轴数据：库存数量(吨)（仅保留date和库存数量(吨)字段）
    left_cols = ["date", "库存数量(吨)"]
    left_data = merged_df[left_cols].to_dict("records") if all(col in merged_df.columns for col in left_cols) else []

    # 右轴数据：库存金额（仅保留date和库存金额字段）
    right_cols = ["date", "库存金额"]
    right_data = merged_df[right_cols].to_dict("records") if all(col in merged_df.columns for col in right_cols) else []

    # 确保返回的是列表格式
    if not isinstance(left_data, list):
        left_data = []
    if not isinstance(right_data, list):
        right_data = []

    return left_data, right_data


def get_daily_inbound_outbound_data(target_field="weight") -> list[dict]:
    """
    获取每日入库/出库数量（吨）明细数据

    关键修复：
    1. 使用懒加载的 combined_df，避免重复加载数据
    2. 删除了重复的数据加载和转换逻辑
    """
    # 1. 使用懒加载的数据
    combined_df = get_combined_df()

    if combined_df.empty:
        logger.warning("无每日出入库数据")
        return []

    # 2. 调用核心统计函数，获取每日明细（无分组，仅按日期）
    daily_summary = get_inventory_summary(
        combined_df=combined_df,
        target_field="weight",  # 按重量（吨）统计
        initial_inventory=0.0,
        group_by_columns=None,  # 不分组，仅按日期维度
    )

    # 3. 数据格式化与容错处理
    if daily_summary.empty:
        logger.warning("无每日出入库数据")
        return []

    # 4. 构造每日数据字典列表（转换为长格式，适配 AntdLine 组件）
    daily_data = []
    for _, row in daily_summary.iterrows():
        date_str = row["operation_date"]
        # 入库数据
        daily_data.append({"日期": date_str, "类型": "入库", "数值": round(row["daily_inbound"], 2)})
        # 出库数据
        daily_data.append({"日期": date_str, "类型": "出库", "数值": round(row["daily_outbound"], 2)})

    # 5. 按日期升序排序
    daily_data = sorted(daily_data, key=lambda x: x["日期"])

    return daily_data


# ===== 模块级别初始化（懒加载优化）=====
# 注意：这些变量在模块导入时不会立即计算，只有在被访问时才会触发计算


def _initialize_module_data():
    """初始化模块级别的数据（懒加载）"""
    global initial_card_data, daily_metrics_list

    # 1. 调用增强版函数，获取含qoq/yoy的每日指标
    daily_metrics_list = calculate_daily_inventory_metrics(start_date, end_date)

    # 2. 标准化目标日期格式
    target_date = pd.to_datetime(end_date).strftime(CONFIG.date_format)

    # 3. 筛选目标日期的指标（简化写法）
    target_metrics = next(
        (m for m in daily_metrics_list if m["日期"] == target_date),
        {
            "库存数量(吨)": 0.0,
            "库存金额(元)": 0.0,
            "入库数量(吨)": 0.0,
            "出库数量(吨)": 0.0,
            "qoq_weight": 0.0,
            "yoy_weight": 0.0,
        },
    )

    # 4. 卡片数据配置（优化：直接在配置中定义映射关系）
    card_configs = [
        {"title": "库存数量", "metric_key": "库存数量(吨)", "unit": "吨"},
        {"title": "库存金额", "metric_key": "库存金额(元)", "unit": "元"},
        {"title": "入库数量", "metric_key": "入库数量(吨)", "unit": "吨"},
        {"title": "出库数量", "metric_key": "出库数量(吨)", "unit": "吨"},
    ]

    # 5. 生成卡片数据
    initial_card_data = []
    for config in card_configs:
        raw_value = target_metrics.get(config["metric_key"], 0.0)
        value = f"{raw_value:,.0f}"
        qoq = f"{target_metrics.get('qoq_weight', 0.0):.2f}"
        yoy = f"{target_metrics.get('yoy_weight', 0.0):.2f}"

        initial_card_data.append(
            {
                "title": config["title"],
                "time": f"{start_date} 至 {end_date}",
                "value": value,
                "qoq": qoq,
                "yoy": yoy,
                "unit": config["unit"],
            }
        )

    return initial_card_data, daily_metrics_list


# 延迟初始化：只有在被访问时才会计算
_card_data_cache = None
_daily_metrics_cache = None


def _get_or_initialize_card_data():
    """懒加载卡片数据和每日指标（单例模式）"""
    global _card_data_cache, _daily_metrics_cache

    if _card_data_cache is None or _daily_metrics_cache is None:
        logger.info("🔄 首次计算卡片数据...")
        _card_data_cache, _daily_metrics_cache = _initialize_module_data()
        logger.info("[OK] 卡片数据计算完成")

    return _card_data_cache, _daily_metrics_cache


# 提供向后兼容的访问方式
def get_initial_card_data():
    """获取初始卡片数据"""
    card_data, _ = _get_or_initialize_card_data()
    return card_data


def get_daily_metrics_list():
    """获取每日指标列表"""
    _, daily_metrics = _get_or_initialize_card_data()
    return daily_metrics


# 计算资金占用仪表盘初始数据(后期与实际资金占用调整)
def prepare_capital_gauge_data():
    """计算资金占用仪表盘初始数据"""
    card_data, _ = _get_or_initialize_card_data()

    # 从卡片数据中提取库存金额
    inventory_amount_card = next((card for card in card_data if card["title"] == "库存金额"), None)

    if inventory_amount_card:
        # 移除逗号并转换为浮点数
        current_capital = float(inventory_amount_card["value"].replace(",", ""))
    else:
        current_capital = 0.0

    warning_line = 2000.0
    percent = min(current_capital / warning_line if warning_line > 0 else 0, 1.0)
    capital_text = f"¥ {current_capital:,.0f}"

    return percent, capital_text


# 准备迷你折线图数据（优化：复用已计算的数据）
def prepare_mini_chart_data(metric_type):
    """准备迷你折线图数据（优化版：使用懒加载）"""
    # 1. 使用懒加载获取数据
    _, daily_metrics = _get_or_initialize_card_data()

    if not daily_metrics:
        return []

    # 2. 定义指标类型与数据字段的映射关系
    metric_field_mapping = {
        "库存数量": "库存数量(吨)",
        "库存金额": "库存金额(元)",
        "入库数量": "入库数量(吨)",
        "出库数量": "出库数量(吨)",
    }

    # 3. 校验指标类型合法性
    if metric_type not in metric_field_mapping:
        logger.warning(f"无效的指标类型: {metric_type}")
        return []

    target_field = metric_field_mapping[metric_type]

    # 4. 从字典列表中提取目标字段数据
    data = []
    for item in daily_metrics:
        val = item.get(target_field, 0.0)
        data.append(max(0, safe_numeric(val)))

    # 5. 截取最后20条数据
    processed_data = data[-20:] if len(data) >= 20 else data

    return processed_data


# ==========================================================================================================
# Page2


def get_inventory_snapshot_by_date(
    target_date: str,
    target_field: str = "weight",
    initial_inventory: float = 0.0,
    group_by_columns: str | list[str] | None = None,
    series: str = "全部",
) -> pd.DataFrame:
    # 使用懒加载的数据
    combined_df = get_combined_df()

    # 日期处理
    target_date_dt = pd.to_datetime(target_date)
    target_date_str = target_date_dt.strftime(CONFIG.date_format)

    # 分组列处理
    group_list = []
    if group_by_columns:
        if isinstance(group_by_columns, str):
            group_list = [group_by_columns.strip()]
        else:
            group_list = [col.strip() for col in group_by_columns]

    # 确保 type_of_Business 在分组列中
    if "type_of_Business" not in group_list:
        group_list.insert(0, "type_of_Business")

    valid_cols = [col for col in group_list if col in combined_df.columns]

    # 优化：只查询目标日期的数据，如果没有数据再扩大范围
    # 第一次尝试：只查询目标日期
    inventory_data = get_inventory_summary(
        combined_df=combined_df,
        target_field=target_field,
        start_date=target_date_dt,
        end_date=target_date_dt,
        initial_inventory=initial_inventory,
        group_by_columns=valid_cols,
    )

    # 如果目标日期没有数据，扩大范围向前查找
    if inventory_data.empty or target_date_str not in inventory_data["operation_date"].values:
        logger.warning(f"目标日期 {target_date_str} 没有数据，向前查找最近30天")
        search_start_date = target_date_dt - pd.Timedelta(days=30)
        inventory_data = get_inventory_summary(
            combined_df=combined_df,
            target_field=target_field,
            start_date=search_start_date,
            end_date=target_date_dt,
            initial_inventory=initial_inventory,
            group_by_columns=valid_cols,
        )

    if inventory_data.empty:
        logger.warning("查询范围内没有库存数据")
        result_cols = [col for col in valid_cols + ["actual_net_inventory"]]
        return pd.DataFrame(columns=result_cols)

    # 筛选目标日期
    snapshot = inventory_data[inventory_data["operation_date"] == target_date_str].copy()

    # 如果目标日期没有数据，使用最近的日期
    if snapshot.empty:
        inventory_data_dates = pd.to_datetime(inventory_data["operation_date"], errors="coerce")
        valid_dates = inventory_data_dates[inventory_data_dates <= target_date_dt]

        if not valid_dates.empty:
            nearest_date = valid_dates.max()
            nearest_date_str = nearest_date.strftime(CONFIG.date_format)
            logger.info(f"使用最近日期: {nearest_date_str} (目标日期: {target_date_str})")
            snapshot = inventory_data[inventory_data["operation_date"] == nearest_date_str].copy()
        else:
            earliest_date = inventory_data_dates.min()
            earliest_date_str = earliest_date.strftime(CONFIG.date_format)
            logger.info(f"使用最早日期: {earliest_date_str} (目标日期: {target_date_str})")
            snapshot = inventory_data[inventory_data["operation_date"] == earliest_date_str].copy()

        if snapshot.empty:
            result_cols = [col for col in valid_cols + ["actual_net_inventory"] if col in inventory_data.columns]
            return pd.DataFrame(columns=result_cols)

    result_cols = [col for col in valid_cols + ["actual_net_inventory"] if col in snapshot.columns]

    if series == "全部":
        # 汇总所有业务类型
        summary_dimensions = [col for col in valid_cols if col != "type_of_Business"]

        if summary_dimensions:
            result = snapshot.groupby(summary_dimensions, as_index=False)["actual_net_inventory"].sum()
        else:
            total_inventory = snapshot["actual_net_inventory"].sum()
            result = pd.DataFrame({"actual_net_inventory": [total_inventory]})

        result.insert(0, "type_of_Business", "全部")

    else:
        # 筛选特定业务类型
        filtered_snapshot = snapshot[snapshot["type_of_Business"] == series]
        if filtered_snapshot.empty:
            result = pd.DataFrame(columns=result_cols)
        else:
            result = filtered_snapshot[result_cols].copy()

    # 格式化
    result = result.reset_index(drop=True)
    if "actual_net_inventory" in result.columns:
        result["actual_net_inventory"] = result["actual_net_inventory"].round(4)

    return result


def get_customer_inventory_by_date(
    end_date: str | datetime | pd.Timestamp,
    target_field: str = "weight",
    initial_inventory: float = 0.0,
    group_by_columns: str = "customer",
) -> list[dict]:
    # 使用懒加载的数据
    combined_df = get_combined_df()

    # 日期转换与搜索范围计算
    end_date_dt = pd.to_datetime(end_date)
    end_date_str = end_date_dt.strftime(CONFIG.date_format)
    search_start_date = end_date_dt - pd.Timedelta(days=30)

    # 获取库存汇总数据
    inventory_summary = get_inventory_summary(
        combined_df=combined_df,
        target_field=target_field,
        start_date=search_start_date,
        end_date=end_date_dt,
        initial_inventory=initial_inventory,
        group_by_columns=group_by_columns,
    )

    # 空值检查
    if inventory_summary.empty:
        logger.warning(
            f"库存汇总数据为空，日期范围: {search_start_date.strftime(CONFIG.date_format)} 到 {end_date_str}"
        )
        return []

    # 筛选目标日期数据
    snapshot = inventory_summary[inventory_summary["operation_date"] == end_date_str].copy()

    # 如果目标日期没有数据，查找最近日期
    if snapshot.empty:
        inv_dates = pd.to_datetime(inventory_summary["operation_date"], errors="coerce")
        valid_dates = inv_dates[inv_dates <= end_date_dt]

        # 空值检查：如果没有有效日期，返回空列表
        if valid_dates.empty:
            logger.warning(f"没有找到小于等于目标日期 {end_date_str} 的数据")
            return []

        target_date = valid_dates.max()
        target_date_str = target_date.strftime(CONFIG.date_format)
        logger.info(f"使用最近日期: {target_date_str} (目标日期: {end_date_str})")
        snapshot = inventory_summary[inventory_summary["operation_date"] == target_date_str].copy()

    # 再次检查是否为空
    if snapshot.empty:
        logger.warning("筛选后的快照数据为空")
        return []

    # 整理结果
    result = snapshot[[group_by_columns, "actual_net_inventory"]].copy()
    result.rename(columns={"actual_net_inventory": "库存数量"}, inplace=True)
    result["库存数量"] = result["库存数量"].round(2)
    result = result.sort_values("库存数量", ascending=False).reset_index(drop=True)

    return result.to_dict("records")


def inventory_turnover_data_show(
    group_by_columns: list = None, start_date: str | None = None, end_date: str | None = None
):
    """基础周转天数计算"""
    # 使用懒加载的数据
    combined_df = get_combined_df()

    # 计算周转数据
    turnover_df = calculate_turnover(
        combined_df=combined_df,
        target_field="weight",
        rolling_window=30,
        start_date=start_date,
        end_date=end_date,
        initial_inventory=0.0,
        group_by_columns=group_by_columns,
    )

    if not turnover_df.empty:
        # 重命名列为中文
        rename_map = {"operation_date": "日期", "库存周转天数_平均库存": "库存周转天数", "当日库存": "当日库存"}
        turnover_df = turnover_df.rename(columns={k: v for k, v in rename_map.items() if k in turnover_df.columns})

        # 构建保留列（基础列 + 有效分组列）
        keep_cols = ["日期", "库存周转天数"]
        if group_by_columns:
            group_cols = [group_by_columns] if isinstance(group_by_columns, str) else group_by_columns
            keep_cols += [col for col in group_cols if col in turnover_df.columns and col not in keep_cols]

        # 添加当日库存列（如果存在）
        if "当日库存" in turnover_df.columns:
            keep_cols.append("当日库存")

        # 过滤有效列并保留2位小数
        turnover_df = turnover_df[[col for col in keep_cols if col in turnover_df.columns]]
        if "库存周转天数" in turnover_df.columns:
            turnover_df["库存周转天数"] = turnover_df["库存周转天数"].round(2)

    return turnover_df.to_dict("records")


def get_weighted_age_range_data_show(
    start_date: str,
    end_date: str,
    target_field: str = "weight",
    initial_inventory: float = 0.0,
    group_by_columns: str | list[str] | None = None,
    series: str = "全部",
    include_same_day: bool = False,
) -> pd.DataFrame:
    """获取加权平均库龄数据，支持动态分组列和系列筛选"""
    # 使用懒加载的数据
    combined_df = get_combined_df()

    # 1. 分组列处理（简化）
    group_list = (
        [group_by_columns.strip()]
        if isinstance(group_by_columns, str)
        else [col.strip() for col in group_by_columns]
        if group_by_columns
        else []
    )
    main_group_col = group_list[0] if group_list else "type_of_Business"
    if not group_list:
        group_list = [main_group_col]
    valid_cols = [col for col in group_list if col in combined_df.columns]

    # 2. 计算加权库龄
    df = calculate_weighted_inventory_age(
        combined_df=combined_df,
        start_date=start_date,
        end_date=end_date,
        target_field=target_field,
        initial_inventory=initial_inventory,
        group_by_columns=valid_cols if valid_cols else None,
    )
    if df.empty:
        return pd.DataFrame()

    # 3. 日期列处理
    if "operation_date" not in df.columns:
        df = df.rename(columns={"统计日期": "operation_date"}) if "统计日期" in df.columns else pd.DataFrame()
        if df.empty:
            return df

    # 4. 筛选/汇总逻辑
    if series == "全部" and main_group_col in df.columns:
        agg_groups = ["operation_date"] + [col for col in valid_cols if col != main_group_col]
        result = df.groupby(agg_groups)["加权平均库龄"].mean().reset_index()
        result.insert(0, main_group_col, "全部")
    elif series != "全部" and main_group_col in df.columns:
        result = df[df[main_group_col] == series].copy()
    else:
        result = df.copy()

    # 5. 格式化排序
    if "operation_date" in result.columns:
        result["operation_date"] = pd.to_datetime(result["operation_date"], errors="coerce").dt.strftime("%Y-%m-%d")
        result = result.sort_values("operation_date").reset_index(drop=True)
    if "加权平均库龄" in result.columns:
        result["加权平均库龄"] = result["加权平均库龄"].round(2)

    # 6. 重命名列为中文（统一输出格式）
    rename_map = {"operation_date": "日期"}
    result = result.rename(columns={k: v for k, v in rename_map.items() if k in result.columns})

    return result


def get_weighted_age_data_show(group_by_columns: list = None):
    """计算加权平均库龄（无分组）"""
    # 使用懒加载的数据
    if group_by_columns is None:
        group_by_columns = ["type_of_Business"]
    combined_df = get_combined_df()

    weighted_age_df = calculate_weighted_inventory_age(
        combined_df=combined_df,
        start_date=start_date,
        end_date=end_date,
        target_field="weight",  # 使用重量计算
        initial_inventory=0.0,
        group_by_columns=group_by_columns,  # 无分组
    )
    # 保留2位小数
    weighted_age_df["加权平均库龄"] = weighted_age_df["加权平均库龄"].round(2)

    # 重命名列为中文
    rename_map = {"operation_date": "日期"}
    weighted_age_df = weighted_age_df.rename(
        columns={k: v for k, v in rename_map.items() if k in weighted_age_df.columns}
    )

    return weighted_age_df[["日期", "加权平均库龄"]].to_dict("records")


# ==========================================================================================================================================================================================
# Page3


def inventory_categorized_summary(
    group_by_columns: str | list[str] | None = None,
    target_field: str = "weight",
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[pd.DataFrame]:
    """
    Get categorized inventory summary data

    Args:
        group_by_columns: Columns for grouping (optional)
        target_field: Target field for calculation, default "weight"
        start_date: Start date for filtering (optional)
        end_date: End date for filtering (optional)

    Returns:
        Tuple containing the DataFrame result
    """
    # 使用懒加载的数据
    combined_df = get_combined_df()

    result_df = get_inventory_summary(
        combined_df=combined_df,
        target_field=target_field,
        start_date=start_date,
        end_date=end_date,
        initial_inventory=0.0,
        group_by_columns=group_by_columns,
    )

    # Define columns to keep
    keep_cols = ["operation_date"]

    # Add group columns
    if group_by_columns:
        if isinstance(group_by_columns, str):
            group_list = [group_by_columns]
        else:
            group_list = list(group_by_columns)
        keep_cols.extend([col for col in group_list if col in result_df.columns])

    # Add inventory column
    keep_cols.append("actual_net_inventory")

    # Filter columns
    result_df = result_df[[col for col in keep_cols if col in result_df.columns]]

    # 保留2位小数
    if "actual_net_inventory" in result_df.columns:
        result_df["actual_net_inventory"] = result_df["actual_net_inventory"].round(2)

    # 重命名列为中文
    rename_map = {"operation_date": "日期", "actual_net_inventory": "实际净库存"}
    result_df = result_df.rename(columns={k: v for k, v in rename_map.items() if k in result_df.columns})

    return (result_df,)
