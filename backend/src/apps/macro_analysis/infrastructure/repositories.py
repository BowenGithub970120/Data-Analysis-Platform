"""宏观分析数据访问层
支持两种 Excel 格式:
  1. iFinD 同花顺导出格式: 前4行为元数据(指标名称/频率/单位), 第5行起为数据, 混合日度/月度
  2. 标准格式: 日期索引在第一列, 直接为月度数据
"""

from __future__ import annotations

import io
import logging
from pathlib import Path

import pandas as pd

from ..domain.interfaces import IMacroSourceRepository

logger = logging.getLogger(__name__)

# 上传文件持久化路径
_UPLOAD_DIR = Path(__file__).resolve().parents[5] / "data"
_UPLOAD_FILE = "uploaded_macro_source.xlsx"

# ═══════════════════════════════════════════════════════════════════════════════
# iFinD 列名 → 模型内部列名 映射表
# ═══════════════════════════════════════════════════════════════════════════════

IFIND_COLUMN_MAP = {
    # CPI 系列（含 iFinD 列名变体）
    "CPI:环比": "cpi_ring",
    "CPI:食品:环比": "food_ring",
    "CPI:环比:食品": "food_ring",  # iFinD 变体
    "CPI:非食品:环比": "non_food_ring",
    "CPI:环比:非食品": "non_food_ring",  # iFinD 变体
    # 权重（可选列）
    "CPI:权重:食品": "food_weight",
    "CPI:权重:食品:畜肉类:猪肉": "pork_weight",
    "CPI:权重:食品:猪肉": "pork_weight",  # iFinD 变体（省略"畜肉类"层级）
    # 食品相关
    "平均批发价:28种重点监测蔬菜": "veg",
    "平均批发价:猪肉": "pork",
    "市场价:猪肉:全国": "pork",  # iFinD 变体
    "全国:能繁母猪存栏": "sow",
    "猪粮比价": "pig_grain",
    "22个省市:猪粮比价": "pig_grain",  # iFinD 变体（含前缀）
    "22个省市:平均价:仔猪": "pig_grain",  # iFinD 变体（仔猪价作猪粮比代理）
    # 宏观价格
    "RJ/CRB商品价格指数": "crb",
    "CRB现货指数:综合": "crb",  # iFinD 变体
    "期货结算价(连续):布伦特原油:NYMEX": "crude",
    "期货结算价(连续):WTI原油": "crude",  # iFinD 变体（WTI vs 布伦特）
    # PMI
    "制造业PMI": "pmi",
    # PPI
    "PPI:生活资料:当月同比": "ppi_consumer",
    # 货币政策
    "M1:同比": "m1",
    # 国债
    "中债国债到期收益率:10年": "bond10y",
    # 天气
    "南方涛动指数": "soi",
    # 能源
    "期货结算价(连续):焦煤": "coal",
    "期货结算价:焦煤指数": "coal",
    # 农业生产资料
    "农业生产资料价格指数": "agri_input",
    # 子项 CPI（食品子项建模用）
    "CPI:食品烟酒:食用油:环比": "food_oil_ring",
    "CPI:食品烟酒:畜肉类:环比": "food_meat_ring",
    "CPI:食品烟酒:蛋:环比": "food_egg_ring",
    "CPI:食品烟酒:蛋类:环比": "food_egg_ring",  # iFinD 变体
    "CPI:食品烟酒:畜肉类:猪肉:环比": "food_pork_ring",  # 猪肉子项（方案A用）
    "CPI:食品烟酒:鲜菜:环比": "food_veg_ring",
    "CPI:食品烟酒:鲜果:环比": "food_fruit_ring",
    "CPI:食品烟酒:水产品:环比": "food_aquatic_ring",
    # 子项权重（方案A sub_synthesis 模式用，占食品权重的比例）
    "CPI:权重:食品:畜肉类": "meat_weight",
    "CPI:权重:食品:蛋类": "egg_weight",
    "CPI:权重:食品:水产品": "aquatic_weight",
    "CPI:权重:食品:鲜菜": "vegetable_weight",
    "CPI:权重:食品:鲜果": "fruit_weight",
    # 子项外生变量（市场价格）
    "36个城市平均零售价:桶装花生油": "peanut_oil",
    "平均批发价:鸡蛋": "egg_wholesale",
    "平均批发价:牛肉": "beef_wholesale",
    "平均批发价:4种水产品": "aquatic4",
    "平均批发价:6种重点监测水果": "fruit6",
    # ── 新增食品子项（Holt-Winters 改造） ──
    "CPI:食品烟酒:粮食:环比": "food_grain_ring",
    "CPI:食品烟酒:奶类:环比": "food_dairy_ring",
    "CPI:食品烟酒:烟酒:环比": "food_tobacco_ring",
}

