# market_insight domain 层公共出口
# 仅导出 domain 层本身的模块
# noqa: F401,F403

from .config import (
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
from .constants import (
    CONFIG_FILE,
    COUNTRY_LABELS,
    COUNTRY_ORDER,
    DEFAULT_EXCEL_PATH,
    FORECAST_VERSION_FILE,
    MARKET_INSIGHT_DB_FILE,
    ModelResult,
    SeriesDiagnostics,
    _json_safe,
)
from .models import (
    build_model_recommendations,
    choose_candidate_models,
    choose_total_model,
    iterative_forecast,
)
from .registry import BaseInsightModel, InsightRegistry, insight_registry, register_insight_model
from .stats import (
    calc_mae,
    calc_mape,
    calc_mbe,
    calc_peak_deviation,
    calc_rmse,
    calc_series_diagnostics,
    ljung_box_test,
    regression_diagnostics,
)
