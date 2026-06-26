# market_insight 包 —— 统一公共出口
# 子模块依赖顺序：constants → config → excel_parser/stats → models → result_builder → history_table
# noqa: F401,F403

from .available_columns import get_col_key_to_field_map, get_feature_column_schema  # noqa: F401
from .config import (  # noqa: F401
    delete_market_insight_forecast_version,
    ensure_config_file,
    get_market_insight_config,
    get_market_insight_excel_path,
    get_market_insight_runtime_config,
    get_market_insight_source_config,
    load_forecast_versions,
    save_forecast_versions,
    save_market_insight_forecast_version,
    set_market_insight_runtime_config,
    set_market_insight_source_config,
)
from .constants import (  # noqa: F401
    BACKTEST_HORIZON,
    CONFIG_FILE,
    COUNTRY_LABELS,
    COUNTRY_ORDER,
    DEFAULT_EXCEL_PATH,
    FORECAST_VERSION_FILE,
    MARKET_INSIGHT_DB_FILE,
    MIN_TRAIN_SIZE,
    MODEL_META,
    MODEL_NAME_MAP,
    ROLLING_MEAN_WINDOW,
    ModelResult,
    SeriesDiagnostics,
    _json_safe,
)
from .excel_parser import (  # noqa: F401
    build_dataset,
    get_unused_excel_columns,
    get_used_excel_columns,
    pick_columns,
    prepare_monthly_dataset,
    rank_unused_columns,
    read_ifind_raw,
    summarize_data_quality,
)
from .history_table import (  # noqa: F401
    CALIBER_KEYWORDS,
    METRIC_KEYWORDS,
    SOURCE_TABLES,
    _parse_customs_field,
    _parse_history_field_name,
    _parse_huiyi_field,
    _parse_mofcom_field,
    _read_history_table_from_sqlite,
    analyze_excel_structure,
    get_market_insight_history_table,
    get_market_insight_source_config_public,
    sync_market_insight_excel_to_sqlite,
)
from .models import (  # noqa: F401
    build_model_recommendations,
    choose_candidate_models,
    choose_total_model,
    iterative_forecast,
)
from .registry import BaseInsightModel, InsightRegistry, insight_registry, register_insight_model  # noqa: F401
from .result_builder import (  # noqa: F401
    allocate_country_forecast,
    build_backtest_table,
    build_bias_review_preview,
    build_country_line_rows,
    build_default_backcast_targets,
    build_dynamic_field_payload,
    build_forecast_breakdown_rows,
    build_forecast_interval,
    build_forecast_scenarios,
    build_forecast_timeline,
    build_forecast_version,
    build_history_table,
    build_research_summary_text,
    build_saved_version_list,
    build_selected_model_interpretation,
    build_total_line_rows,
    calc_confidence_level,
    calc_country_shares,
    calculate_market_insight,
    infer_dynamic_field_group,
    run_backcast_for_target,
    seasonal_decompose_series,
)
from .stats import (  # noqa: F401
    calc_mae,
    calc_mape,
    calc_mbe,
    calc_peak_deviation,
    calc_rmse,
    calc_series_diagnostics,
    ljung_box_test,
    regression_diagnostics,
)
from .training_feature_plan import build_preset_training_dataset, get_training_feature_plan  # noqa: F401
from .country_forecast import BottomUpResult, CountryForecastResult, run_bottom_up_forecast  # noqa: F401
from .mooket_feature_bridge import load_bottom_up_features, get_bottom_up_feature_columns  # noqa: F401
