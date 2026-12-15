"""Bước 3A: Khai phá Dữ liệu (EDA) thuần túy trên tập Development chuẩn mean (closed='right', label='right').

Tái lập 4 biểu đồ EDA nền tảng và xuất `eda_dev_metrics.json` vào `tetouan_3zones/outputs/eda_dev/`.
Bảo toàn 100% mã nguồn huấn luyện và không chạm tới Holdout Test.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tetouan_3zones.src.data import WEATHER_COLS, ZONE_COLS
from tetouan_3zones.src.splits import (
    make_expanding_cv_splits,
    make_holdout_split,
    validate_splits,
)

HOURLY_PARQUET_PATH = ROOT_DIR / "tetouan_3zones" / "outputs" / "hourly_clean.parquet"
OUT_DIR = ROOT_DIR / "tetouan_3zones" / "outputs" / "eda_dev"

ZONE_COLORS: dict[str, str] = {
    "zone_1": "#176a59",
    "zone_2": "#275ba4",
    "zone_3": "#b45309",
}
ZONE_LABELS: dict[str, str] = {
    "zone_1": "Zone 1 (Quads)",
    "zone_2": "Zone 2 (Smir)",
    "zone_3": "Zone 3 (Boussafou)",
}


def _setup_matplotlib() -> None:
    plt.rcParams["font.sans-serif"] = ["Arial", "DejaVu Sans", "Liberation Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def _fit_ols_slope(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Trả về (slope, intercept) bằng numpy.polyfit bậc 1."""
    slope, intercept = np.polyfit(x, y, 1)
    return float(slope), float(intercept)


def _compute_descriptive_stats(df: pd.DataFrame) -> dict[str, dict[str, float]]:
    cols = ZONE_COLS + WEATHER_COLS
    out: dict[str, dict[str, float]] = {}
    for col in cols:
        s = df[col]
        out[col] = {
            "min": float(s.min()),
            "q25": float(s.quantile(0.25)),
            "median": float(s.median()),
            "q75": float(s.quantile(0.75)),
            "max": float(s.max()),
            "mean": float(s.mean()),
            "std": float(s.std()),
        }
    return out


def _plot_01_hourly_zones(df_dev: pd.DataFrame, scope_txt: str, out_dir: Path) -> dict[str, dict[str, float | int]]:
    hourly_prof = {}
    fig, ax = plt.subplots(figsize=(9.2, 4.6), layout="constrained")
    hours = df_dev.index.hour

    for z in ZONE_COLS:
        grp = df_dev.groupby(hours)[z]
        mean_s = grp.mean()
        q25_s = grp.quantile(0.25)
        q75_s = grp.quantile(0.75)

        trough_h = int(mean_s.idxmin())
        trough_val = float(mean_s.loc[trough_h])
        peak_h = int(mean_s.idxmax())
        peak_val = float(mean_s.loc[peak_h])
        ratio = peak_val / trough_val

        hourly_prof[z] = {
            "trough_hour": trough_h,
            "trough_mean": trough_val,
            "peak_hour": peak_h,
            "peak_mean": peak_val,
            "peak_to_trough_ratio": float(ratio),
        }

        lbl = f"{ZONE_LABELS[z]} (Đỉnh/Đáy = {ratio:.2f}x | Đáy {trough_h:02d}h, Đỉnh {peak_h:02d}h)"
        ax.plot(mean_s.index, mean_s.values, label=lbl, color=ZONE_COLORS[z], lw=2.3)
        ax.fill_between(mean_s.index, q25_s.values, q75_s.values, color=ZONE_COLORS[z], alpha=0.14)
        ax.scatter([trough_h, peak_h], [trough_val, peak_val], color=ZONE_COLORS[z], s=42, zorder=5)

    ax.axvspan(6, 7, color="#9ca3af", alpha=0.14, label="Vùng đáy (06–07h)")
    ax.axvspan(18, 20, color="#f59e0b", alpha=0.12, label="Dốc tối mạnh nhất (18–20h)")
    ax.set_xticks(range(0, 24, 2))
    ax.set(
        xlabel="Giờ trong ngày (00:00 – 23:00)",
        ylabel="Phụ tải trung bình giờ (kW)",
        title="Hình EDA 1: Đường phụ tải điển hình 24h theo 3 Zone (Trung bình & IQR)",
    )
    fig.suptitle(scope_txt, fontsize=9, color="#4b5563")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    fig.savefig(out_dir / "01_eda_hourly_zones.png", dpi=180)
    plt.close(fig)
    return hourly_prof


