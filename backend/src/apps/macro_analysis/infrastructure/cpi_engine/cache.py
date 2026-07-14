"""模型缓存模块。

负责：缓存键计算、模型序列化/反序列化、外生变量缓存。
"""

import logging

logger = logging.getLogger(__name__)


import hashlib
import json
import pickle
from pathlib import Path

import pandas as pd


def compute_cache_key(
    data: pd.DataFrame,
    food_weight: pd.Series,
    food_exog: list,
    nonfood_exog: list,
    long_params: dict,
    train_window_months: int | None = None,
    food_sub_mode: str = "sub_synthesis",
) -> str:
    """基于数据+配置生成缓存指纹，变更任一即失效（含外生变量组合）。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据
    food_weight : pd.Series
        食品权重序列
    food_exog : list[str]
        食品模型外生变量列名
    nonfood_exog : list[str]
        非食品模型外生变量列名
    long_params : dict
        长期模型参数
    train_window_months : int or None
        训练窗口月数

    Returns
    -------
    str
        MD5 哈希字符串
    """
    payload = {
        "data_hash": hashlib.md5(pd.util.hash_pandas_object(data).values.tobytes()).hexdigest(),
        "food_weight": float(food_weight.mean()),
        "long_food_order": long_params["food"]["order"],
        "long_food_seasonal": long_params["food"]["seasonal_order"],
        "long_nonfood_order": long_params["nonfood"]["order"],
        "long_nonfood_seasonal": long_params["nonfood"]["seasonal_order"],
        "best_long_food_exog": food_exog,
        "best_long_nonfood_exog": nonfood_exog,
        "train_window_months": train_window_months,
        "food_sub_mode": food_sub_mode,
    }
    raw = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.md5(raw.encode()).hexdigest()


def save_model_cache(
    cache_dir: str,
    cache_key: str,
    model_food,
    model_nonfood,
    train_end_date=None,
):
    """将训练好的两个 SARIMAX 模型序列化到磁盘。

    Parameters
    ----------
    cache_dir : str
        缓存目录路径
    cache_key : str
        缓存键（MD5哈希）
    model_food : SARIMAXResultsWrapper
        食品CPI模型
    model_nonfood : SARIMAXResultsWrapper
        非食品CPI模型
    train_end_date : pd.Timestamp or None
        训练数据最后日期
    """
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)

    # 显式检查：staged 模式下 model_food 为 None，不应序列化
    if model_food is None:
        logger.warning("save_model_cache: model_food 为 None（可能为 staged 模式），跳过序列化")
        return

    with open(cache_path / f"{cache_key}_food.pkl", "wb") as f:
        pickle.dump(model_food, f)
    with open(cache_path / f"{cache_key}_nonfood.pkl", "wb") as f:
        pickle.dump(model_nonfood, f)
    # 保存元信息
    meta = {
        "cache_key": cache_key,
        "train_end_date": str(train_end_date.date()) if train_end_date else None,
        "food_nobs": model_food.nobs if model_food else 0,
        "nonfood_nobs": model_nonfood.nobs if model_nonfood else 0,
    }
    (cache_path / f"{cache_key}_meta.json").write_text(json.dumps(meta))
    logger.info("模型缓存已保存: %s / %s", cache_path, cache_key)


def load_model_cache(cache_dir: str, cache_key: str) -> tuple | None:
    """从磁盘加载已训练的模型。

    Parameters
    ----------
    cache_dir : str
        缓存目录路径
    cache_key : str
        缓存键

    Returns
    -------
    tuple or None
        (model_food, model_nonfood, train_end_date) 或 None 表示缓存未命中
    """
    cache_path = Path(cache_dir)
    food_file = cache_path / f"{cache_key}_food.pkl"
    nonfood_file = cache_path / f"{cache_key}_nonfood.pkl"
    meta_file = cache_path / f"{cache_key}_meta.json"

    if not (food_file.exists() and nonfood_file.exists() and meta_file.exists()):
        return None

    try:
        with open(food_file, "rb") as f:
            model_food = pickle.load(f)
        with open(nonfood_file, "rb") as f:
            model_nonfood = pickle.load(f)
        meta = json.loads(meta_file.read_text())
        train_end_date = pd.Timestamp(meta["train_end_date"]) if meta.get("train_end_date") else None
        logger.info("模型缓存命中: %s", cache_key)
        logger.info("  食品模型 nobs=%s, 非食品模型 nobs=%s", meta.get("food_nobs"), meta.get("nonfood_nobs"))
        return model_food, model_nonfood, train_end_date
    except Exception as e:
        logger.error("模型缓存加载失败: %s", e)
        return None


