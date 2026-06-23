"""
客户数据计算模块
用于获取和操作 customer_management.db 数据库中的数据
数据库路径: database/data/customer_management.db
"""

# 注意：不全局覆盖 builtins.print，避免影响其他模块的调试输出
# 如需抑制本模块的 print，请改用 logging 模块进行输出控制
import logging as _logging
import os
import sqlite3

import pandas as pd
from dateutil.relativedelta import relativedelta

_logger = _logging.getLogger(__name__)

# 数据库路径（统一使用 database/data/ 目录下的 customer_management.db）
_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
DB_PATH = os.getenv("CUSTOMER_DB_PATH", os.path.join(_DATA_DIR, "customer_management.db"))


def get_db_connection():
    """获取数据库连接"""
    return sqlite3.connect(DB_PATH)


def get_qichacha_data(limit: int | None = None, offset: int = 0) -> list[dict]:
    """获取企查查基础数据表中的数据"""
    conn = get_db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        query = "SELECT * FROM `企查查基础数据`"
        params = []
        if limit is not None:
            query += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])

        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def get_customer_archive_data(limit: int | None = None, offset: int = 0) -> list[dict]:
    """获取客户档案列表表中的数据"""
    conn = get_db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        query = "SELECT * FROM `客户档案列表`"
        params = []
        if limit is not None:
            query += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])

        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def calculate_company_region_data(limit: int | None = None, offset: int = 0) -> pd.DataFrame:
    """计算各省份企业数量，返回透视表结果"""
    # 1. 获取数据并转换为DataFrame
    qcc_data_list = get_qichacha_data(limit=limit, offset=offset)
    company_data_from_qcc = pd.DataFrame(qcc_data_list)

    # 2. 执行透视表计算
    region_company_count = pd.pivot_table(
        data=company_data_from_qcc,
        values=["企业名称"],
        index=["所属省份"],
        aggfunc=pd.Series.nunique,
        fill_value=0,
        margins=True,
        margins_name="总计",
    )
    region_company_count.reset_index(inplace=True)
    region_company_count.rename(
        columns={"企业名称": "企业数量"},  # 列名映射：原列名 -> 新列名
        inplace=True,  # 原地修改，不创建新的DataFrame（节省内存）
    )

    # 3. 简化列名
    return region_company_count


def normalize_province_name(province):
    """
    标准化省份名称，确保和地图JSON中的名称匹配
    例如："广东省" → "广东"，"北京市" → "北京"，"广西壮族自治区" → "广西"
    """
    if pd.isna(province) or province.strip() == "":
        return "未知"

    province = str(province).strip()
    # 移除省份/自治区/直辖市/特别行政区等后缀
    suffixes = ["省", "自治区", "直辖市", "特别行政区", "市", "维吾尔自治区", "壮族自治区", "回族自治区"]
    for suffix in suffixes:
        province = province.replace(suffix, "")

    # 特殊映射（根据实际数据调整）
    province_mapping = {
        "深圳": "广东",  # 深圳归到广东省
        # 注意：地图JSON中使用的是简称，如"西藏"、"内蒙古"，不是全称
    }
    return province_mapping.get(province, province)


