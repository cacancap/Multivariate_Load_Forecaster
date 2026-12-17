"""Role E: Interactive 3-tab Streamlit Demo for Tetouan 24-hour Load Forecasting (9 Configurations)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from load_forecaster.tetouan import ZONES, ZONE_LABELS

EXP_DIR = ROOT / "outputs/tetouan_exp_9modes"

ALL_9_MODELS = [
    "ridge_cd1",
    "ridge_cd2",
    "ridge_cd3",
    "rf_cd1",
    "rf_cd2",
    "rf_cd3",
    "svr_cd1",
    "svr_cd2",
    "svr_cd3",
]

MODEL_SHORT = {
    "ridge_cd1": "Ridge · CĐ1",
    "ridge_cd2": "Ridge · CĐ2",
    "ridge_cd3": "Ridge · CĐ3",
    "rf_cd1": "RF · CĐ1",
    "rf_cd2": "RF · CĐ2",
    "rf_cd3": "RF · CĐ3",
    "svr_cd1": "SVR · CĐ1",
    "svr_cd2": "SVR · CĐ2",
    "svr_cd3": "SVR · CĐ3",
    "day_prior": "Hôm trước",
    "week_prior": "Tuần trước",
}

MODEL_META = {
    "ridge_cd1": {
        "family": "Ridge",
        "mode": "CĐ1 (Thô)",
        "target": "Trực tiếp y",
        "dims": "15 → 15",
        "desc": "15 đặc trưng thô + StandardScaler toàn bộ X",
    },
    "ridge_cd2": {
        "family": "Ridge",
        "mode": "CĐ2 (Phần dư)",
        "target": "Phần dư Δy",
        "dims": "10 → 78",
        "desc": "OneHot(target_hour, drop='first') + 46 tương tác CN/T2 × giờ + StandardScaler",
    },
    "ridge_cd3": {
        "family": "Ridge",
        "mode": "CĐ3 (Phần dư + Thời tiết)",
        "target": "Phần dư Δy",
        "dims": "15 → 83",
        "desc": "Giống CĐ2 + 5 biến thời tiết T-1h (gồm cooling_deg)",
    },
    "rf_cd1": {
        "family": "Random Forest",
        "mode": "CĐ1 (Thô)",
        "target": "Trực tiếp y",
        "dims": "15 → 15",
        "desc": "15 đặc trưng thô, thang đo gốc",
    },
    "rf_cd2": {
        "family": "Random Forest",
        "mode": "CĐ2 (Phần dư)",
        "target": "Phần dư Δy",
        "dims": "12 → 12",
        "desc": "target_hour nguyên 0..23 + độ dốc load_diff_1h/24h + cờ CN/T2",
    },
    "rf_cd3": {
        "family": "Random Forest",
        "mode": "CĐ3 (Phần dư + Thời tiết)",
        "target": "Phần dư Δy",
        "dims": "16 → 16",
        "desc": "Giống CĐ2 + 4 biến thời tiết T-1h thang đo gốc",
    },
    "svr_cd1": {
        "family": "SVR (RBF)",
        "mode": "CĐ1 (Thô)",
        "target": "Trực tiếp y",
        "dims": "15 → 15",
        "desc": "15 đặc trưng thô + StandardScaler(X) + StandardScaler(y)",
    },
    "svr_cd2": {
        "family": "SVR (RBF)",
        "mode": "CĐ2 (Phần dư)",
        "target": "Phần dư Δy",
        "dims": "13 → 13",
        "desc": "Fourier bậc 1 (hour_sin/cos) + độ dốc + cờ + StandardScaler(X, Δy)",
    },
    "svr_cd3": {
        "family": "SVR (RBF)",
        "mode": "CĐ3 (Phần dư + Thời tiết)",
        "target": "Phần dư Δy",
        "dims": "17 → 17",
        "desc": "Giống CĐ2 + 4 biến thời tiết T-1h chuẩn hóa",
    },
}

SERIES_COLORS = {
    "Thực đo": "#0f172a",
    "Ridge · CĐ1": "#14b8a6",
    "Ridge · CĐ2": "#0f766e",
    "Ridge · CĐ3": "#16a34a",
    "RF · CĐ1": "#60a5fa",
    "RF · CĐ2": "#2563eb",
    "RF · CĐ3": "#1e3a8a",
    "SVR · CĐ1": "#f59e0b",
    "SVR · CĐ2": "#7c3aed",
    "SVR · CĐ3": "#c026d3",
    "Hôm trước": "#64748b",
    "Tuần trước": "#db2777",
}

WEEKDAY_VI = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        .hero-banner {
            background: linear-gradient(120deg, #0f4c3f 0%, #176a59 55%, #1e7f6b 100%);
            padding: 1.25rem 1.5rem;
            border-radius: 14px;
            color: #ffffff;
            margin-bottom: 1rem;
            box-shadow: 0 4px 14px rgba(15, 76, 63, 0.14);
        }
        .hero-banner h1 {
            margin: 0;
            font-size: 1.65rem;
            font-weight: 700;
            letter-spacing: -0.01em;
            color: #ffffff;
        }
        .hero-sub {
            margin-top: 0.35rem;
            font-size: 0.92rem;
            color: #d1fae5;
        }
        .pill-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            margin-top: 0.75rem;
        }
        .pill {
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid rgba(255, 255, 255, 0.25);
            border-radius: 999px;
            padding: 0.2rem 0.7rem;
            font-size: 0.78rem;
            color: #ecfdf5;
            font-weight: 500;
        }
        div[data-testid="stMetric"] {
            background-color: #f8fafc;
            border: 1px solid #e2e8f0;
            border-left: 4px solid #176a59;
            padding: 0.75rem 0.9rem;
            border-radius: 10px;
        }
        .encoding-box {
            background: #f0fdfa;
            border: 1px solid #99f6e4;
            border-left: 4px solid #0d9488;
            border-radius: 10px;
            padding: 0.7rem 1rem;
            margin-bottom: 0.85rem;
            font-size: 0.88rem;
            color: #134e4a;
        }
        .eda-note {
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 8px;
            padding: 0.55rem 0.8rem;
            font-size: 0.84rem;
            color: #334155;
            margin-bottom: 1rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _latest_run(zone: str) -> Path | None:
    base = ROOT / "outputs/tetouan" / zone / "full"
    latest = base / "latest.txt"
    if not latest.is_file():
        return None
    d = base / latest.read_text(encoding="utf-8").strip()
    return d if d.is_dir() else None


@st.cache_data
def _load_observations() -> pd.DataFrame:
    return pd.read_parquet(ROOT / "data/tetouan/observations.parquet")


@st.cache_data
def _load_test_predictions(zone: str) -> pd.DataFrame:
    df = pd.read_parquet(EXP_DIR / f"test_predictions_{zone}.parquet")
    df["origin_time"] = pd.to_datetime(df["origin_time"])
    df["target_time"] = pd.to_datetime(df["target_time"])
    return df.sort_values(["origin_time", "horizon"]).reset_index(drop=True)


@st.cache_data
def _load_json(path_str: str) -> dict:
    p = Path(path_str)
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


@st.cache_data
def _load_csv(path_str: str) -> pd.DataFrame:
    p = Path(path_str)
    if not p.is_file():
        return pd.DataFrame()
    return pd.read_csv(p)


def _find_preset_origins(preds_df: pd.DataFrame) -> tuple[list[str], dict[str, pd.Timestamp]]:
    avail = pd.DatetimeIndex(preds_df["origin_time"].drop_duplicates().sort_values())
    if avail.empty:
        return ["Tùy chỉnh ngày/giờ"], {}

    def _nearest(ts: pd.Timestamp) -> pd.Timestamp:
        idx = int(np.argmin(np.abs((avail - ts).total_seconds())))
        return avail[idx]

    # Peak load window & steepest day_prior failure window on Test
    peak_row = preds_df.loc[preds_df["y_true"].idxmax()]
    peak_origin = pd.Timestamp(peak_row["origin_time"])

    tmp = preds_df[["origin_time", "y_true", "day_prior"]].copy()
    tmp["day_ape"] = np.abs(tmp["y_true"] - tmp["day_prior"]) / tmp["y_true"]
    stress_origin = pd.Timestamp(tmp.groupby("origin_time")["day_ape"].mean().idxmax())

    presets = {
        "Mặc định (01/12 12:00)": _nearest(pd.Timestamp("2017-12-01 12:00:00")),
        "Chuyển CN → Thứ 2 (19/11 12:00)": _nearest(pd.Timestamp("2017-11-19 12:00:00")),
        f"Ca giờ đỉnh cao nhất ({peak_origin:%d/%m %H:%M})": peak_origin,
        f"Ca biến động mạnh / day_prior sai nặng ({stress_origin:%d/%m %H:%M})": stress_origin,
    }
    options = [*presets.keys(), "Tùy chỉnh ngày/giờ"]
    return options, presets


def _snap_origin(target_ts: pd.Timestamp, avail_origins: pd.DatetimeIndex) -> pd.Timestamp:
    idx = int(np.argmin(np.abs((avail_origins - target_ts).total_seconds())))
    return avail_origins[idx]


def _build_forecast_chart(
    plot_df: pd.DataFrame,
    series_names: list[str],
    peak_target: pd.Timestamp | None,
) -> alt.Chart:
    melted = plot_df.melt(
        id_vars=["horizon", "target_time", "time_label", "weekday"],
        value_vars=series_names,
        var_name="Đường",
        value_name="Phụ tải",
    ).dropna(subset=["Phụ tải"])

    domain = [s for s in series_names if s in SERIES_COLORS] + [
        s for s in series_names if s not in SERIES_COLORS
    ]
    range_colors = [SERIES_COLORS.get(s, "#475569") for s in domain]

    melted["dash_style"] = melted["Đường"].map(
        lambda x: "dashed" if x == "Thực đo" else ("dotted" if x in {"Hôm trước", "Tuần trước"} else "solid")
    )

    base = alt.Chart(melted).encode(
        x=alt.X(
            "target_time:T",
            title="Giờ đích dự báo (HH:00)",
            axis=alt.Axis(format="%H:%M\n%d/%m", labelAngle=0, tickCount=8),
        ),
        y=alt.Y("Phụ tải:Q", title="Phụ tải điện (đơn vị nguồn)", scale=alt.Scale(zero=False)),
        color=alt.Color(
            "Đường:N",
            scale=alt.Scale(domain=domain, range=range_colors),
            legend=alt.Legend(orient="top", title=None, columns=4),
        ),
        strokeDash=alt.StrokeDash(
            "dash_style:N",
            scale=alt.Scale(
                domain=["solid", "dashed", "dotted"],
                range=[[1, 0], [6, 3], [2, 3]],
            ),
            legend=None,
        ),
        tooltip=[
            alt.Tooltip("horizon:Q", title="Bước (h)"),
            alt.Tooltip("time_label:N", title="Giờ đích"),
            alt.Tooltip("weekday:N", title="Thứ"),
            alt.Tooltip("Đường:N", title="Chuỗi"),
            alt.Tooltip("Phụ tải:Q", title="Phụ tải", format=",.2f"),
        ],
    )

    chart = base.mark_line(strokeWidth=2.4) + base.mark_point(size=42, filled=True)
    if peak_target is not None:
        peak_rule = (
            alt.Chart(pd.DataFrame({"peak_time": [peak_target], "note": ["Đỉnh thực tế 24h"]}))
            .mark_rule(color="#dc2626", strokeDash=[4, 4], strokeWidth=1.5)
            .encode(x="peak_time:T", tooltip=[alt.Tooltip("note:N", title="Mốc")])
        )
        chart = chart + peak_rule

    return chart.properties(height=390).interactive()


def main() -> None:
    st.set_page_config(
        page_title="IT3190 · Dự báo phụ tải Tetouan 24 giờ (9 chế độ)",
        page_icon="⚡",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _inject_styles()

    st.markdown(
        """
        <div class="hero-banner">
            <h1>⚡ Dự báo phụ tải điện đa bước 24 giờ — Thành phố Tetouan</h1>
            <div class="hero-sub">
                Thực nghiệm đối chứng 9 cấu hình (Ridge · Random Forest · SVR × 3 chế độ CĐ1/CĐ2/CĐ3) và học phần dư
            </div>
            <div class="pill-row">
                <span class="pill">3 Khu vực: Zone 1 · Zone 2 · Zone 3</span>
                <span class="pill">CĐ1: Thô · CĐ2: Phần dư + Đặc trưng riêng · CĐ3: + Thời tiết T-1h</span>
                <span class="pill">Embargo chuỗi thời gian ≥ 24h</span>
                <span class="pill">1.724 cửa sổ Test (98,63%)</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    obs_path = ROOT / "data/tetouan/observations.parquet"
    sel_path = EXP_DIR / "selection_9modes.json"
    if not obs_path.is_file() or not sel_path.is_file():
        st.error("Chưa tìm thấy dữ liệu hoặc kết quả `outputs/tetouan_exp_9modes/`. Hãy chạy `scripts/experiment_9modes.py` trước.")
        return

    obs = _load_observations()
    selection_all = _load_json(str(sel_path))
    avail_zones = [z for z in ZONES if (EXP_DIR / f"test_predictions_{z}.parquet").is_file()]
    if not avail_zones:
        st.warning("Chưa có tệp `test_predictions_{zone}.parquet` trong `outputs/tetouan_exp_9modes/`.")
        return

    with st.sidebar:
        st.header("⚙️ Cấu hình Live Demo (9 mô hình)")
        zone = st.selectbox("Chọn khu vực (Zone)", avail_zones, format_func=lambda z: ZONE_LABELS[z])
        preds_df = _load_test_predictions(zone)
        zone_cfgs = selection_all.get(zone, {}).get("configs", {})

        # Validation selection picks ridge_cd2 across all 3 zones per <0.1 pp rule
        best_model = "ridge_cd2"

        def _fmt_model(m: str) -> str:
            cv = zone_cfgs.get(m, {}).get("cv_mape")
            cv_txt = f" · CV {cv:.2f}%" if cv is not None else ""
            tag = " ★ Khóa theo CV" if m == best_model else ""
            return f"{MODEL_SHORT[m]}{cv_txt}{tag}"

        model = st.selectbox(
            "Chọn 1 mô hình chính (trong 9 cấu hình)",
            ALL_9_MODELS,
            index=ALL_9_MODELS.index(best_model),
            format_func=_fmt_model,
        )

        st.divider()
        st.subheader("🕒 Thời điểm phát hành (T)")
        avail_origins = pd.DatetimeIndex(preds_df["origin_time"].drop_duplicates().sort_values())
        preset_options, preset_origins = _find_preset_origins(preds_df)
        preset = st.selectbox("Chọn nhanh kịch bản Test", preset_options, index=0)

        if preset != "Tùy chỉnh ngày/giờ":
            origin = preset_origins[preset]
            st.caption(f"Đang cố định ở mốc kịch bản: `{origin:%d/%m/%Y %H:%M}`")
        else:
            valid_dates = pd.date_range(avail_origins.min().normalize(), avail_origins.max().normalize(), freq="D").date
            default_date = pd.Timestamp("2017-12-01").date()
            date_idx = list(valid_dates).index(default_date) if default_date in valid_dates else len(valid_dates) // 2
            chosen_date = st.date_input(
                "Ngày phát hành (tập Test)",
                value=valid_dates[date_idx],
                min_value=valid_dates[0],
                max_value=valid_dates[-1],
            )
            chosen_hour = st.slider("Giờ phát hành (T)", min_value=0, max_value=23, value=12)
            raw_origin = pd.Timestamp(chosen_date) + pd.Timedelta(hours=int(chosen_hour))
            origin = _snap_origin(raw_origin, avail_origins)
            if origin != raw_origin:
                st.caption(f"Khớp gần nhất sang cửa sổ Test hợp lệ: `{origin:%d/%m/%Y %H:%M}`")

        st.divider()
        st.subheader("📊 Lớp hiển thị biểu đồ")
        overlay_models = st.multiselect(
            "Thêm các mô hình khác để so sánh",
            [m for m in ALL_9_MODELS if m != model],
            default=[],
            format_func=lambda m: MODEL_SHORT[m],
        )
        show_week_prior = st.checkbox("Hiện đối chứng tuần trước", value=False)

        wx_time = origin - pd.Timedelta(hours=1)
        st.info(
            f"**Mốc phát hành (T):** {origin:%d/%m/%Y %H:%M} ({WEEKDAY_VI[origin.dayofweek]})\n\n"
            f"**Thời tiết mới nhất (T-1h):** {wx_time:%H:%M} · "
            f"Nhiệt độ `{obs.loc[wx_time, 'temperature']:.1f}°C` · "
            f"Độ ẩm `{obs.loc[wx_time, 'humidity']:.0f}%`"
        )

    tab1, tab2, tab3 = st.tabs([
        "1. Live Demo 24 giờ",
        "2. Kết quả 9 cấu hình & Thiết kế mô hình",
        "3. Khám phá dữ liệu (EDA) & Nguồn Việt Nam",
    ])

    # ==================== TAB 1: LIVE DEMO ====================
    with tab1:
        win = preds_df[preds_df["origin_time"] == origin].sort_values("horizon").reset_index(drop=True)
        targets = pd.DatetimeIndex(win["target_time"])
        y_pred = win[model].to_numpy(dtype=float)
        y_true = win["y_true"].to_numpy(dtype=float)
        day_prior = win["day_prior"].to_numpy(dtype=float)
        week_prior = win["week_prior"].to_numpy(dtype=float)

        meta = MODEL_META[model]
        wx_row = origin - pd.Timedelta(hours=1)
        has_sunday = bool((targets.dayofweek == 6).any())
        has_monday = bool((targets.dayofweek == 0).any())
        day_flags = []
        if has_sunday:
            day_flags.append("có giờ Chủ nhật (`is_sunday=1`)")
        if has_monday:
            day_flags.append("có giờ Thứ 2 (`is_monday=1`)")
        day_note = ", ".join(day_flags) if day_flags else "toàn ngày thường/Thứ 7"

        st.markdown(
            f"""
            <div class="encoding-box">
                <b>Cấu hình chính — {MODEL_SHORT[model]}</b> ({meta['mode']} · {meta['target']} · <code>{meta['dims']}</code> chiều):
                <code>{meta['desc']}</code><br/>
                <span style="color:#0f766e;">
                    Tải tại <b>T</b>: <b>{obs.loc[origin, zone]:,.1f}</b> ·
                    Thời tiết <b>T-1h</b>: <b>{obs.loc[wx_row, 'temperature']:.1f}°C</b>,
                    ẩm <b>{obs.loc[wx_row, 'humidity']:.0f}%</b>,
                    bức xạ <b>{obs.loc[wx_row, 'general_diffuse']:.1f}</b> · Cửa sổ {day_note}
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        valid_mask = np.isfinite(y_true)
        peak_target: pd.Timestamp | None = None
        if valid_mask.any():
            mae = float(np.mean(np.abs(y_pred[valid_mask] - y_true[valid_mask])))
            mape = float(np.mean(np.abs((y_pred[valid_mask] - y_true[valid_mask]) / y_true[valid_mask])) * 100)
            day_mae = float(np.mean(np.abs(day_prior[valid_mask] - y_true[valid_mask])))
            day_mape = float(np.mean(np.abs((day_prior[valid_mask] - y_true[valid_mask]) / y_true[valid_mask])) * 100)
            peak_idx = int(np.argmax(y_true))
            peak_target = targets[peak_idx]
            peak_err = float(y_pred[peak_idx] - y_true[peak_idx])
            win_hours = int(
                np.sum(np.abs(y_pred[valid_mask] - y_true[valid_mask]) < np.abs(day_prior[valid_mask] - y_true[valid_mask]))
            )

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("MAE cửa sổ 24h", f"{mae:,.1f}", delta=f"{mae - day_mae:+,.1f} vs hôm trước", delta_color="inverse")
            c2.metric("MAPE cửa sổ 24h", f"{mape:.2f}%", delta=f"{mape - day_mape:+.2f}% vs hôm trước", delta_color="inverse")
            c3.metric(
                f"Sai lệch giờ đỉnh (h={int(win['horizon'].iloc[peak_idx])})",
                f"{peak_err:+,.1f}",
                help=f"Đỉnh thực đạt {y_true[peak_idx]:,.1f} lúc {peak_target:%d/%m %H:%M}",
            )
            c4.metric("Số giờ thắng hôm trước", f"{win_hours} / {int(valid_mask.sum())} giờ")

        main_label = MODEL_SHORT[model]
        plot_data = {
            "horizon": win["horizon"],
            "target_time": targets,
            "time_label": targets.strftime("%d/%m %H:%M"),
            "weekday": [WEEKDAY_VI[d] for d in targets.dayofweek],
            main_label: y_pred,
            "Thực đo": y_true,
            "Hôm trước": day_prior,
        }
        series_order = [main_label, "Thực đo", "Hôm trước"]
        if show_week_prior:
            plot_data["Tuần trước"] = week_prior
            series_order.append("Tuần trước")

        for extra_m in overlay_models:
            extra_lbl = MODEL_SHORT[extra_m]
            plot_data[extra_lbl] = win[extra_m].to_numpy(dtype=float)
            series_order.append(extra_lbl)

        st.altair_chart(
            _build_forecast_chart(pd.DataFrame(plot_data), series_order, peak_target),
            width="stretch",
        )

        signed_err = y_pred - y_true
        pct_err = np.where(y_true != 0, np.abs(signed_err) / y_true * 100.0, np.nan)
        tbl_dict: dict[str, object] = {
            "Bước (h)": win["horizon"].astype(int),
            "Giờ đích": targets.strftime("%d/%m %H:%M"),
            "Thứ": [WEEKDAY_VI[d] for d in targets.dayofweek],
            f"Dự báo ({main_label})": np.round(y_pred, 2),
        }
        for extra_m in overlay_models:
            tbl_dict[MODEL_SHORT[extra_m]] = np.round(win[extra_m].to_numpy(dtype=float), 2)
        tbl_dict.update({
            "Thực đo": np.round(y_true, 2),
            "Hôm trước": np.round(day_prior, 2),
            "Tuần trước": np.round(week_prior, 2),
            "Sai lệch (±)": np.round(signed_err, 2),
            "Sai số (%)": np.round(pct_err, 2),
        })
        df_view = pd.DataFrame(tbl_dict)

        col_tbl_hdr, col_dl = st.columns([4, 1])
        col_tbl_hdr.subheader("Bảng dự báo chi tiết 24 bước")
        csv_bytes = df_view.to_csv(index=False).encode("utf-8-sig")
        col_dl.download_button(
            "⬇️ Tải CSV 24h",
            data=csv_bytes,
            file_name=f"forecast_{zone}_{model}_{origin:%Y%m%d_%H%M}.csv",
            mime="text/csv",
            width="stretch",
        )

        num_fmt = {
            f"Dự báo ({main_label})": st.column_config.NumberColumn(format="%,.1f"),
            "Thực đo": st.column_config.NumberColumn(format="%,.1f"),
            "Hôm trước": st.column_config.NumberColumn(format="%,.1f"),
            "Tuần trước": st.column_config.NumberColumn(format="%,.1f"),
            "Sai lệch (±)": st.column_config.NumberColumn(format="%+,.1f"),
            "Sai số (%)": st.column_config.NumberColumn(format="%.2f%%"),
        }
        for extra_m in overlay_models:
            num_fmt[MODEL_SHORT[extra_m]] = st.column_config.NumberColumn(format="%,.1f")

        st.dataframe(df_view, width="stretch", hide_index=True, column_config=num_fmt)

    # ==================== TAB 2: 9 MODES RESULTS & DESIGN ====================
    with tab2:
        summary_df = _load_csv(str(EXP_DIR / "summary_9modes.csv"))
        if not summary_df.empty:
            st.subheader("Hiệu năng tổng thể 9 cấu hình trên Tập Test (3 vùng)")
            k1, k2, k3 = st.columns(3)
            for col_k, z_key in zip([k1, k2, k3], ZONES):
                sub_z = summary_df[summary_df["zone"] == z_key].set_index("model")
                if "ridge_cd2" in sub_z.index and "day_prior" in sub_z.index:
                    r_mape = float(sub_z.loc["ridge_cd2", "mape_percent"])
                    d_mape = float(sub_z.loc["day_prior", "mape_percent"])
                    r_mae = float(sub_z.loc["ridge_cd2", "mae"])
                    col_k.metric(
                        f"{ZONE_LABELS[z_key]} · Ridge CĐ2 Test MAPE",
                        f"{r_mape:.2f}%",
                        delta=f"{r_mape - d_mape:+.2f}% vs hôm trước (MAE {r_mae:,.0f})",
                        delta_color="inverse",
                    )

            chart_df = summary_df.copy()
            chart_df["Vùng"] = chart_df["zone"].map(ZONE_LABELS)
            chart_df["Mô hình"] = chart_df["model"].map(lambda m: MODEL_SHORT.get(m, m))
            sort_order = [MODEL_SHORT[m] for m in [*ALL_9_MODELS, "day_prior", "week_prior"]]
            bar = (
                alt.Chart(chart_df)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("Mô hình:N", sort=sort_order, title=None),
                    y=alt.Y("mape_percent:Q", title="MAPE tập Test (%)"),
                    color=alt.Color(
                        "Mô hình:N",
                        scale=alt.Scale(
                            domain=sort_order,
                            range=[SERIES_COLORS[s] for s in sort_order],
                        ),
                        legend=None,
                    ),
                    column=alt.Column("Vùng:N", title=None),
                    tooltip=[
                        alt.Tooltip("Vùng:N"),
                        alt.Tooltip("Mô hình:N"),
                        alt.Tooltip("mape_percent:Q", title="MAPE (%)", format=".3f"),
                        alt.Tooltip("mae:Q", title="MAE", format=",.1f"),
                        alt.Tooltip("rmse:Q", title="RMSE", format=",.1f"),
                    ],
                )
                .properties(height=270)
            )
            st.altair_chart(bar, width="stretch")

            with st.expander("Xem bảng số liệu đầy đủ 9 cấu hình × 3 vùng (summary_9modes.csv)", expanded=False):
                disp_sum = pd.DataFrame({
                    "Vùng": summary_df["zone"].map(ZONE_LABELS),
                    "Cấu hình": summary_df["model"].map(lambda m: MODEL_SHORT.get(m, m)),
                    "Số cặp": summary_df["n"],
                    "Độ phủ (%)": (summary_df["coverage"] * 100).round(2),
                    "MAE": summary_df["mae"].round(2),
                    "RMSE": summary_df["rmse"].round(2),
                    "MAPE (%)": summary_df["mape_percent"].round(3),
                    "Lệch có dấu": summary_df["mean_signed_error"].round(2),
                    "Tỉ lệ thiếu (%)": (summary_df["under_prediction_rate"] * 100).round(1),
                })
                st.dataframe(disp_sum, width="stretch", hide_index=True)

        st.divider()
        st.subheader(f"Thiết kế đặc trưng & kết quả Validation 9 cấu hình ({ZONE_LABELS[zone]})")
        design_rows = []
        for m in ALL_9_MODELS:
            info = zone_cfgs.get(m, {})
            meta_m = MODEL_META[m]
            design_rows.append({
                "Cấu hình": MODEL_SHORT[m],
                "Chế độ": meta_m["mode"],
                "Biến mục tiêu": meta_m["target"],
                "Cột → Chiều": meta_m["dims"],
                "Tiền xử lý": meta_m["desc"],
                "CV MAPE (%)": round(float(info["cv_mape"]), 3) if "cv_mape" in info else None,
                "Thời gian CV (s)": round(float(info["cv_seconds"]), 2) if "cv_seconds" in info else None,
                "Trạng thái": "★ Khóa theo CV" if m == best_model else "Đối chiếu",
            })
        st.dataframe(pd.DataFrame(design_rows), width="stretch", hide_index=True)

        ab_val_df = _load_csv(str(EXP_DIR / "ablation_residual_vs_features_val.csv"))
        if not ab_val_df.empty:
            st.subheader("Ablation trên Validation: Tách bạch Học phần dư vs Thiết kế đặc trưng")
            disp_ab = pd.DataFrame({
                "Vùng": ab_val_df["zone"].map(ZONE_LABELS),
                "Họ mô hình": ab_val_df["family"].map({"ridge": "Ridge", "random_forest": "Random Forest"}),
                "CĐ1 gốc (%)": ab_val_df["cd1_mape"].round(3),
                "CĐ1 + Residual (%)": ab_val_df["cd1_res_mape"].round(3),
                "CĐ2 đầy đủ (%)": ab_val_df["cd2_mape"].round(3),
                "Δ Residual (đ.%)": ab_val_df["delta_residual_pp"].round(3),
                "Δ Đặc trưng (đ.%)": ab_val_df["delta_features_pp"].round(3),
                "Tỉ trọng Residual (%)": ab_val_df["share_residual_pct"].round(1),
                "Tỉ trọng Đặc trưng (%)": ab_val_df["share_features_pct"].round(1),
            })
            st.dataframe(disp_ab, width="stretch", hide_index=True)

        horiz_df = _load_csv(str(EXP_DIR / "horizons_zone1.csv"))
        if not horiz_df.empty:
            st.divider()
            st.subheader("Diễn biến sai số theo bước dự báo (h = 1..24) trên Test Zone 1")
            default_h_models = ["ridge_cd1", "ridge_cd2", "rf_cd2", "svr_cd2", "day_prior"]
            h_choices = [*ALL_9_MODELS, "day_prior", "week_prior"]
            selected_h_models = st.multiselect(
                "Chọn cấu hình hiển thị trên biểu đồ horizon",
                h_choices,
                default=default_h_models,
                format_func=lambda m: MODEL_SHORT[m],
            )
            if selected_h_models:
                h_sub = horiz_df[horiz_df["model"].isin(selected_h_models)].copy()
                h_sub["Chuỗi"] = h_sub["model"].map(MODEL_SHORT)
                h_domain = [MODEL_SHORT[m] for m in selected_h_models]
                h_chart = (
                    alt.Chart(h_sub)
                    .mark_line(point=True, strokeWidth=2.2)
                    .encode(
                        x=alt.X("horizon:Q", title="Bước dự báo (h = 1..24)", scale=alt.Scale(domain=[1, 24])),
                        y=alt.Y("mape_percent:Q", title="MAPE tập Test (%)"),
                        color=alt.Color(
                            "Chuỗi:N",
                            scale=alt.Scale(domain=h_domain, range=[SERIES_COLORS[s] for s in h_domain]),
                            legend=alt.Legend(orient="top", title=None, columns=5),
                        ),
                        tooltip=[
                            alt.Tooltip("horizon:Q", title="Bước (h)"),
                            alt.Tooltip("Chuỗi:N", title="Cấu hình"),
                            alt.Tooltip("mape_percent:Q", title="MAPE (%)", format=".3f"),
                            alt.Tooltip("mae:Q", title="MAE", format=",.1f"),
                        ],
                    )
                    .properties(height=300)
                    .interactive()
                )
                st.altair_chart(h_chart, width="stretch")

        col_s1, col_s2 = st.columns(2)
        crit_df = _load_csv(str(EXP_DIR / "critical_hours_9modes.csv"))
        if not crit_df.empty:
            with col_s1:
                st.subheader(f"Giờ đỉnh 24h & Tăng tải ≥ Q95 ({ZONE_LABELS[zone]})")
                crit_z = crit_df[crit_df["zone"] == zone].copy()
                disp_crit = pd.DataFrame({
                    "Tình huống": crit_z["event_type"].map({"peak_hour": "Đỉnh 24h", "ramp_hour": "Tăng mạnh Q95"}),
                    "Cấu hình": crit_z["model"].map(lambda m: MODEL_SHORT.get(m, m)),
                    "MAE": crit_z["mae"].round(1),
                    "Tỉ lệ thiếu (%)": (crit_z["under_prediction_rate"] * 100).round(1),
                    "Lệch đỉnh (h)": crit_z["peak_timing_abs_hours_mean"].round(2),
                })
                st.dataframe(disp_crit, width="stretch", hide_index=True)

        stress_df = _load_csv(str(EXP_DIR / "stress_test_3types.csv"))
        if not stress_df.empty:
            with col_s2:
                st.subheader(f"Stress-test 3 kiểu biến động mạnh ({ZONE_LABELS[zone]} · MAPE %)")
                st_z = stress_df[stress_df["zone"] == zone].pivot(
                    index="model", columns="stress_type", values="mape_percent"
                )
                order_idx = [m for m in [*ALL_9_MODELS, "day_prior", "week_prior"] if m in st_z.index]
                st_z = st_z.reindex(order_idx)
                disp_st = pd.DataFrame({
                    "Cấu hình": [MODEL_SHORT[m] for m in st_z.index],
                    "Kiểu 1 (>8% ngày)": st_z["high_day_diff_gt8pct"].round(3).to_numpy(),
                    "Kiểu 2 (Cả 2 >8%)": st_z["double_baseline_fail_gt8pct"].round(3).to_numpy(),
                    "Kiểu 3a (Sốc ≥Q95)": st_z["ramp_q95"].round(3).to_numpy(),
                    "Kiểu 3b (Top 10% 1h)": st_z["top10_abs_1h_volatility"].round(3).to_numpy(),
                })
                st.dataframe(disp_st, width="stretch", hide_index=True)

        run_dir = _latest_run(zone)
        ver = _load_json(str(run_dir / "verification.json")) if run_dir is not None else {}
        if ver:
            max_err = max(ver.get("max_abs_reload_error", {0: 0.0}).values())
            st.success(
                f"Kiểm chứng kỹ thuật ({ZONE_LABELS[zone]}): "
                f"`future_mutation_invariant = {ver.get('future_mutation_invariant')}` "
                f"({ver.get('future_mutation_checked_horizons')} bước) · "
                f"Sai số nạp lại `.joblib` tối đa = `{max_err:.2e}`"
            )

    # ==================== TAB 3: EDA & VN SOURCES ====================
    with tab3:
        eda_dir = ROOT / "reports/tetouan/eda"
        eda_sum = _load_json(str(eda_dir / "eda_summary.json"))
        audit_sum = _load_json(str(ROOT / "reports/tetouan/audit.json"))

        if audit_sum:
            a1, a2, a3, a4 = st.columns(4)
            a1.metric("Tổng bản ghi 10 phút", f"{audit_sum.get('rows', 0):,}")
            a2.metric("Lưới giờ tròn (HH:00)", f"{audit_sum.get('hourly_grid_size', 0):,}")
            a3.metric("Tập phát triển (EDA)", f"{eda_sum.get('hourly_rows_dev', 0):,} giờ")
            a4.metric("Mốc thiếu / trùng", f"{audit_sum.get('missing_ten_minute_timestamps', 0)} / {audit_sum.get('duplicate_rows_quarantined', 0)}")

        hyp_map = {item["figure"]: item for item in eda_sum.get("observations_and_hypotheses", [])}

        if eda_dir.is_dir():
            st.subheader("4 biểu đồ khai phá dữ liệu (chỉ dùng 80% phần phát triển)")
            pairs = [
                ("eda_hourly_zones.png", "1. Đường tải trung bình theo giờ của 3 vùng"),
                ("eda_weekday_weekend.png", "2. So sánh ngày thường vs cuối tuần"),
                ("eda_temp_load.png", "3. Quan hệ phụ tải – nhiệt độ (khung 14h & 20h)"),
                ("eda_ramp_window.png", "4. Cửa sổ 24h tăng tải mạnh nhất (26/03/2017)"),
            ]
            for row_idx in (0, 2):
                cols = st.columns(2)
                for col, (fname, cap) in zip(cols, pairs[row_idx : row_idx + 2]):
                    if (eda_dir / fname).is_file():
                        col.image(str(eda_dir / fname), caption=cap, width="stretch")
                        info = hyp_map.get(fname)
                        if info:
                            col.markdown(
                                f"<div class='eda-note'><b>Phát hiện:</b> {info['finding']}<br/>"
                                f"<b>Hàm ý đặc trưng:</b> {info['hypothesis']}</div>",
                                unsafe_allow_html=True,
                            )

        vn_doc = ROOT / "docs/KHAO_SAT_NGUON_VIET_NAM.md"
        if vn_doc.is_file():
            with st.expander("Khảo sát nguồn dữ liệu điện & thời tiết Việt Nam (Hà Nội, TP.HCM)", expanded=False):
                st.markdown(vn_doc.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
