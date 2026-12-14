"""Bước 5A: Module đánh giá chuyên sâu (Metrics có dấu, Giờ đỉnh 24h & Stress-test 3 kịch bản).

Chỉ nhận DataFrame dự báo & chuỗi phụ tải thực tế; không chứa logic huấn luyện.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SCENARIO_ORDER: tuple[str, ...] = (
    "type1_day_shift_gt8pct",
    "type2_double_baseline_fail_gt8pct",
    "type3a_ramp_up_ge_q95",
    "type3b_abs_ramp_ge_q90",
    "normal_non_stress",
)


def compute_extended_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Tính MAE, RMSE, MAPE (%) và các chỉ số lệch hướng có dấu."""
    y_true_arr = np.asarray(y_true, dtype=float)
    y_pred_arr = np.asarray(y_pred, dtype=float)
    assert len(y_true_arr) > 0, "Không thể tính metric trên mảng rỗng!"

    err = y_pred_arr - y_true_arr
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(np.square(err))))

    nonzero = y_true_arr != 0
    mape = float(np.mean(np.abs(err[nonzero] / y_true_arr[nonzero])) * 100.0)
    mean_signed_error = float(np.mean(err))
    under_pred_pct = float(np.mean(y_pred_arr < y_true_arr) * 100.0)
    return {
        "mae": mae,
        "rmse": rmse,
        "mape_percent": mape,
        "mean_signed_error": mean_signed_error,
        "under_pred_pct": under_pred_pct,
    }


def compute_peak_24h_metrics(pred_df: pd.DataFrame) -> pd.DataFrame:
    """Chấm sai số tại giờ đỉnh 24h và sai số định vị giờ đỉnh cho các cửa sổ đủ 24 bước."""
    required = {"zone", "model_id", "origin_time", "horizon", "y_true", "y_pred"}
    missing = required - set(pred_df.columns)
    assert not missing, f"pred_df thiếu cột cho Peak 24h: {missing}"

    ordered = pred_df.sort_values(["zone", "model_id", "origin_time", "horizon"])
    expected_horizons = np.arange(1, 25, dtype=int)

    grouped_rows: dict[tuple[str, str], list[dict[str, float]]] = {}
    for (zone, model_id, _origin), grp in ordered.groupby(
        ["zone", "model_id", "origin_time"], sort=False
    ):
        horizons = grp["horizon"].to_numpy(dtype=int)
        if len(horizons) != 24 or not np.array_equal(horizons, expected_horizons):
            continue

        y_t = grp["y_true"].to_numpy(dtype=float)
        y_p = grp["y_pred"].to_numpy(dtype=float)

        idx_star = int(np.argmax(y_t))
        idx_hat = int(np.argmax(y_p))

        h_star = int(horizons[idx_star])
        h_hat = int(horizons[idx_hat])

        true_peak = float(y_t[idx_star])
        pred_at_true_peak = float(y_p[idx_star])
        signed_err = pred_at_true_peak - true_peak
        abs_err = abs(signed_err)

        grouped_rows.setdefault((str(zone), str(model_id)), []).append({
            "abs_err": abs_err,
            "mape": (abs_err / abs(true_peak) * 100.0) if true_peak != 0 else 0.0,
            "signed_err": signed_err,
            "under_pred": 100.0 if pred_at_true_peak < true_peak else 0.0,
            "timing_err": float(abs(h_hat - h_star)),
        })

    rows: list[dict] = []
    for (zone, model_id), items in grouped_rows.items():
        df_items = pd.DataFrame(items)
        rows.append({
            "zone": zone,
            "model_id": model_id,
            "n_windows": int(len(df_items)),
            "peak_mae": float(df_items["abs_err"].mean()),
            "peak_mape_percent": float(df_items["mape"].mean()),
            "peak_signed_error": float(df_items["signed_err"].mean()),
            "peak_under_pred_pct": float(df_items["under_pred"].mean()),
            "peak_timing_error_h": float(df_items["timing_err"].mean()),
        })

    if not rows:
        return pd.DataFrame(
            columns=[
                "zone",
                "model_id",
                "n_windows",
                "peak_mae",
                "peak_mape_percent",
                "peak_signed_error",
                "peak_under_pred_pct",
                "peak_timing_error_h",
            ]
        )
    return pd.DataFrame(rows).sort_values(["zone", "peak_mae"]).reset_index(drop=True)