def _plot_02_weekday_weekend(df_dev: pd.DataFrame, scope_txt: str, out_dir: Path) -> dict[str, dict[str, float]]:
    dow = df_dev.index.dayofweek
    hour = df_dev.index.hour
    mask_wd = dow <= 4
    mask_sat = dow == 5
    mask_sun = dow == 6

    fig, axes = plt.subplots(1, 3, figsize=(12.2, 4.1), layout="constrained", sharex=True)
    dow_stats: dict[str, dict[str, float]] = {}

    for ax, z in zip(axes, ZONE_COLS):
        s_wd = df_dev.loc[mask_wd].groupby(hour[mask_wd])[z].mean()
        s_sat = df_dev.loc[mask_sat].groupby(hour[mask_sat])[z].mean()
        s_sun = df_dev.loc[mask_sun].groupby(hour[mask_sun])[z].mean()

        overall_m = float(df_dev[z].mean())
        wd_m = float(df_dev.loc[mask_wd, z].mean())
        sat_m = float(df_dev.loc[mask_sat, z].mean())
        sun_m = float(df_dev.loc[mask_sun, z].mean())

        sat_vs_all = 100.0 * (sat_m - overall_m) / overall_m
        sun_vs_all = 100.0 * (sun_m - overall_m) / overall_m
        sat_vs_wd = 100.0 * (sat_m - wd_m) / wd_m
        sun_vs_wd = 100.0 * (sun_m - wd_m) / wd_m

        dow_stats[z] = {
            "overall_mean": overall_m,
            "weekday_mean": wd_m,
            "saturday_mean": sat_m,
            "sunday_mean": sun_m,
            "sat_diff_vs_overall_pct": float(sat_vs_all),
            "sun_diff_vs_overall_pct": float(sun_vs_all),
            "sat_diff_vs_weekday_pct": float(sat_vs_wd),
            "sun_diff_vs_weekday_pct": float(sun_vs_wd),
        }

        ax.plot(s_wd.index, s_wd.values, label="Ngày thường (T2–T6)", color=ZONE_COLORS[z], lw=2.3)
        ax.plot(
            s_sat.index,
            s_sat.values,
            label=f"Thứ 7 ({sat_vs_all:+.1f}% vs TB)",
            color="#374151",
            ls="--",
            lw=1.9,
        )
        ax.plot(
            s_sun.index,
            s_sun.values,
            label=f"Chủ nhật ({sun_vs_all:+.1f}% vs TB)",
            color="#dc2626",
            ls=":",
            lw=2.1,
        )
        ax.set_title(ZONE_LABELS[z])
        ax.set_xticks([0, 6, 12, 18, 23])
        ax.set_xlabel("Giờ")
        ax.grid(axis="y", alpha=0.25)
        ax.legend(frameon=False, fontsize=8, loc="upper left")

    axes[0].set_ylabel("Phụ tải trung bình (kW)")
    fig.suptitle(
        f"Hình EDA 2: Tách biệt Ngày thường vs Thứ 7 vs Chủ nhật trên 3 Zone\n{scope_txt}",
        fontsize=10.5,
    )
    fig.savefig(out_dir / "02_eda_weekday_weekend.png", dpi=180)
    plt.close(fig)
    return dow_stats


