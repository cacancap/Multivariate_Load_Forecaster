"""Module khảo sát định lượng thuộc tính hiện tại (Feature Audit & Diagnostics).

Chỉ chạy trên tập Development (trước Holdout Test) để đảm bảo kỷ luật chống rò rỉ dữ liệu.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr
from sklearn.feature_selection import mutual_info_regression
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

from tetouan_3zones.src.features import (
    FeatureConfig,
    build_horizon_dataset,
    build_origin_feature_bank,
)
from tetouan_3zones.src.splits import SplitWindow


def slice_development_data(
    df_hourly: pd.DataFrame,
    holdout_split: SplitWindow,
) -> pd.DataFrame:
    """Cắt nghiêm ngặt tập Development đứng trước Holdout Test."""
    df_dev = df_hourly.loc[df_hourly.index < holdout_split.val_start].copy()
    assert len(df_dev) > 0, "Tập Development không được rỗng!"
    assert df_dev.index.max() < holdout_split.val_start, (
        "Phát hiện rò rỉ Holdout Test vào tập Development!"
    )
    return df_dev


def compute_distribution_stats(df_data: pd.DataFrame) -> pd.DataFrame:
    """Tính phân phối chi tiết, độ lệch, độ nhọn và tỷ lệ ngoại lai (1.5*IQR) cho từng cột."""
    rows: list[dict] = []
    for col in df_data.columns:
        s = df_data[col].dropna().astype(float)
        arr = s.to_numpy()
        q1, median, q3 = np.percentile(arr, [25.0, 50.0, 75.0])
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        iqr_outlier_pct = float(np.mean((arr < lower) | (arr > upper)) * 100.0)
        p05, p95 = np.percentile(arr, [5.0, 95.0])

        rows.append({
            "feature": col,
            "count": int(len(arr)),
            "mean": float(np.mean(arr)),
            "std": float(np.std(arr, ddof=1)),
            "min": float(np.min(arr)),
            "p05": float(p05),
            "median": float(median),
            "p95": float(p95),
            "max": float(np.max(arr)),
            "skew": float(s.skew()),
            "kurtosis": float(s.kurtosis()),
            "zero_pct": float(np.mean(arr == 0.0) * 100.0),
            "iqr_outlier_pct": iqr_outlier_pct,
        })

    return pd.DataFrame(rows)


def _summarize_shift(
    y_train: np.ndarray,
    y_val: np.ndarray,
) -> dict[str, float]:
    """Tính các chỉ số dịch chuyển phân phối và Out-of-Range (%) giữa Train và Validation."""
    train_mean = float(np.mean(y_train))
    val_mean = float(np.mean(y_val))
    train_std = float(np.std(y_train, ddof=1))
    val_std = float(np.std(y_val, ddof=1))
    train_min = float(np.min(y_train))
    train_max = float(np.max(y_train))
    val_min = float(np.min(y_val))
    val_max = float(np.max(y_val))

    mean_shift_pct = float((val_mean - train_mean) / (abs(train_mean) + 1e-9) * 100.0)
    above_max_pct = float(np.mean(y_val > train_max) * 100.0)
    below_min_pct = float(np.mean(y_val < train_min) * 100.0)
    oor_pct = float(np.mean((y_val < train_min) | (y_val > train_max)) * 100.0)

    return {
        "n_train": int(len(y_train)),
        "n_val": int(len(y_val)),
        "train_mean": train_mean,
        "val_mean": val_mean,
        "train_std": train_std,
        "val_std": val_std,
        "mean_shift_pct": mean_shift_pct,
        "train_min": train_min,
        "train_max": train_max,
        "val_min": val_min,
        "val_max": val_max,
        "val_above_train_max_pct": above_max_pct,
        "val_below_train_min_pct": below_min_pct,
        "val_out_of_range_pct": oor_pct,
    }


def compute_fold_shift_audit(
    df_dev: pd.DataFrame,
    cv_splits: list[SplitWindow],
    zones: list[str],
    horizons: tuple[int, ...] = (1, 6, 12, 18, 24),
) -> pd.DataFrame:
    """So sánh dịch chuyển phân phối qua 4 folds CV giữa raw target y và residual Δy."""
    warmup_start = df_dev.index[0] + pd.Timedelta(hours=168)
    rows: list[dict] = []

    for zone in zones:
        series = df_dev[zone]
        for h in horizons:
            origins = df_dev.index
            y_raw = series.reindex(origins + pd.Timedelta(hours=h))
            y_raw.index = origins

            anchor_24 = series.reindex(origins + pd.Timedelta(hours=h - 24))
            anchor_24.index = origins
            y_res = y_raw - anchor_24

            for split in cv_splits:
                tr_mask = (
                    (origins >= max(split.train_start, warmup_start))
                    & (origins <= split.train_end)
                )
                va_mask = (origins >= split.val_start) & (origins <= split.val_end)

                for target_type, target_s in (("raw_y", y_raw), ("residual_dy", y_res)):
                    y_tr = target_s.loc[tr_mask]
                    y_va = target_s.loc[va_mask]
                    assert not y_tr.isna().any(), (
                        f"NaN trong y_train: {split.name} | {zone} | h={h} | {target_type}"
                    )
                    assert not y_va.isna().any(), (
                        f"NaN trong y_val: {split.name} | {zone} | h={h} | {target_type}"
                    )
                    stats = _summarize_shift(
                        y_tr.to_numpy(dtype=float), y_va.to_numpy(dtype=float)
                    )
                    rows.append({
                        "fold": split.name,
                        "zone": zone,
                        "horizon": h,
                        "target_type": target_type,
                        **stats,
                    })

    return pd.DataFrame(rows)


def compute_target_relevance(
    df_dev: pd.DataFrame,
    zones: list[str],
    horizons: tuple[int, ...] = (1, 6, 12, 18, 24),
    cfg: FeatureConfig | None = None,
    include_candidate_anchors: bool = True,
) -> pd.DataFrame:
    """Đo Pearson r, Spearman rho và Mutual Information theo từng (zone, horizon, target_type)."""
    cfg = cfg or FeatureConfig(include_weather=True)
    rows: list[dict] = []

    for zone in zones:
        origin_bank = build_origin_feature_bank(df_dev, zone, cfg)
        series = df_dev[zone]

        for h in horizons:
            X, y_raw = build_horizon_dataset(
                df_dev, zone, h, cfg=cfg, origin_bank=origin_bank
            )
            anchor_24 = series.reindex(X.index + pd.Timedelta(hours=h - 24))
            anchor_24.index = X.index
            anchor_168 = series.reindex(X.index + pd.Timedelta(hours=h - 168))
            anchor_168.index = X.index

            X_eval = X.copy()
            if include_candidate_anchors:
                X_eval["[CAND] target_load_lag24h"] = anchor_24
                X_eval["[CAND] target_load_lag168h"] = anchor_168

            valid = X_eval.notna().all(axis=1) & y_raw.notna() & anchor_24.notna()
            X_eval = X_eval.loc[valid]
            y_raw_clean = y_raw.loc[valid]
            y_res_clean = (y_raw - anchor_24).loc[valid]

            X_arr = X_eval.to_numpy(dtype=float)
            feat_names = list(X_eval.columns)

            for target_type, y_series in (("raw_y", y_raw_clean), ("residual_dy", y_res_clean)):
                y_arr = y_series.to_numpy(dtype=float)
                mi_scores = mutual_info_regression(
                    X_arr, y_arr, n_neighbors=5, random_state=42
                )

                for idx, feat in enumerate(feat_names):
                    col_arr = X_arr[:, idx]
                    if np.std(col_arr) < 1e-12:
                        r_val, rho_val = 0.0, 0.0
                    else:
                        r_val = float(pearsonr(col_arr, y_arr).statistic)
                        rho_val = float(spearmanr(col_arr, y_arr).statistic)

                    rows.append({
                        "zone": zone,
                        "horizon": h,
                        "target_type": target_type,
                        "feature": feat,
                        "is_candidate": feat.startswith("[CAND] "),
                        "pearson_r": r_val,
                        "abs_pearson_r": abs(r_val),
                        "spearman_rho": rho_val,
                        "abs_spearman_rho": abs(rho_val),
                        "mutual_info": float(mi_scores[idx]),
                    })

    return pd.DataFrame(rows)


def compute_multicollinearity(
    X: pd.DataFrame,
    corr_threshold: float = 0.85,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Tính ma trận tương quan, các cặp |r| >= ngưỡng và VIF cho toàn bộ đặc trưng."""
    corr_matrix = X.corr(method="pearson")

    cols = list(X.columns)
    pair_rows: list[dict] = []
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            r_val = float(corr_matrix.iloc[i, j])
            if abs(r_val) >= corr_threshold:
                pair_rows.append({
                    "feature_a": cols[i],
                    "feature_b": cols[j],
                    "pearson_r": r_val,
                    "abs_r": abs(r_val),
                })
    high_pairs_df = (
        pd.DataFrame(pair_rows).sort_values("abs_r", ascending=False).reset_index(drop=True)
        if pair_rows
        else pd.DataFrame(columns=["feature_a", "feature_b", "pearson_r", "abs_r"])
    )

    X_scaled = StandardScaler().fit_transform(X.to_numpy(dtype=float))
    vif_rows: list[dict] = []
    for idx, feat in enumerate(cols):
        y_j = X_scaled[:, idx]
        X_other = np.delete(X_scaled, idx, axis=1)
        reg = LinearRegression().fit(X_other, y_j)
        r2 = float(reg.score(X_other, y_j))
        r2_clamped = min(max(r2, 0.0), 1.0)
        is_exact = (1.0 - r2_clamped) < 1e-9
        vif = float(np.inf) if is_exact else float(1.0 / (1.0 - r2_clamped))
        vif_rows.append({
            "feature": feat,
            "r2": r2_clamped,
            "vif": vif,
            "is_exact_linear_combo": is_exact,
        })

    vif_df = (
        pd.DataFrame(vif_rows)
        .sort_values(["vif", "r2"], ascending=[False, False])
        .reset_index(drop=True)
    )
    return corr_matrix, high_pairs_df, vif_df


def compute_zone_acf(
    df_dev: pd.DataFrame,
    zones: list[str],
    max_lag: int = 168,
) -> pd.DataFrame:
    """Tính hệ số tự tương quan (ACF) từ lag 1 đến max_lag giờ cho từng Zone."""
    rows: list[dict] = []
    for lag in range(1, max_lag + 1):
        row: dict[str, int | float] = {"lag": lag}
        for zone in zones:
            row[zone] = float(df_dev[zone].autocorr(lag=lag))
        rows.append(row)
    return pd.DataFrame(rows)