def compute_train_ramp_thresholds(
    df_hourly: pd.DataFrame,
    train_end: pd.Timestamp,
    zones: list[str],
) -> dict[str, dict[str, float]]:
    """Tính ngưỡng Q95 (tăng sốc dương) và Q90 (biên độ) thuần túy trên tập Train (<= train_end)."""
    df_tr = df_hourly.loc[df_hourly.index <= train_end]
    assert len(df_tr) > 1, "Tập Train phải có ít nhất 2 giờ để tính ramp 1h!"
    assert df_tr.index.max() <= train_end, "Rò rỉ mốc thời gian vượt quá train_end!"

    thresholds: dict[str, dict[str, float]] = {}
    for zone in zones:
        ramp_1h = (df_tr[zone] - df_tr[zone].shift(1)).dropna().to_numpy(dtype=float)
        thresholds[zone] = {
            "q95_pos_ramp": float(np.quantile(ramp_1h, 0.95)),
            "q90_abs_ramp": float(np.quantile(np.abs(ramp_1h), 0.90)),
        }
    return thresholds


def build_stress_masks(
    df_hourly: pd.DataFrame,
    target_times: pd.DatetimeIndex,
    zone: str,
    thresholds: dict[str, float],
) -> pd.DataFrame:
    """Tạo 4 cờ Stress-test + 1 cờ bình thường theo target_time (dùng chung cho mọi mô hình)."""
    t_idx = pd.DatetimeIndex(target_times)
    s = df_hourly[zone]

    y_t = s.reindex(t_idx).to_numpy(dtype=float)
    y_24 = s.reindex(t_idx - pd.Timedelta(hours=24)).to_numpy(dtype=float)
    y_168 = s.reindex(t_idx - pd.Timedelta(hours=168)).to_numpy(dtype=float)
    y_1 = s.reindex(t_idx - pd.Timedelta(hours=1)).to_numpy(dtype=float)

    assert not (
        np.isnan(y_t).any()
        or np.isnan(y_24).any()
        or np.isnan(y_168).any()
        or np.isnan(y_1).any()
    ), f"Thiếu lịch sử 1h/24h/168h khi tạo stress masks cho {zone}!"

    rel_24 = np.abs(y_t - y_24) / y_t
    rel_168 = np.abs(y_t - y_168) / y_t
    ramp_1h = y_t - y_1

    type1 = rel_24 > 0.08
    type2 = (rel_24 > 0.08) & (rel_168 > 0.08)
    type3a = ramp_1h >= float(thresholds["q95_pos_ramp"])
    type3b = np.abs(ramp_1h) >= float(thresholds["q90_abs_ramp"])
    normal = ~(type1 | type2 | type3a | type3b)

    return pd.DataFrame(
        {
            "type1_day_shift_gt8pct": type1,
            "type2_double_baseline_fail_gt8pct": type2,
            "type3a_ramp_up_ge_q95": type3a,
            "type3b_abs_ramp_ge_q90": type3b,
            "normal_non_stress": normal,
        },
        index=t_idx,
    )


def attach_stress_masks(
    pred_df: pd.DataFrame,
    df_hourly: pd.DataFrame,
    thresholds_by_zone: dict[str, dict[str, float]],
) -> pd.DataFrame:
    """Gắn các cờ stress theo từng (zone, target_time) vào DataFrame dự báo."""
    parts: list[pd.DataFrame] = []
    for zone, sub_z in pred_df.groupby("zone", sort=False):
        unique_targets = pd.DatetimeIndex(sub_z["target_time"].unique()).sort_values()
        masks = build_stress_masks(
            df_hourly, unique_targets, str(zone), thresholds_by_zone[str(zone)]
        )
        merged = sub_z.merge(
            masks, left_on="target_time", right_index=True, how="left", validate="many_to_one"
        )
        parts.append(merged)
    return pd.concat(parts, ignore_index=True)


def summarize_stress_scenarios(masked_pred_df: pd.DataFrame) -> pd.DataFrame:
    """Tổng hợp metric theo (zone, scenario, model_id) từ DataFrame đã gắn cờ stress."""
    rows: list[dict] = []
    for zone, sub_z in masked_pred_df.groupby("zone", sort=False):
        for scenario in SCENARIO_ORDER:
            scen_df = sub_z[sub_z[scenario]]
            n_target_hours = int(scen_df["target_time"].nunique())
            small_sample = n_target_hours < 20
            if scen_df.empty:
                continue

            for model_id, sub_m in scen_df.groupby("model_id", sort=False):
                metrics = compute_extended_metrics(
                    sub_m["y_true"].to_numpy(dtype=float),
                    sub_m["y_pred"].to_numpy(dtype=float),
                )
                rows.append({
                    "zone": str(zone),
                    "scenario": scenario,
                    "model_id": str(model_id),
                    "n_target_hours": n_target_hours,
                    "n_pairs": int(len(sub_m)),
                    "small_sample_warning": small_sample,
                    **metrics,
                })

    return (
        pd.DataFrame(rows)
        .sort_values(["zone", "scenario", "mape_percent"])
        .reset_index(drop=True)
    )