def _plot_03_temp_load(df_dev: pd.DataFrame, scope_txt: str, out_dir: Path) -> dict:
    target_hours = (4, 14, 20)
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 4.3), layout="constrained", sharey=True)
    zone1_temp_corr: dict[str, float] = {}

    for ax, hr in zip(axes, target_hours):
        sub = df_dev.loc[df_dev.index.hour == hr].dropna(subset=["temp", "zone_1"])
        ax.scatter(sub["temp"], sub["zone_1"], s=15, alpha=0.35, color="#275ba4", label="Quan sát giờ")
        bins = pd.qcut(sub["temp"], q=8, duplicates="drop")
        trend = sub.groupby(bins, observed=False).agg(t=("temp", "mean"), y=("zone_1", "mean"))
        ax.plot(trend["t"], trend["y"], color="#111827", lw=2.0, marker="o", ms=4, label="Xu hướng phân vị")

        r_val = float(sub["temp"].corr(sub["zone_1"]))
        zone1_temp_corr[f"hour_{hr:02d}"] = r_val

        if hr == 14:
            sub_low = sub.loc[sub["temp"] < 22.0]
            sub_high = sub.loc[sub["temp"] >= 22.0]
            sl_low, ic_low = _fit_ols_slope(sub_low["temp"].to_numpy(), sub_low["zone_1"].to_numpy())
            sl_high, ic_high = _fit_ols_slope(sub_high["temp"].to_numpy(), sub_high["zone_1"].to_numpy())

            x_low = np.linspace(float(sub_low["temp"].min()), 22.0, 40)
            x_high = np.linspace(22.0, float(sub_high["temp"].max()), 40)
            ax.axvline(22.0, color="#6b7280", ls="--", lw=1.3, label="Ngưỡng 22°C")
            ax.plot(x_low, sl_low * x_low + ic_low, color="#16a34a", lw=2.4, label=f"<22°C: {sl_low:+.0f} kW/°C")
            ax.plot(x_high, sl_high * x_high + ic_high, color="#dc2626", lw=2.4, label=f"≥22°C: {sl_high:+.0f} kW/°C")

        ax.set_title(f"Khung {hr:02d}:00 (r = {r_val:.3f})")
        ax.set_xlabel("Nhiệt độ (°C)")
        ax.grid(alpha=0.22)
        ax.legend(frameon=False, fontsize=7.8, loc="upper left")

    axes[0].set_ylabel("Phụ tải Zone 1 (kW)")
    fig.suptitle(
        f"Hình EDA 3: Quan hệ phi tuyến Nhiệt độ – Phụ tải Zone 1 tại 04:00, 14:00 và 20:00\n{scope_txt}",
        fontsize=10.5,
    )
    fig.savefig(out_dir / "03_eda_temp_load.png", dpi=180)
    plt.close(fig)

    # Tính độ dốc OLS < 22°C vs >= 22°C lúc 14:00 cho cả 3 Zone
    sub_14 = df_dev.loc[df_dev.index.hour == 14]
    slopes_14h: dict[str, dict[str, float | int]] = {}
    for z in ZONE_COLS:
        low = sub_14.loc[sub_14["temp"] < 22.0]
        high = sub_14.loc[sub_14["temp"] >= 22.0]
        sl_l, _ = _fit_ols_slope(low["temp"].to_numpy(), low[z].to_numpy())
        sl_h, _ = _fit_ols_slope(high["temp"].to_numpy(), high[z].to_numpy())
        slopes_14h[z] = {
            "n_below_22": int(len(low)),
            "n_ge_22": int(len(high)),
            "slope_below_22_kw_per_c": sl_l,
            "slope_ge_22_kw_per_c": sl_h,
            "slope_ratio": float(sl_h / sl_l) if abs(sl_l) > 1e-9 else float("nan"),
        }

    return {
        "zone_1_pearson_by_hour": zone1_temp_corr,
        "hour_14_slopes_by_zone": slopes_14h,
    }