def get_province_statistics():
    """
    获取省份统计数据，生成地图所需格式数据
    :return: 省份统计数据列表，格式：[{"name": "广东", "value": 12}, ...]
    """
    try:
        # 调用指定函数获取透视表数据
        region_company_count = calculate_company_region_data()

        # 数据预处理：过滤掉"总计"行
        region_company_count = region_company_count[region_company_count["所属省份"] != "总计"].reset_index(drop=True)

        # 数据清洗：标准化省份名称
        region_company_count["所属省份"] = region_company_count["所属省份"].apply(normalize_province_name)

        # 过滤掉"未知"省份
        region_company_count = region_company_count[region_company_count["所属省份"] != "未知"].reset_index(drop=True)

        # 转换为地图所需格式，处理 NaN 值
        res = []
        for _, row in region_company_count.iterrows():
            province_name = row["所属省份"]
            company_count = row["企业数量"]

            # 处理 NaN 值
            if pd.isna(province_name) or not province_name or str(province_name).strip() == "":
                continue
            if pd.isna(company_count):
                company_count = 0
            else:
                try:
                    company_count = int(float(company_count))
                except (ValueError, TypeError):
                    company_count = 0

            res.append({"name": str(province_name).strip(), "value": company_count})

        # 定义地图需要的所有省份（和CHINAJSON严格匹配）
        all_provinces = [
            "广东",
            "浙江",
            "江苏",
            "山东",
            "四川",
            "湖北",
            "河南",
            "河北",
            "辽宁",
            "云南",
            "北京",
            "安徽",
            "上海",
            "广西",
            "福建",
            "湖南",
            "陕西",
            "重庆",
            "江西",
            "山西",
            "黑龙江",
            "贵州",
            "内蒙古",
            "新疆",
            "吉林",
            "天津",
            "甘肃",
            "宁夏",
            "海南",
            "青海",
            "西藏",
            "台湾",
        ]

        # 构建最终结果（确保所有省份都存在，无数据则为0）
        province_stat_dict = {item["name"]: item["value"] for item in res}
        final_result = []
        for province in all_provinces:
            final_result.append({"name": province, "value": province_stat_dict.get(province, 0)})

        return final_result

    except Exception as e:
        _logger.error(f"获取省份统计数据时出错：{str(e)}")
        # 返回默认空数据
        all_provinces = [
            "广东",
            "浙江",
            "江苏",
            "山东",
            "四川",
            "湖北",
            "河南",
            "河北",
            "辽宁",
            "云南",
            "北京",
            "安徽",
            "上海",
            "广西",
            "福建",
            "湖南",
            "陕西",
            "重庆",
            "江西",
            "山西",
            "黑龙江",
            "贵州",
            "内蒙古",
            "新疆",
            "吉林",
            "天津",
            "甘肃",
            "宁夏",
            "海南",
            "青海",
            "西藏",
            "台湾",
        ]
        return [{"name": p, "value": 0} for p in all_provinces]


def get_total_company_count():
    """
    获取客商总数（所有企业的总计数量）
    :return: 客商总数
    """
    try:
        region_company_count = calculate_company_region_data()
        # 获取总计行的企业数量
        total_row = region_company_count[region_company_count["所属省份"] == "总计"]
        if not total_row.empty:
            return int(total_row["企业数量"].iloc[0])
        return 0
    except Exception as e:
        _logger.error(f"获取客商总数时出错：{str(e)}")
        return 0