def clear_model_cache(cache_dir: str):
    """清空模型缓存目录下的所有文件（含外生变量缓存）。

    Parameters
    ----------
    cache_dir : str
        缓存目录路径
    """
    cache_path = Path(cache_dir)
    if not cache_path.exists():
        return
    for f in cache_path.glob("*.pkl"):
        f.unlink()
    for f in cache_path.glob("*_meta.json"):
        f.unlink()
    logger.info("模型缓存已清空: %s", cache_path)


def compute_exog_cache_key(
    data: pd.DataFrame,
    data_raw: pd.DataFrame,
    last_actual_date,
    steps: int,
    train_window_months: int | None = None,
) -> str:
    """基于数据哈希+预测起点+步数+训练窗口生成外生缓存键。

    Parameters
    ----------
    data : pd.DataFrame
        预处理后的数据
    data_raw : pd.DataFrame
        原始数据（未预处理），确保新数据上传后缓存自动失效
    last_actual_date : pd.Timestamp
        预测起点日期
    steps : int
        预测步数
    train_window_months : int or None
        训练窗口月数

    Returns
    -------
    str
        MD5 哈希字符串（带 exog_ 前缀）
    """
    payload = {
        "data_hash": hashlib.md5(pd.util.hash_pandas_object(data).values.tobytes()).hexdigest(),
        "data_raw_hash": hashlib.md5(pd.util.hash_pandas_object(data_raw).values.tobytes()).hexdigest(),
        "last_date": str(last_actual_date.date()),
        "steps": steps,
        "train_window_months": train_window_months,
    }
    raw = json.dumps(payload, sort_keys=True, default=str)
    return f"exog_{hashlib.md5(raw.encode()).hexdigest()}"


def save_exog_cache(cache_dir: str, cache_key: str, fut_df: pd.DataFrame):
    """保存预测好的外生变量到缓存。

    Parameters
    ----------
    cache_dir : str
        缓存目录路径
    cache_key : str
        缓存键
    fut_df : pd.DataFrame
        预测的外生变量 DataFrame
    """
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    cache_file = cache_path / f"{cache_key}.pkl"
    with open(cache_file, "wb") as f:
        pickle.dump(fut_df, f)
    logger.info("外生变量缓存已保存: %s...", cache_key[:8])


def load_exog_cache(cache_dir: str, cache_key: str, required_steps: int = None) -> pd.DataFrame | None:
    """尝试从缓存加载预测好的外生变量。

    Parameters
    ----------
    cache_dir : str
        缓存目录路径
    cache_key : str
        缓存键
    required_steps : int, optional
        需要的预测步数。如果缓存行数不足，视为未命中，避免旧缓存（少步）污染新预测。

    Returns
    -------
    pd.DataFrame or None
        外生变量 DataFrame，缓存未命中或步数不足时返回 None
    """
    cache_path = Path(cache_dir)
    cache_file = cache_path / f"{cache_key}.pkl"
    if not cache_file.exists():
        return None
    try:
        with open(cache_file, "rb") as f:
            result = pickle.load(f)
        if required_steps is not None and len(result) < required_steps:
            logger.info("外生缓存步数不足: 缓存 %d 行 < 需要 %d 步，视为未命中", len(result), required_steps)
            return None
        logger.info("外生变量缓存命中: %s...", cache_key[:8])
        return result
    except Exception as _exc:
        logger.exception("Suppressed error in cache")
        return None