def _plot_04_ramp_window(df_dev: pd.DataFrame, scope_txt: str, out_dir: Path) -> dict[str, float | str]:
    diffs = df_dev["zone_1"].diff()
    ramp_time = diffs.idxmax()
    ramp_val = float(diffs.loc[ramp_time])

    win_start = max(df_dev.index.min(), ramp_time - pd.Timedelta(hours=10))
    win_end = win_start + pd.Timedelta(hours=23)
    if win_end > df_dev.index.max():
        win_end = df_dev.index.max()
        win_start = win_end - pd.Timedelta(hours=23)

    naive_24h = df_dev["zone_1"].shift(24)
    win = df_dev.loc[win_start:win_end].copy()
    win_naive = naive_24h.loc[win_start:win_end]

    abs_err = (win["zone_1"] - win_naive).abs()
    max_err_time = abs_err.idxmax()
    max_err_val = float(abs_err.loc[max_err_time])
    err_actual = float(win.loc[max_err_time, "zone_1"])
    err_pred = float(win_naive.loc[max_err_time])

    fig, ax = plt.subplots(figsize=(9.4, 4.3), layout="constrained")
    ax.plot(win.index, win["zone_1"], color=ZONE_COLORS["zone_1"], lw=2.3, marker="o", ms=4, label="Thực đo Zone 1")
    ax.plot(
        win_naive.index,
        win_naive.values,
        color="#6b7280",
        ls="--",
        lw=1.9,
        marker="s",
        ms=3.5,
        label="Đối chứng naive_24h (hôm trước)",
    )
    ax.axvline(ramp_time, color="#b45309", ls="-.", lw=1.6, label=f"Bước tăng 1h mạnh nhất: {ramp_time:%d/%m %H:%M} (+{ramp_val:,.0f} kW)")
    ax.scatter([ramp_time], [win.loc[ramp_time, "zone_1"]], color="#b45309", s=70, zorder=6)

    ax.vlines(
        max_err_time,
        min(err_actual, err_pred),
        max(err_actual, err_pred),
        colors="#dc2626",
        linestyles="-",
        lw=2.4,
        label=f"Sai lệch naive_24h cực đại tại {max_err_time:%d/%m %H:%M}: {max_err_val:,.0f} kW",
    )
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %Hh"))
    ax.set(
        xlabel="Thời điểm",
        ylabel="Phụ tải Zone 1 (kW)",
        title=f"Hình EDA 4: Cửa sổ 24h bước tăng tải 1h lớn nhất & cú chuyển pha Chủ nhật → Thứ 2 ({win_start:%d/%m %H:%M} – {win_end:%d/%m %H:%M})",
    )
    fig.suptitle(scope_txt, fontsize=9, color="#4b5563")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, fontsize=8.2, loc="upper left")
    fig.savefig(out_dir / "04_eda_ramp_window.png", dpi=180)
    plt.close(fig)

    return {
        "timestamp": str(ramp_time),
        "day_of_week": str(ramp_time.day_name()),
        "delta_1h_kw": ramp_val,
        "window_start": str(win_start),
        "window_end": str(win_end),
        "naive_24h_max_abs_err_kw": max_err_val,
        "naive_24h_max_err_timestamp": str(max_err_time),
        "naive_24h_max_err_day_of_week": str(max_err_time.day_name()),
        "actual_at_max_err_kw": err_actual,
        "naive_at_max_err_kw": err_pred,
    }


def _compute_wind_speed_anomaly(df_dev: pd.DataFrame) -> dict:
    ws = df_dev["wind_speed"]
    months = df_dev.index.month
    m1_6 = ws.loc[(months >= 1) & (months <= 6)]
    m7_10 = ws.loc[months >= 7]

    pct_below_0_5 = float(100.0 * (ws < 0.5).mean())
    pct_above_4_0 = float(100.0 * (ws > 4.0).mean())
    pct_between = float(100.0 * ((ws >= 0.5) & (ws <= 4.0)).mean())

    monthly_pct_above_4 = {
        f"month_{m:02d}": float(100.0 * (ws.loc[months == m] > 4.0).mean())
        for m in sorted(months.unique())
    }

    # Tương quan raw vs demeaned theo (tháng, giờ)
    df_tmp = df_dev[["wind_speed", "temp", *ZONE_COLS]].copy()
    df_tmp["month"] = df_tmp.index.month
    df_tmp["hour"] = df_tmp.index.hour
    demean_mh = df_tmp.groupby(["month", "hour"])[["wind_speed", "temp", *ZONE_COLS]].transform(lambda s: s - s.mean())

    corr_raw = {z: float(df_tmp["wind_speed"].corr(df_tmp[z])) for z in ZONE_COLS}
    corr_demean_mh = {z: float(demean_mh["wind_speed"].corr(demean_mh[z])) for z in ZONE_COLS}
    temp_corr_raw = {z: float(df_tmp["temp"].corr(df_tmp[z])) for z in ZONE_COLS}
    temp_corr_demean_mh = {z: float(demean_mh["temp"].corr(demean_mh[z])) for z in ZONE_COLS}

    return {
        "n_hours_dev": int(len(ws)),
        "median_m1_m6": float(m1_6.median()),
        "median_m7_m10": float(m7_10.median()),
        "pct_below_0_5": pct_below_0_5,
        "pct_above_4_0": pct_above_4_0,
        "pct_between_0_5_and_4_0": pct_between,
        "monthly_pct_above_4_0": monthly_pct_above_4,
        "wind_pearson_raw": corr_raw,
        "wind_pearson_demeaned_month_hour": corr_demean_mh,
        "temp_pearson_raw": temp_corr_raw,
        "temp_pearson_demeaned_month_hour": temp_corr_demean_mh,
    }