def calculate_customer_stats():
    """
    客商数据统计核心函数
    功能：计算客商总数、环同比，本年累计新增及同比，本周新增环同比
    依赖：已定义的get_customer_archive_data（返回字典列表的函数）
    返回：包含所有指定统计指标的字典
    """
    # ---------------------- 第一步：数据获取 + 字典列表转DataFrame + 数据筛选 ----------------------
    # 1. 调用函数获取字典列表数据（可传入limit/offset，此处默认获取全部数据）
    customer_dict_list = get_customer_archive_data()

    # 2. 关键：将字典列表直接转换为pandas.DataFrame（自动以字典键作为列名）
    customer_df = pd.DataFrame(customer_dict_list)

    # 3. 对转换后的DataFrame进行筛选（原逻辑不变，列名直接匹配）
    # 先判断列是否存在（可选，提升代码健壮性）
    required_columns = ["启用状态", "冻结状态", "客户名称", "创建时间"]
    for col in required_columns:
        if col not in customer_df.columns:
            raise ValueError(f"DataFrame中缺少必要列：{col}，无法进行统计计算")

    filtered_data = customer_df[
        (customer_df["启用状态"] == "已启用") & (customer_df["冻结状态"] == "未冻结")
    ].copy()  # 复制数据避免修改原数据

    # ---------------------- 第二步：数据预处理（统一创建时间格式，过滤无效数据） ----------------------
    filtered_data["创建时间"] = pd.to_datetime(filtered_data["创建时间"], errors="coerce")
    filtered_data = filtered_data.dropna(subset=["创建时间"])

    # ---------------------- 第三步：计算核心指标1 - 客商总数（去重） ----------------------
    current_date = pd.Timestamp.now()
    unique_customer_count = filtered_data["客户名称"].nunique()
    current_total_customers = unique_customer_count

    # ---------------------- 第四步：客商总数的环比（当前总数 vs 上周同期总数） ----------------------
    # 定义时间范围：环比应该是"截至当前日期的总数" vs "截至7天前的总数"
    last_week_date = current_date - relativedelta(days=7)

    # 统计7天前的客商总数
    last_week_total_customers = filtered_data[filtered_data["创建时间"] <= last_week_date]["客户名称"].nunique()

    # 计算环比（避免除零错误）
    if last_week_total_customers == 0:
        total_week_on_week = float("inf") if current_total_customers > 0 else 0.0
    else:
        total_week_on_week = (current_total_customers - last_week_total_customers) / last_week_total_customers * 100

    # ---------------------- 第五步：客商总数的同比（当前总数 vs 上年同期总数） ----------------------
    # 定义时间范围（处理闰年2月29日的情况）
    try:
        last_year_same_date = pd.Timestamp(year=current_date.year - 1, month=current_date.month, day=current_date.day)
    except ValueError:
        # 如果去年没有这一天（如2月29日），使用2月28日
        last_year_same_date = pd.Timestamp(year=current_date.year - 1, month=current_date.month, day=28)

    # 统计上年同期总数
    last_year_total_customers = filtered_data[filtered_data["创建时间"] <= last_year_same_date]["客户名称"].nunique()

    # 计算同比（避免除零错误）
    if last_year_total_customers == 0:
        total_year_on_year = float("inf") if current_total_customers > 0 else 0.0
    else:
        total_year_on_year = (current_total_customers - last_year_total_customers) / last_year_total_customers * 100

    # ---------------------- 第六步：核心指标2 - 本年累计新增客商 ----------------------
    # 定义时间范围
    this_year_start = pd.Timestamp(year=current_date.year, month=1, day=1)
    this_year_end = current_date

    # 统计本年累计新增
    current_year_new_customers = filtered_data[
        (filtered_data["创建时间"] >= this_year_start) & (filtered_data["创建时间"] <= this_year_end)
    ]["客户名称"].nunique()

    # ---------------------- 第七步：本年累计新增客商的同比 ----------------------
    # 定义时间范围
    last_year_start = pd.Timestamp(year=current_date.year - 1, month=1, day=1)
    last_year_same_period_end = last_year_same_date

    # 统计上年同期累计新增
    last_year_accum_new_customers = filtered_data[
        (filtered_data["创建时间"] >= last_year_start) & (filtered_data["创建时间"] <= last_year_same_period_end)
    ]["客户名称"].nunique()

    # 计算同比（避免除零错误）
    if last_year_accum_new_customers == 0:
        year_accum_year_on_year = float("inf") if current_year_new_customers > 0 else 0.0
    else:
        year_accum_year_on_year = (
            (current_year_new_customers - last_year_accum_new_customers) / last_year_accum_new_customers * 100
        )

    # ---------------------- 第八步：核心指标3 - 本周新增客户环同比 ----------------------
    # 定义"本周"：过去7天（包含今天）
    current_week_end = current_date
    current_week_start = current_week_end - relativedelta(days=6)  # 包含今天共7天

    # 定义"上周"：过去8-14天
    last_week_end = current_week_start - relativedelta(days=1)
    last_week_start = last_week_end - relativedelta(days=6)

    # 统计本周新增
    current_week_new = filtered_data[
        (filtered_data["创建时间"] >= current_week_start) & (filtered_data["创建时间"] <= current_week_end)
    ]["客户名称"].nunique()

    # 统计上周新增
    last_week_new = filtered_data[
        (filtered_data["创建时间"] >= last_week_start) & (filtered_data["创建时间"] <= last_week_end)
    ]["客户名称"].nunique()

    # 计算本周新增环比
    if last_week_new == 0:
        week_new_week_on_week = float("inf") if current_week_new > 0 else 0.0
    else:
        week_new_week_on_week = (current_week_new - last_week_new) / last_week_new * 100

    # 统计上年同期本周新增（使用相同的7天逻辑）
    last_year_this_week_end = last_year_same_date
    last_year_this_week_start = last_year_this_week_end - relativedelta(days=6)
    last_year_same_week_new = filtered_data[
        (filtered_data["创建时间"] >= last_year_this_week_start)
        & (filtered_data["创建时间"] <= last_year_this_week_end)
    ]["客户名称"].nunique()

    # 计算本周新增同比
    if last_year_same_week_new == 0:
        week_new_year_on_year = float("inf") if current_week_new > 0 else 0.0
    else:
        week_new_year_on_year = (current_week_new - last_year_same_week_new) / last_year_same_week_new * 100

    # ---------------------- 构建返回结果 ----------------------
    customer_stats_result = {
        "当前客商总数": current_total_customers,
        "客商总数环比增长率(%)": round(total_week_on_week, 2),
        "客商总数同比增长率(%)": round(total_year_on_year, 2),
        "本年累计新增客商": current_year_new_customers,
        "本年累计新增同比增长率(%)": round(year_accum_year_on_year, 2),
        "本周新增客商环比增长率(%)": round(week_new_week_on_week, 2),
        "本周新增客商同比增长率(%)": round(week_new_year_on_year, 2),
    }

    return customer_stats_result


