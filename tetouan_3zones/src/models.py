"""Bước 4A: Định nghĩa Baseline nhân quả, các ứng viên mô hình ML và hàm tính metric."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

BASELINE_LAGS: dict[str, int] = {
    "naive_24h": 24,
    "naive_168h": 168,
}

MODEL_NAMES: tuple[str, ...] = ("ridge", "random_forest", "hist_gbm")


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Tính MAE, RMSE và MAPE (%) trên cùng tập dự báo."""
    y_true_arr = np.asarray(y_true, dtype=float)
    y_pred_arr = np.asarray(y_pred, dtype=float)
    err = y_true_arr - y_pred_arr

    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(np.square(err))))

    nonzero = y_true_arr != 0
    mape = float(np.mean(np.abs(err[nonzero] / y_true_arr[nonzero])) * 100.0)
    return {"mae": mae, "rmse": rmse, "mape_percent": mape}


def predict_seasonal_naive(
    df_hourly: pd.DataFrame,
    origins: pd.DatetimeIndex,
    target_zone: str,
    horizon: int,
    lag_hours: int,
) -> np.ndarray:
    """Dự báo Baseline theo chu kỳ (lấy giá trị tại T + h - lag_hours).

    Bắt buộc lag_hours >= horizon để source_time <= T (100% nhân quả).
    """
    target_times = origins + pd.Timedelta(hours=horizon)
    source_times = target_times - pd.Timedelta(hours=lag_hours)
    assert (source_times <= origins).all(), (
        f"Baseline lag_hours={lag_hours} nhỏ hơn horizon={horizon} -> rò rỉ tương lai!"
    )

    preds = df_hourly[target_zone].reindex(source_times)
    assert not preds.isna().any(), "Baseline có giá trị NaN ở source_times!"
    return preds.to_numpy(dtype=float)


def build_model(model_name: str, random_state: int = 42):
    """Khởi tạo ứng viên mô hình ML theo tên.

    Lưu ý: Ridge đi kèm StandardScaler trong Pipeline để scaler chỉ fit trên Train của từng fold.
    """
    if model_name == "ridge":
        return Pipeline([
            ("scaler", StandardScaler()),
            ("regressor", Ridge(alpha=10.0)),
        ])
    if model_name == "random_forest":
        return RandomForestRegressor(
            n_estimators=60,
            max_depth=14,
            min_samples_leaf=3,
            n_jobs=4,
            random_state=random_state,
        )
    if model_name == "hist_gbm":
        return HistGradientBoostingRegressor(
            max_iter=100,
            learning_rate=0.08,
            max_leaf_nodes=31,
            min_samples_leaf=20,
            random_state=random_state,
        )
    raise ValueError(f"model_name không hợp lệ: {model_name}")


def build_model_v2(model_name: str, random_state: int = 42):
    """Factory mô hình cho vòng khảo nghiệm v2 (giữ nguyên build_model v1 cho đối chứng)."""
    if model_name == "random_forest":
        return RandomForestRegressor(
            n_estimators=40,
            max_depth=12,
            min_samples_leaf=3,
            n_jobs=4,
            random_state=random_state,
        )
    return build_model(model_name, random_state=random_state)