def _compute_roll24_stats(df_dev: pd.DataFrame) -> dict[str, dict[str, float]]:
    months = df_dev.index.month
    mask_1_4 = (months >= 1) & (months <= 4)
    mask_7_9 = (months >= 7) & (months <= 9)

    out: dict[str, dict[str, float]] = {}
    for z in ZONE_COLS:
        roll_mean = df_dev[z].rolling(24).mean()
        roll_max = df_dev[z].rolling(24).max()

        rm_14 = float(roll_mean.loc[mask_1_4].mean())
        rm_79 = float(roll_mean.loc[mask_7_9].mean())
        rx_14 = float(roll_max.loc[mask_1_4].mean())
        rx_79 = float(roll_max.loc[mask_7_9].mean())
        ln_14 = float(df_dev.loc[mask_1_4, z].mean())
        ln_79 = float(df_dev.loc[mask_7_9, z].mean())

        valid = roll_mean.notna() & roll_max.notna()
        r_mean_max = float(roll_mean.loc[valid].corr(roll_max.loc[valid]))

        out[z] = {
            "roll24_mean_shift_m7_9_vs_m1_4_pct": float(100.0 * (rm_79 - rm_14) / rm_14),
            "roll24_max_shift_m7_9_vs_m1_4_pct": float(100.0 * (rx_79 - rx_14) / rx_14),
            "load_now_shift_m7_9_vs_m1_4_pct": float(100.0 * (ln_79 - ln_14) / ln_14),
            "pearson_r_roll24_mean_vs_max": r_mean_max,
        }
    return out


def main() -> None:
    _setup_matplotlib()
    df_hourly = pd.read_parquet(HOURLY_PARQUET_PATH)
    holdout_split = make_holdout_split(df_hourly.index, holdout_days=60, max_horizon=24)
    cv_splits = make_expanding_cv_splits(df_hourly.index, holdout_split, n_folds=4, val_days=30, max_horizon=24)
    validate_splits(cv_splits, holdout_split, max_horizon=24)

    df_dev = df_hourly.loc[df_hourly.index < holdout_split.val_start].copy()
    assert df_dev.index.max() < holdout_split.val_start, "Rò rỉ biên Holdout Test vào df_dev!"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    dev_start = df_dev.index.min()
    dev_end = df_dev.index.max()
    scope_txt = (
        f"Phạm vi Development (chuẩn mean, không chạm Holdout Test): "
        f"{dev_start:%d/%m/%Y %H:%M} – {dev_end:%d/%m/%Y %H:%M} ({len(df_dev):,} giờ)"
    )

    splits_summary = []
    for s in [*cv_splits, holdout_split]:
        n_train = int(((df_hourly.index >= s.train_start) & (df_hourly.index <= s.train_end)).sum())
        n_eval = int(((df_hourly.index >= s.val_start) & (df_hourly.index <= s.val_end)).sum())
        gap_h = int((s.val_start - s.train_end).total_seconds() // 3600)
        splits_summary.append(
            {
                "name": s.name,
                "train_start": str(s.train_start),
                "train_end": str(s.train_end),
                "gap_hours": gap_h,
                "val_start": str(s.val_start),
                "val_end": str(s.val_end),
                "n_train_hours": n_train,
                "n_eval_hours": n_eval,
            }
        )

    hourly_profile = _plot_01_hourly_zones(df_dev, scope_txt, OUT_DIR)
    day_of_week = _plot_02_weekday_weekend(df_dev, scope_txt, OUT_DIR)
    temp_load = _plot_03_temp_load(df_dev, scope_txt, OUT_DIR)
    steepest_ramp = _plot_04_ramp_window(df_dev, scope_txt, OUT_DIR)
    wind_anomaly = _compute_wind_speed_anomaly(df_dev)
    roll24_stats = _compute_roll24_stats(df_dev)
    desc_full = _compute_descriptive_stats(df_hourly)
    desc_dev = _compute_descriptive_stats(df_dev)

    metrics = {
        "dev_period": {
            "dev_start": str(dev_start),
            "dev_end": str(dev_end),
            "n_hours_dev": int(len(df_dev)),
            "total_hours_hourly_clean": int(len(df_hourly)),
            "holdout_val_start": str(holdout_split.val_start),
        },
        "splits_summary": splits_summary,
        "hourly_clean_descriptive": desc_full,
        "dev_descriptive": desc_dev,
        "hourly_profile": hourly_profile,
        "day_of_week": day_of_week,
        "temp_load_14h_slopes": temp_load,
        "wind_speed_anomaly": wind_anomaly,
        "roll24_seasonal_and_corr": roll24_stats,
        "steepest_ramp_zone1": steepest_ramp,
    }

    metrics_path = OUT_DIR / "eda_dev_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved 4 EDA figures and metrics to: {OUT_DIR}")


if __name__ == "__main__":
    main()