# --------------------------------------------------------------------------------------------------------------------------------------------------------
"""库存数据计算"""

# 1. 字段映射
FIELD_MAP = {
    "customer": "客户名称",
    "origin": "产地",
    "factory_no": "厂号",
    "production_date": "生产日期",
    "total_foreign_value": "总货值（外币）",
    "item_foreign_value": "该品外币货值",
    "total_rmb_value": "人民币总货值（不含增值税）",
    "item_stock_value_excl_tax": "该品类在库货值（不含增值税）",
    "item_stock_value_incl_tax": "该品类在库货值（含增值税）",
    "order_no": "订单号",
    "bill_no": "提单号",
    "box_no": "箱号",
    "product_name": "品名",
    "remarks": "备注",
    "inbound_quantity": "入库件数",
    "inbound_weight": "入库重量（吨）",
    "arrival_date": "靠港日期",
    "port": "港口",
    "warehouse": "仓库",
    "inbound_date": "入库日期",
    "outbound_date": "出库日期",
    "outbound_quantity": "出库件数",
    "outbound_weight": "出库重量（吨）",
    "stock_quantity": "在库件数",
    "unit_weight": "单件重量",
    "billing_unit_weight": "水产计费单件重量",
    "billing_weight": "计费重量（吨）",
    "category": "品类",
    "balance_810": "810尾款",
    "billing_category": "计费品类",
    "type_of_Business": "业务类型",
    "container_vat": "该柜增值税",
    "container_deposit": "该柜定金",
    "item_stock_deposit": "该品在库定金",
}

# 2. 新增：字段对应关系配置（入库/出库字段与统计目标字段的映射）
FIELD_CORRESPONDENCE = {
    "quantity": {  # 统计件数（原默认字段）
        "inbound": "inbound_quantity",
        "outbound": "outbound_quantity",
    },
    "total_rmb_value": {  # 统计人民币总货值（不含增值税）
        "inbound": "total_rmb_value",
        "outbound": "total_rmb_value",  # 若出库有单独货值字段，可修改为对应字段
    },
    "weight": {  # 统计重量
        "inbound": "inbound_weight",
        "outbound": "outbound_weight",
    },
}


def load_and_preprocess_data(filepath):
    """加载数据并重命名列"""
    df = pd.read_excel(filepath)
    df.rename(columns={v: k for k, v in FIELD_MAP.items()}, inplace=True)
    return df.drop(columns=["记录ID"], errors="ignore").copy()


def create_inbound_df(df, target_field):
    """
    创建入库表（箱号唯一）
    参数:
        df: 预处理后的原始数据
        target_field: 目标统计字段（如'quantity'、'total_rmb_value'）
    """
    # 验证目标字段是否在配置中
    if target_field not in FIELD_CORRESPONDENCE:
        raise ValueError(f"目标字段{target_field}未配置，请在FIELD_CORRESPONDENCE中添加对应映射关系")

    exclude_cols = {"outbound_quantity", "outbound_weight", "outbound_date", "billing_weight"}
    inbound_cols = [col for col in df.columns if col not in exclude_cols]

    # 通用化：根据目标字段获取对应的入库字段并更名
    inbound_target_col = FIELD_CORRESPONDENCE[target_field]["inbound"]
    if inbound_target_col not in df.columns:
        raise ValueError(f"数据中缺少入库目标字段：{inbound_target_col}")

    inbound_df = df[inbound_cols].rename(
        columns={
            inbound_target_col: target_field,  # 统一更名为目标统计字段
            "inbound_date": "operation_date",
        }
    )

    inbound_df["type"] = "入库"
    return inbound_df.drop_duplicates(subset=["box_no"], keep="first")