# 聚合规则: 不同列的月度聚合方式
AGGREGATION_RULES = {
    "cpi_ring": "last",
    "food_ring": "last",
    "non_food_ring": "last",
    "food_weight": "last",
    "pork_weight": "last",
    "veg": "mean",
    "pork": "last",
    "sow": "last",
    "crb": "mean",
    "crude": "mean",
    "pmi": "last",
    # 新增
    "ppi_consumer": "last",  # PPI生活资料 → 月度值
    "m1": "last",  # M1 → 月度值
    "bond10y": "last",  # 国债收益率 → 月度值
    "soi": "last",  # SOI → 月度值
    "coal": "mean",  # 焦煤 → 月度均值
    "pig_grain": "last",  # 猪粮比 → 月度值
    "agri_input": "last",  # 农业生产资料 → 月度值
    # 食品子项权重（方案A 用）
    "meat_weight": "last",
    "egg_weight": "last",
    "aquatic_weight": "last",
    "vegetable_weight": "last",
    "fruit_weight": "last",
    "oil_weight": "last",
    # 食品子项 CPI（方案A/B 用）
    "food_oil_ring": "last",
    "food_meat_ring": "last",
    "food_egg_ring": "last",
    "food_pork_ring": "last",
    "food_veg_ring": "last",
    "food_fruit_ring": "last",
    "food_aquatic_ring": "last",
    # 新增食品子项（Holt-Winters 改造）
    "food_grain_ring": "last",
    "food_dairy_ring": "last",
    "food_tobacco_ring": "last",
    # 食品子项外生变量（方案B 用）
    "peanut_oil": "last",
    "egg_wholesale": "last",
    "beef_wholesale": "last",
    "veg28": "mean",
    "fruit6": "mean",
    "aquatic4": "mean",
}

# ═══════════════════════════════════════════════════════════════════════════════
# 核心数据列名（模型内部使用）
# ═══════════════════════════════════════════════════════════════════════════════

REQUIRED_COLUMNS = ["cpi_ring", "food_ring", "non_food_ring", "veg", "pork", "sow", "crb", "crude", "pmi"]

# 可选列（上传时允许存在，不会被丢弃）
OPTIONAL_COLUMNS = [
    "food_weight",
    "pork_weight",
    # 食品子项权重（方案A sub_synthesis 模式用）
    "meat_weight",
    "egg_weight",
    "aquatic_weight",
    "vegetable_weight",
    "fruit_weight",
    "oil_weight",  # 食用油权重（Excel 可能不提供）
    "ppi_consumer",
    "m1",
    "bond10y",
    "soi",
    "coal",
    "pig_grain",
    "agri_input",
    # 食品子项 CPI（方案A/B 预测用）
    "food_oil_ring",
    "food_meat_ring",
    "food_egg_ring",
    "food_pork_ring",  # 猪肉子项环比（方案A sub_synthesis 用）
    "food_veg_ring",
    "food_fruit_ring",
    "food_aquatic_ring",
    # 食品子项外生变量
    "peanut_oil",
    "egg_wholesale",
    "beef_wholesale",
    "veg28",
    "fruit6",
    "aquatic4",
    # 新增食品子项（Holt-Winters 改造）
    "food_grain_ring",
    "food_dairy_ring",
    "food_tobacco_ring",
    "grain_weight",
    "dairy_weight",
    "tobacco_weight",
]


