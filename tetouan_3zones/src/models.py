"""Bước 4A: Định nghĩa Baseline nhân quả, các ứng viên mô hình ML và hàm tính metric."""

from __future__ import annotations

from collections.abc import Sequence
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge, RidgeCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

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


MODEL_NAMES_V3: tuple[str, ...] = ("ridge", "random_forest", "hist_gbm", "xgboost")
_BINARY_FLAGS_V3 = {"target_is_sunday", "target_is_monday", "anchor_is_sunday"}


class _RidgeV3FeatureTransformer(BaseEstimator, TransformerMixin):
    """Mã hóa OneHot theo giờ, tạo tương tác giờ x Chủ nhật/Thứ Hai và chuẩn hóa biến liên tục."""

    def __init__(self, feature_names: Sequence[str]):
        self.feature_names = list(feature_names)

    def fit(self, X, y=None):
        arr = np.asarray(X, dtype=float)
        name_to_idx = {name: i for i, name in enumerate(self.feature_names)}

        self.hour_idx_ = name_to_idx["target_hour"]
        self.sunday_idx_ = name_to_idx["target_is_sunday"]
        self.monday_idx_ = name_to_idx["target_is_monday"]
        self.binary_idxs_ = [
            i for i, name in enumerate(self.feature_names) if name in _BINARY_FLAGS_V3
        ]
        self.cont_idxs_ = [
            i
            for i, name in enumerate(self.feature_names)
            if name != "target_hour" and name not in _BINARY_FLAGS_V3
        ]

        self.encoder_ = OneHotEncoder(
            categories=[list(range(24))],
            drop="first",
            sparse_output=False,
            handle_unknown="ignore",
        )
        self.encoder_.fit(arr[:, [self.hour_idx_]])

        self.scaler_ = StandardScaler()
        self.scaler_.fit(arr[:, self.cont_idxs_])
        return self

    def transform(self, X):
        arr = np.asarray(X, dtype=float)
        cont_scaled = self.scaler_.transform(arr[:, self.cont_idxs_])
        bin_vals = arr[:, self.binary_idxs_]
        hour_ohe = self.encoder_.transform(arr[:, [self.hour_idx_]])

        sunday_inter = hour_ohe * arr[:, [self.sunday_idx_]]
        monday_inter = hour_ohe * arr[:, [self.monday_idx_]]
        return np.hstack([cont_scaled, bin_vals, hour_ohe, sunday_inter, monday_inter])


def _build_ridge_v3_pipeline(
    feature_names: Sequence[str],
    alphas: tuple[float, ...] = (0.1, 1.0, 10.0, 50.0, 100.0),
) -> Pipeline:
    """Pipeline RidgeCV với OneHot giờ đích, tương tác Chủ nhật/Thứ Hai và StandardScaler."""
    return Pipeline([
        ("prep", _RidgeV3FeatureTransformer(list(feature_names))),
        ("regressor", RidgeCV(alphas=alphas)),
    ])


def build_model_v3(
    model_name: str,
    feature_names: Sequence[str] | None = None,
    random_state: int = 42,
):
    """Factory mô hình cho vòng khảo nghiệm v3 (RidgeCV + RF + HistGBM + XGBoost)."""
    if model_name == "ridge":
        if feature_names is None:
            raise ValueError("build_model_v3('ridge') yêu cầu truyền `feature_names`!")
        return _build_ridge_v3_pipeline(feature_names)
    if model_name == "random_forest":
        return RandomForestRegressor(
            n_estimators=60,
            max_depth=10,
            min_samples_leaf=5,
            max_features=0.7,
            n_jobs=4,
            random_state=random_state,
        )
    if model_name == "hist_gbm":
        return HistGradientBoostingRegressor(
            max_iter=120,
            learning_rate=0.06,
            max_leaf_nodes=31,
            min_samples_leaf=20,
            l2_regularization=1.0,
            random_state=random_state,
        )
    if model_name == "hist_gbm_l1":
        return HistGradientBoostingRegressor(
            loss="absolute_error",
            max_iter=120,
            learning_rate=0.06,
            max_leaf_nodes=31,
            min_samples_leaf=20,
            l2_regularization=1.0,
            random_state=random_state,
        )
    if model_name == "xgboost":
        return XGBRegressor(
            n_estimators=120,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            reg_lambda=5.0,
            tree_method="hist",
            n_jobs=4,
            random_state=random_state,
            verbosity=0,
        )
    if model_name == "xgboost_l1":
        return XGBRegressor(
            objective="reg:absoluteerror",
            n_estimators=120,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            reg_lambda=5.0,
            tree_method="hist",
            n_jobs=4,
            random_state=random_state,
            verbosity=0,
        )
    raise ValueError(f"model_name không hợp lệ: {model_name}")