def create_outbound_df(df, target_field):
    """
    创建出库表（保留重复记录）
    参数:
        df: 预处理后的原始数据
        target_field: 目标统计字段（如'quantity'、'total_rmb_value'）
    """
    # 验证目标字段是否在配置中
    if target_field not in FIELD_CORRESPONDENCE:
        raise ValueError(f"目标字段{target_field}未配置，请在FIELD_CORRESPONDENCE中添加对应映射关系")

    exclude_cols = {"inbound_quantity", "inbound_weight", "inbound_date"}
    outbound_cols = [col for col in df.columns if col not in exclude_cols]

    # 通用化：根据目标字段获取对应的出库字段并更名
    outbound_target_col = FIELD_CORRESPONDENCE[target_field]["outbound"]
    if outbound_target_col not in df.columns:
        raise ValueError(f"数据中缺少出库目标字段：{outbound_target_col}")

    outbound_df = df[outbound_cols].rename(
        columns={
            outbound_target_col: target_field,  # 统一更名为目标统计字段
            "outbound_date": "operation_date",
        }
    )

    outbound_df["type"] = "出库"
    return outbound_df


def combine_inventory_data(df, target_field):
    """
    合并入库出库数据（通用化版本）
    参数:
        df: 预处理后的原始数据
        target_field: 目标统计字段（如'quantity'、'total_rmb_value'）
    """
    inbound_df = create_inbound_df(df, target_field)
    outbound_df = create_outbound_df(df, target_field)
    return pd.concat([inbound_df, outbound_df], ignore_index=True)


def get_inventory_summary(combined_df, target_field, start_date=None, end_date=None, initial_inventory=0):
    """
    通用化：计算每日库存/货值汇总（支持切换统计字段）

    参数:
        combined_df: 预处理后的入库/出库合并流水表
        target_field: 目标统计字段（如'quantity'、'total_rmb_value'）
        start_date: 起始日期 'YYYY-MM-DD'
        end_date: 结束日期 'YYYY-MM-DD'
        initial_inventory: 初始库存/初始货值，默认 0
    """
    # 验证目标字段是否存在于合并数据中
    if target_field not in combined_df.columns:
        raise ValueError(f"合并数据中缺少目标统计字段：{target_field}")

    df = combined_df.copy()
    df["operation_date"] = pd.to_datetime(df["operation_date"], errors="coerce")
    df = df.sort_values("operation_date").reset_index(drop=True)

    # 通用化：按目标字段进行分组求和（替换原固定的'quantity'）
    daily_stats = df.groupby(["operation_date", "type"])[target_field].sum().unstack(fill_value=0)

    # 添加计算列（字段名称适配通用化，保持可读性）
    daily_stats["daily_inbound_total"] = daily_stats.get("入库", 0)
    daily_stats["daily_outbound_total"] = daily_stats.get("出库", 0)
    daily_stats["daily_net_inventory"] = daily_stats["daily_inbound_total"] - daily_stats["daily_outbound_total"]
    daily_stats["cumulative_net_inventory_full"] = daily_stats["daily_net_inventory"].cumsum()
    daily_stats["actual_net_inventory"] = initial_inventory + daily_stats["cumulative_net_inventory_full"]

    # 筛选日期范围
    result_df = daily_stats.reset_index()

    if start_date:
        result_df = result_df[result_df["operation_date"] >= pd.to_datetime(start_date)]
    if end_date:
        result_df = result_df[result_df["operation_date"] <= pd.to_datetime(end_date)]

    if result_df.empty:
        # 返回空表，列名适配通用化
        return pd.DataFrame(
            columns=[
                "operation_date",
                "daily_inbound_total",
                "daily_outbound_total",
                "daily_net_inventory",
                "cumulative_net_inventory",
                "actual_net_inventory",
            ]
        )

    # 计算区间累计值
    result_df["cumulative_net_inventory"] = result_df["daily_net_inventory"].cumsum()
    result_df["operation_date"] = result_df["operation_date"].dt.strftime("%Y-%m-%d")

    # 选择并返回最终列
    final_columns = [
        "operation_date",
        "daily_inbound_total",
        "daily_outbound_total",
        "daily_net_inventory",
        "cumulative_net_inventory",
        "actual_net_inventory",
    ]

    return result_df[final_columns].reset_index(drop=True)


"""库存数量TOP N"""