def evaluate_stress_scenarios(
    pred_df: pd.DataFrame,
    df_hourly: pd.DataFrame,
    thresholds_by_zone: dict[str, dict[str, float]],
) -> pd.DataFrame:
    """Gắn cờ stress trên target_time và chấm toàn bộ 3 kịch bản + ngày bình thường."""
    masked = attach_stress_masks(pred_df, df_hourly, thresholds_by_zone)
    return summarize_stress_scenarios(masked)


if __name__ == "__main__":
    # 1. Kiểm tra compute_extended_metrics
    m = compute_extended_metrics(np.array([100.0, 200.0]), np.array([90.0, 210.0]))
    assert np.isclose(m["mae"], 10.0)
    assert np.isclose(m["mean_signed_error"], 0.0)
    assert np.isclose(m["under_pred_pct"], 50.0)

    # 2. Kiểm tra compute_peak_24h_metrics (đồng hạng lấy giờ sớm nhất)
    t0 = pd.Timestamp("2017-06-01 00:00:00")
    horizons = np.arange(1, 25)
    y_t = np.full(24, 100.0)
    y_t[9] = 200.0   # h=10
    y_t[14] = 200.0  # đồng hạng ở h=15 -> h* phải là 10 (sớm hơn)
    y_p = np.full(24, 100.0)
    y_p[9] = 180.0   # sai số tại h* = -20
    y_p[11] = 220.0  # h_hat* = 12 -> timing error = |12 - 10| = 2h
    toy_pred = pd.DataFrame({
        "zone": "zone_1",
        "model_id": "toy",
        "origin_time": t0,
        "target_time": [t0 + pd.Timedelta(hours=int(h)) for h in horizons],
        "horizon": horizons,
        "y_true": y_t,
        "y_pred": y_p,
    })
    pk = compute_peak_24h_metrics(toy_pred)
    assert int(pk.iloc[0]["n_windows"]) == 1
    assert np.isclose(pk.iloc[0]["peak_mae"], 20.0)
    assert np.isclose(pk.iloc[0]["peak_signed_error"], -20.0)
    assert np.isclose(pk.iloc[0]["peak_under_pred_pct"], 100.0)
    assert np.isclose(pk.iloc[0]["peak_timing_error_h"], 2.0)

    # 3. Kiểm tra Train-only Quantiles bất biến khi làm nhiễu tương lai
    idx = pd.date_range("2017-01-01 00:00", periods=250, freq="1h")
    vals = 1000.0 + 100.0 * np.sin(np.arange(250) * 2 * np.pi / 24.0)
    vals[205] = 1500.0  # sốc dương ở tập test (> train_end)
    df_toy = pd.DataFrame({"zone_1": vals}, index=idx)
    tr_end = idx[199]

    df_toy_mut = df_toy.copy()
    df_toy_mut.loc[df_toy_mut.index > tr_end, "zone_1"] = 1e9
    th1 = compute_train_ramp_thresholds(df_toy, tr_end, ["zone_1"])
    th2 = compute_train_ramp_thresholds(df_toy_mut, tr_end, ["zone_1"])
    assert th1 == th2, "Ngưỡng stress bị rò rỉ dữ liệu sau train_end!"

    # 4. Kiểm tra build_stress_masks & evaluate_stress_scenarios (kèm small_sample_warning)
    test_targets = pd.DatetimeIndex([idx[205], idx[206]])
    masks = build_stress_masks(df_toy, test_targets, "zone_1", th1["zone_1"])
    assert bool(masks.loc[idx[205], "type1_day_shift_gt8pct"])
    assert bool(masks.loc[idx[205], "type3a_ramp_up_ge_q95"])
    toy_stress_df = pd.DataFrame({
        "zone": "zone_1",
        "model_id": "toy",
        "origin_time": test_targets - pd.Timedelta(hours=1),
        "target_time": test_targets,
        "horizon": [1, 1],
        "y_true": df_toy["zone_1"].reindex(test_targets).to_numpy(),
        "y_pred": [1400.0, 1000.0],
    })
    st_res = evaluate_stress_scenarios(toy_stress_df, df_toy, th1)
    assert bool(st_res["small_sample_warning"].all())
    print("evaluation.py unit checks: PASSED!")