class MacroSourceRepository(IMacroSourceRepository):
    """数据源仓库：支持 iFinD 导出文件 & 标准格式 Excel，自动月度聚合"""

    def __init__(self):
        self._uploaded_df: pd.DataFrame | None = None
        self._uploaded_filename: str | None = None
        self._conversion_info: dict | None = None

    # ── 入口方法 ─────────────────────────────────────────────────────────────

    def load_excel(self, file_path: str | Path) -> pd.DataFrame:
        """从文件路径加载 Excel"""
        with open(file_path, "rb") as f:
            content = f.read()
        return self.load_excel_from_bytes(content, str(file_path))

    def load_excel_from_bytes(self, content: bytes, filename: str) -> pd.DataFrame:
        """
        从字节流加载 Excel 数据。
        自动识别:
          - iFinD 同花顺导出格式: 前4行为元数据(指标名称/频率/单位/说明), 第5行起为数据
          - 标准格式: 第一行为列名, 首列为日期
        """
        raw = pd.read_excel(io.BytesIO(content), header=None)
        df = self._parse_and_clean(raw)
        self._uploaded_df = df
        self._uploaded_filename = filename
        logger.info("数据加载完成: %s, 月度数据形状: %s", filename, df.shape)
        if self._conversion_info:
            logger.info("转换详情: %s", self._conversion_info)
        return df

    # ── 格式识别与解析 ────────────────────────────────────────────────────────

    def _parse_and_clean(self, raw: pd.DataFrame) -> pd.DataFrame:
        """核心解析逻辑：识别格式 → 提取数据 → 标准化列名 → 月度聚合"""
        if raw.empty:
            return raw

        format_type = self._detect_format(raw)
        logger.info("检测到 Excel 格式: %s", format_type)

        if format_type == "ifind":
            df = self._parse_ifind(raw)
        else:
            df = self._parse_standard(raw)

        # 确保索引为日期
        df = self._ensure_datetime_index(df)
        if df.empty:
            raise ValueError(
                "Excel 解析后无有效数据。请确认: 1) 日期列格式正确 (YYYY-MM-DD) "
                "2) 至少有一行数据 3) 模板第1行注释行已删除或保留均可"
            )

        # 统一转为月度数据（根据每列聚合规则）
        df_monthly = self._resample_to_monthly(df)

        # 校验：解析后必须包含至少一个必选列，否则报清晰错误给前端
        matched_required = [c for c in REQUIRED_COLUMNS if c in df_monthly.columns]
        if not matched_required:
            available = list(df_monthly.columns) if not df_monthly.empty else []
            detected_format = "iFinD" if format_type == "ifind" else "标准格式"
            raise ValueError(
                f"Excel 解析失败：检测为{detected_format}，但未找到任何必选列（{', '.join(REQUIRED_COLUMNS[:5])}...）。"
                f"当前列名: {available[:10] if available else '(无列)'}。"
                f"请确认: 1) 已删除模板第1行的'提示'注释行 2) 列名与模板一致 3) 不是 iFinD 特殊格式"
            )

        self._conversion_info = {
            "source_format": format_type,
            "original_rows": len(df),
            "monthly_rows": len(df_monthly),
            "columns": list(df_monthly.columns),
        }
        return df_monthly

    @staticmethod
    def _detect_format(raw: pd.DataFrame) -> str:
        """
        根据内容判断文件格式。

        策略（防误判）：
          1. 先检查是否为标准模板（英文列名 cpi_ring / food_ring）→ 直接返回 standard
          2. 再检查 iFinD 特征（前2行含中文指标名）→ 返回 ifind
          3. 兜底返回 standard

        原因：模板表头行含 "cpi_ring"，其子串 "CPI" 会被 iFinD 关键词误命中，
        导致 _parse_ifind 处理标准模板时抛 "arg must be a list, tuple..."。
        """
        if raw.shape[0] < 5:
            return "standard"

        # 步骤1: 检测模板注释行（含"提示"），跳过注释找到真实表头
        header_row_idx = 0
        for i in range(min(3, len(raw))):
            first_cell = str(raw.iloc[i, 0]).strip() if pd.notna(raw.iloc[i, 0]) else ""
            if first_cell and "提示" in first_cell:
                header_row_idx = i + 1
                break

        # 提取真实表头行文本（小写）
        header_text = (
            " ".join(
                [
                    str(raw.iloc[header_row_idx, c]).strip().lower() if pd.notna(raw.iloc[header_row_idx, c]) else ""
                    for c in range(raw.shape[1])
                ]
            )
            if header_row_idx < len(raw)
            else ""
        )

        # 步骤2: 标准模板特征 — 英文列名（cpi_ring / food_ring 等），优先判定
        standard_indicators = ["cpi_ring", "food_ring", "non_food_ring"]
        if any(indicator in header_text for indicator in standard_indicators):
            return "standard"

        # 步骤3: iFinD 特征词检测（仅在不匹配标准模板时运行）
        row1 = [str(x).strip() if pd.notna(x) else "" for x in raw.iloc[0].tolist()]
        row2 = [str(x).strip() if pd.notna(x) else "" for x in raw.iloc[1].tolist()]

        ifind_keywords = ["CPI", "PMI", "猪肉", "蔬菜", "能繁母猪", "CRB", "布伦特", "批发价格指数"]
        cell_text = " ".join(row1 + row2)
        for kw in ifind_keywords:
            if kw in cell_text:
                return "ifind"
        return "standard"

    def _parse_ifind(self, raw: pd.DataFrame) -> pd.DataFrame:
        """
        解析 iFinD 同花顺导出格式。
        自适应查找列名行：
          - 搜索前5行中包含"CPI"、"PMI"等关键词的行作为列名行
          - 前一行为描述行，后一行通常为频率/单位
          - 数据从频率/单位行之后开始
        """
        ifind_keywords = [
            "CPI",
            "PMI",
            "猪肉",
            "蔬菜",
            "能繁母猪",
            "CRB",
            "布伦特",
            "批发价格指数",
            "期货结算价",
            "市场价",
        ]

        # 找到列名行（包含最多关键词的行）
        name_row_idx = 0
        max_hits = 0
        for i in range(min(5, len(raw))):
            row_text = " ".join([str(x).strip() if pd.notna(x) else "" for x in raw.iloc[i].tolist()])
            hits = sum(1 for kw in ifind_keywords if kw in row_text)
            if hits > max_hits:
                max_hits = hits
                name_row_idx = i

        logger.info("iFinD 列名行: 第 %d 行 (%d 个关键词命中)", name_row_idx, max_hits)

        # 提取列名（去重：iFinD 导出可能有重复指标列，如"CPI:…牛肉:环比"出现两次）
        col_names = []
        seen = set()
        for val in raw.iloc[name_row_idx].tolist():
            name = str(val).strip() if pd.notna(val) else ""
            mapped = IFIND_COLUMN_MAP.get(name, name)
            if mapped in seen:
                mapped = f"{mapped}_dup"  # 避免 df[col] 返回 DataFrame 而非 Series
            seen.add(mapped)
            col_names.append(mapped)

        # 列名行之后的所有行：先跳过频率/单位等元数据行
        # 查找第一个日期行（包含 datetime 或其他可识别日期的行）
        data_start = name_row_idx + 1
        best_data_start = data_start + 2  # 跳过频率行+单位行（默认）
        idx_ts = pd.Timestamp("2000-01-01")  # 用于类型比较  # noqa: F841
        for i in range(data_start, min(data_start + 5, len(raw))):
            val = raw.iloc[i, 0]
            if pd.notna(val):
                try:
                    dt = pd.Timestamp(val)
                    if dt > pd.Timestamp("1980-01-01") and dt < pd.Timestamp("2100-01-01"):
                        best_data_start = i
                        break
                except Exception:  # 正常：频率/单位等元数据行不是日期，跳过
                    logger.exception("Unexpected error in repositories")

                    pass

        df = raw.iloc[best_data_start:].copy()
        df.columns = col_names

        # 第一列是日期，设为索引
        date_col = df.columns[0]
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
        df = df.dropna(subset=[date_col])
        df = df.set_index(date_col)
        df.index.name = "date"

        # 其他列转数值
        for col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        # 只保留我们关心的列（必选 + 可选，避免垃圾数据干扰）
        keep_cols = [c for c in REQUIRED_COLUMNS + OPTIONAL_COLUMNS if c in df.columns]
        df = df[keep_cols]

        df = df.sort_index()
        return df

    def _parse_standard(self, raw: pd.DataFrame) -> pd.DataFrame:
        """解析标准格式：第一行作为列名，第一列作为日期索引
        自动跳过模板注释行（如"提示：..."）"""
        df = raw.copy()

        # 查找真正的表头行：跳过顶部的注释行（模板第一行 "提示：..."）
        header_idx = 0
        for i in range(min(5, len(df))):
            first_cell = str(df.iloc[i, 0]).strip() if pd.notna(df.iloc[i, 0]) else ""
            # 模板注释行特征：包含中文提示词 且 不含数据列关键词
            if first_cell and "提示" in first_cell:
                header_idx = i + 1
                break

        # 如果前几行看起来都像数据行而不是表头（找包含日期/英文字段名的行）
        if header_idx == 0:
            for i in range(min(5, len(df))):
                first_cell = str(df.iloc[i, 0]).strip() if pd.notna(df.iloc[i, 0]) else ""
                if first_cell.lower() in ("date", "日期") or any(
                    kw in first_cell for kw in ("cpi", "food", "veg", "pork", "crb", "pmi")
                ):
                    header_idx = i
                    break

        new_header = df.iloc[header_idx].astype(str).tolist()
        df = df.iloc[header_idx + 1 :].reset_index(drop=True)
        df.columns = new_header

        # 第一列作为日期
        date_col = df.columns[0]
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
        df = df.dropna(subset=[date_col])
        df = df.set_index(date_col)
        df.index.name = "date"

        for col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        # 列名映射（也处理一下中文列名兼容）
        rename_map = {}
        for col in df.columns:
            if col in IFIND_COLUMN_MAP:
                rename_map[col] = IFIND_COLUMN_MAP[col]
        if rename_map:
            df = df.rename(columns=rename_map)

        df = df.sort_index()
        return df

    @staticmethod
    def _ensure_datetime_index(df: pd.DataFrame) -> pd.DataFrame:
        """确保 DataFrame 索引是 DatetimeIndex"""
        if not isinstance(df.index, pd.DatetimeIndex):
            try:
                df.index = pd.to_datetime(df.index)
            except Exception as _exc:
                logger.warning("索引无法转换为日期，返回空 DataFrame")
                return df.iloc[0:0]
        return df

    # ── 月度聚合（按列定制规则） ─────────────────────────────────────────────

    def _resample_to_monthly(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        按列定制规则聚合为月度:
          - 月度指标(cpi_ring, food_ring, non_food_ring, pork, sow, pmi): 取月末值(last)
          - 日度价格/指数(veg, crb, crude): 取月度均值(mean)
        """
        result_dict = {}

        for col in df.columns:
            rule = AGGREGATION_RULES.get(col, "mean")
            series = df[col].copy()

            if rule == "last":
                resampled = series.resample("M").last()
            elif rule == "mean":
                resampled = series.resample("M").mean()
            else:
                resampled = series.resample("M").mean()

            # 对数值保留2位小数（避免浮点误差）
            resampled = resampled.round(2)
            result_dict[col] = resampled

        result = pd.DataFrame(result_dict)
        result.index.name = "date"
        # 去除全行空值
        result = result.dropna(how="all")
        return result

    # ── 可用列查询 ─────────────────────────────────────────────────────────────

    def get_available_columns(self) -> list[dict]:
        if self._uploaded_df is None:
            return []
        columns = []
        for col in self._uploaded_df.columns:
            columns.append(
                {
                    "col_key": col,
                    "col_label": col,
                    "dtype": str(self._uploaded_df[col].dtype),
                }
            )
        return columns

    @property
    def dataframe(self) -> pd.DataFrame | None:
        return self._uploaded_df

    @property
    def filename(self) -> str | None:
        return self._uploaded_filename

    @property
    def conversion_info(self) -> dict | None:
        return self._conversion_info

    # ── 磁盘持久化 ────────────────────────────────────────────────────────

    @property
    def disk_path(self) -> Path:
        return _UPLOAD_DIR / _UPLOAD_FILE

    @property
    def has_disk_copy(self) -> bool:
        return self.disk_path.exists()

    def save_to_disk(self, content: bytes) -> Path:
        """将上传的原始字节保存到磁盘，供重启后自动加载"""
        _UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        self.disk_path.write_bytes(content)
        logger.info("数据源已持久化到磁盘: %s", self.disk_path)
        return self.disk_path

    def auto_load_from_disk(self) -> bool:
        """启动时检查磁盘缓存，若存在则自动加载"""
        if not self.has_disk_copy:
            return False
        try:
            self.load_excel(self.disk_path)
            logger.warning("已从磁盘恢复数据源: %s (%d 个月)", self._uploaded_filename, len(self._uploaded_df))
            return True
        except Exception as e:
            logger.error("从磁盘恢复数据源失败: %s", e)
            return False

    # ── 数据库持久化 ────────────────────────────────────────────────────────

    def save_to_db(self):
        """将当前 DataFrame 写入 SQLite（upsert 模式），作为主存储"""
        if self._uploaded_df is None or self._uploaded_df.empty:
            logger.warning("无数据可写入数据库")
            return

        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.macro_source import MacroSourceData

        # 防御：只取 ORM 模型实际存在的列，避免传入模型不认识的字段
        _orm_cols = {c.name for c in MacroSourceData.__table__.columns}

        df = self._uploaded_df.copy()
        # 过滤列：只保留 ORM 支持的列
        valid_cols = [c for c in df.columns if c in _orm_cols]
        skipped_cols = [c for c in df.columns if c not in _orm_cols]
        if skipped_cols:
            logger.warning("save_to_db 跳过 ORM 不支持的列: %s", skipped_cols)
        df = df[valid_cols]

        # 确保索引是日期字符串列表（用于按位置取值，避免 label-based indexing 问题）
        if isinstance(df.index, pd.DatetimeIndex):
            date_list = df.index.strftime("%Y-%m-%d").tolist()
        else:
            date_list = df.index.astype(str).tolist()

        with get_sync_session() as session:
            for i, (_, row) in enumerate(df.iterrows()):
                date_str = date_list[i]
                # 查找已有记录
                existing = session.query(MacroSourceData).filter_by(date=date_str).first()
                if existing:
                    # 更新
                    for col in df.columns:
                        val = row[col]
                        if pd.notna(val):
                            setattr(existing, col, float(val))
                else:
                    # 插入
                    kwargs = {"date": date_str}
                    for col in df.columns:
                        val = row[col]
                        if pd.notna(val):
                            kwargs[col] = float(val)
                    session.add(MacroSourceData(**kwargs))
            session.commit()

        logger.info("数据源已写入数据库: %d 行, %d 列", len(df), len(df.columns))

    def load_from_db(self) -> bool:
        """从 SQLite 加载数据源，成功返回 True"""
        from backend.src.db.engine import get_sync_session
        from backend.src.db.models.macro_source import MacroSourceData

        with get_sync_session() as session:
            rows = session.query(MacroSourceData).order_by(MacroSourceData.date).all()
            if not rows:
                logger.info("数据库中无宏观数据源记录")
                return False

            records = []
            for r in rows:
                record = {"date": r.date}
                for col in MacroSourceData.__table__.columns:
                    if col.name in ("id", "date"):
                        continue
                    record[col.name] = getattr(r, col.name, None)
                records.append(record)

        df = pd.DataFrame(records)
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date")
        df.index.name = "date"
        # 只保留非全空列
        df = df.dropna(axis=1, how="all")
        # 过滤无效旧行：同花顺函数会生成远早于有效数据的空行（如1876年起），
        # 这些行含大量 NaN，bfill 后变成假数据污染模型训练。
        # 用 non_food_ring 定位连续有效区间起点（它从1995年起连续，不受 cpi_ring 1876年孤立旧值干扰）
        for key_col in ("non_food_ring", "food_ring", "cpi_ring"):
            if key_col in df.columns:
                first_valid = df[key_col].first_valid_index()
                if first_valid is not None:
                    df = df.loc[first_valid:]
                    break

        self._uploaded_df = df
        self._uploaded_filename = "(数据库)"
        self._conversion_info = {
            "source_format": "database",
            "monthly_rows": len(df),
            "columns": list(df.columns),
        }
        logger.info("已从数据库加载数据源: %d 个月, %d 列", len(df), len(df.columns))
        return True