def get_customer_daily_inventory_detail(df_original, target_field, start_date, end_date, initial_inventory=0):
    """
    核心修改：按客户归集，生成指定日期区间内每日完整明细（包含要求的6列核心字段）
    关键调整：actual_net_inventory = 筛选日期前（<start_date）客户净值累加 + 区间内累计净库存 + 初始库存
    参数:
        df_original: 预处理后的原始数据
        target_field: 目标统计字段（quantity=库存量、total_rmb_value=库存金额、weight=库存吨数）
        start_date: 起始日期 'YYYY-MM-DD'
        end_date: 结束日期 'YYYY-MM-DD'
        initial_inventory: 客户初始库存/货值（额外基础值，默认 0）
    返回:
        按客户+日期归集的完整明细DataFrame
    """
    # 1. 数据预处理与合并入库出库数据
    combined_df = combine_inventory_data(df_original, target_field)
    df = combined_df.copy()
    df["operation_date"] = pd.to_datetime(df["operation_date"], errors="coerce")

    # 2. 新增：计算筛选日期前（< start_date）的客户出入库净值（核心新增逻辑）
    pre_start_mask = df["operation_date"] < pd.to_datetime(start_date)
    df_pre_start = df[pre_start_mask].copy()

    # 2.1 计算每个客户在start_date前的总净值（入库-出库）
    if not df_pre_start.empty:
        pre_start_customer_stats = df_pre_start.groupby(["customer", "type"])[target_field].sum().unstack(fill_value=0)
        pre_start_customer_stats["pre_start_net_value"] = pre_start_customer_stats.get(
            "入库", 0
        ) - pre_start_customer_stats.get("出库", 0)
        # 转为DataFrame，方便后续合并
        pre_start_net = pre_start_customer_stats[["pre_start_net_value"]].reset_index()
    else:
        # 无日期前数据时，所有客户日期前净值为0
        pre_start_net = pd.DataFrame({"customer": df["customer"].unique(), "pre_start_net_value": 0})

    # 3. 筛选指定日期区间内的数据（start_date ~ end_date）
    date_mask = (df["operation_date"] >= pd.to_datetime(start_date)) & (
        df["operation_date"] <= pd.to_datetime(end_date)
    )
    df_filtered = df[date_mask].copy()

    if df_filtered.empty:
        # 无数据时返回结构完整的空表
        return pd.DataFrame(
            columns=[
                "客户名称",
                "operation_date",
                "daily_inbound_total",
                "daily_outbound_total",
                "daily_net_inventory",
                "cumulative_net_inventory",
                "actual_net_inventory",
            ]
        )

    # 4. 按「客户+操作日期+操作类型」分组求和
    customer_daily_stats = (
        df_filtered.groupby(["customer", "operation_date", "type"])[target_field].sum().unstack(fill_value=0)
    )

    # 5. 计算每日核心指标
    customer_daily_stats["daily_inbound_total"] = customer_daily_stats.get("入库", 0)
    customer_daily_stats["daily_outbound_total"] = customer_daily_stats.get("出库", 0)
    customer_daily_stats["daily_net_inventory"] = (
        customer_daily_stats["daily_inbound_total"] - customer_daily_stats["daily_outbound_total"]
    )

    # 6. 重置索引并排序
    customer_daily_detail = customer_daily_stats.reset_index()
    customer_daily_detail = customer_daily_detail.sort_values(["customer", "operation_date"])

    # 7. 计算区间内客户累计净库存
    customer_daily_detail["cumulative_net_inventory"] = customer_daily_detail.groupby("customer")[
        "daily_net_inventory"
    ].cumsum()

    # 8. 新增：合并日期前客户净值，计算最终actual_net_inventory（核心调整逻辑）
    # 8.1 合并日期前净值数据
    customer_daily_detail = pd.merge(
        customer_daily_detail,
        pre_start_net,
        on="customer",
        how="left",
    ).fillna(0)

    # 8.2 填充无日期前数据的客户净值为0
    customer_daily_detail["pre_start_net_value"] = customer_daily_detail["pre_start_net_value"].fillna(0)

    # 8.3 计算实际库存：初始库存 + 日期前净值 + 区间内累计净库存
    customer_daily_detail["actual_net_inventory"] = (
        initial_inventory
        + customer_daily_detail["pre_start_net_value"]
        + customer_daily_detail["cumulative_net_inventory"]
    )

    # 9. 格式整理与优化
    customer_daily_detail.rename(columns={"customer": "客户名称"}, inplace=True)
    customer_daily_detail["operation_date"] = customer_daily_detail["operation_date"].dt.strftime("%Y-%m-%d")

    # 10. 筛选最终列（保留需求字段，剔除中间计算列）
    final_columns = [
        "客户名称",
        "operation_date",
        "daily_inbound_total",
        "daily_outbound_total",
        "daily_net_inventory",
        "cumulative_net_inventory",
        "actual_net_inventory",
    ]

    return customer_daily_detail[final_columns].reset_index(drop=True)
