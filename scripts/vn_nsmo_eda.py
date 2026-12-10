"""Khai phá dữ liệu ba miền Việt Nam trên PHẦN PHÁT TRIỂN (80% đầu, không đọc phần kiểm thử).
    python scripts/vn_nsmo_eda.py
Đầu ra: reports/vietnam/nsmo/eda_*.png và eda_summary.json
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import eda_common
from eda_common import vn
from load_forecaster.acquisition import write_json
from vn_nsmo_dataset import EVENTS

ZONES = ["zone1_load", "zone2_load", "zone3_load"]
NAME = {"zone1_load": "Miền Bắc", "zone2_load": "Miền Trung", "zone3_load": "Miền Nam"}
COLOR = {"zone1_load": "#2a78d6", "zone2_load": "#eb6834", "zone3_load": "#1baf7a"}
REGION = {"zone1_load": "mien_bac", "zone2_load": "mien_trung", "zone3_load": "mien_nam"}
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
FIXED_HOURS = [4, 14, 20]

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "font.size": 9.5, "axes.titlesize": 10.5, "axes.titlecolor": INK,
    "legend.frameon": False, "lines.linewidth": 2,
})


def title(fig, text: str, dev: pd.DataFrame) -> None:
    fig.suptitle(text, x=0.01, ha="left", fontsize=12, color=INK, fontweight="bold")
    fig.text(0.01, 0.01, f"Phần phát triển {dev.index.min():%d/%m/%Y %H:%M} – {dev.index.max():%d/%m/%Y %H:%M}, "
                         "giá trị tại mốc HH:00. Nguồn: NSMO; thời tiết ERA5 (Open-Meteo).",
             fontsize=8.5, color=MUTED)


def is_normal(dev: pd.DataFrame) -> pd.Series:
    return dev["event_id"].eq("")


TET_DAY_ONE = {2022: "2022-02-01", 2023: "2023-01-22", 2024: "2024-02-10", 2025: "2025-01-29"}  # mùng 1 Tết
YEAR_SHADE = {2022: 0.35, 2023: 0.6, 2024: 0.85, 2025: 1.0}  # năm càng mới, màu càng đậm


def shade(color: str, amount: float) -> tuple:
    """Trộn màu với trắng: amount = 1 giữ nguyên màu gốc, nhỏ hơn thì nhạt hơn."""
    base = np.array(matplotlib.colors.to_rgb(color))
    return tuple(1 - (1 - base) * amount)


def daily_table(dev) -> tuple[pd.DataFrame, pd.Series]:
    """Tải trung bình ngày (chỉ ngày đủ 24 giờ có số liệu ở cả ba miền) và cờ ngày bất thường."""
    complete = dev[ZONES].resample("D").count().min(axis=1) == 24
    daily = dev[ZONES].resample("D").mean()[complete]
    flagged = dev["event_id"].ne("").resample("D").max().astype(bool)[complete]
    return daily, flagged


def figure_overview(dev, out):
    daily, flagged = daily_table(dev)  # ngày cuối bị cắt dở hoặc thiếu giờ sẽ tạo điểm sai
    fig, axes = plt.subplots(3, 1, figsize=(13, 8), sharex=True)
    fig.subplots_adjust(top=0.93, bottom=0.07, left=0.07, right=0.98, hspace=0.22)
    for ax, zone in zip(axes, ZONES):
        ax.plot(daily.index, daily[zone], color=COLOR[zone], linewidth=1.2)
        ax.scatter(daily.index[flagged], daily[zone][flagged], s=12, color=INK, zorder=3,
                   label="Ngày lễ, bão, bất thường")
        ax.set(title=f"{NAME[zone]} – tải trung bình ngày (MW)")
    axes[0].legend(loc="upper left")
    axes[2].xaxis.set_major_formatter(mdates.DateFormatter("%m/%Y"))
    title(fig, "Hình 1 · Toàn cảnh phần phát triển", dev)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    monthly = dev[ZONES].resample("MS").mean()

    # Tăng trưởng giữa các năm: chỉ ngày thường, cùng khoảng 01/01 – ngày cuối của phần phát triển, nên không dính Tết.
    last = daily.index.max()
    growth = {}
    for year in sorted({d.year for d in daily.index})[1:]:
        for label, end in (("full_year", f"{year}-12-31"), ("same_window_as_last_year", last.replace(year=year))):
            this = daily.loc[f"{year}-01-01":end][~flagged.loc[f"{year}-01-01":end]]
            before = daily.loc[f"{year - 1}-01-01":str(pd.Timestamp(end).replace(year=year - 1).date())]
            before = before[~flagged.loc[before.index]]
            if label == "full_year" and (this.index.max() < pd.Timestamp(f"{year}-12-30") or len(before) < 300):
                continue
            growth.setdefault(label, {})[f"{year}_vs_{year - 1}"] = (this.mean() / before.mean() - 1).round(4).to_dict()
    return {"monthly_mean": {str(k.date()): v.round(0).to_dict() for k, v in monthly.iterrows()},
            "growth_normal_days": growth}


def hourly_profile_stats(dev) -> dict:
    """Giờ đỉnh, giờ đáy và tỷ lệ đỉnh/đáy của đường tải điển hình (bảng, không vẽ hình)."""
    normal = dev[is_normal(dev)]
    mean = normal.groupby(normal.index.hour)[ZONES].mean()
    return {"peak_hour": mean.idxmax().to_dict(), "trough_hour": mean.idxmin().to_dict(),
            "peak_to_trough": (mean.max() / mean.min()).round(3).to_dict(),
            "hourly_mean": mean.round(0).to_dict(orient="list")}


def weekday_stats(dev) -> dict:
    """Chênh của tải trung bình từng thứ so với trung bình chung, bỏ ngày gắn cờ (bảng, không vẽ hình)."""
    normal = dev[is_normal(dev)]
    base = normal[ZONES].mean()
    by_day = normal[ZONES].groupby(normal.index.dayofweek).mean() / base - 1
    return {zone: {str(day): round(float(by_day.loc[day, zone]), 4) for day in range(7)} for zone in ZONES}


def figure_hourly_by_day_type(dev, out):
    """Đường tải theo giờ của ngày thường, Thứ 7, Chủ nhật (bỏ ngày gắn cờ): hình dạng ngày + hiệu ứng cuối tuần."""
    normal = dev[is_normal(dev)]
    day = normal.index.dayofweek
    groups = {"Thứ 2 – Thứ 6": (day < 5, "-"), "Thứ 7": (day == 5, "--"), "Chủ nhật": (day == 6, ":")}
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.8))
    fig.subplots_adjust(bottom=0.16, top=0.82, wspace=0.22, left=0.06, right=0.98)
    relative = {}
    for ax, zone in zip(axes, ZONES):
        base = normal[zone].mean()
        relative[zone] = {}
        for label, (mask, style) in groups.items():
            profile = normal.loc[mask, zone].groupby(normal.index[mask].hour).mean()
            ax.plot(profile.index, profile, color=COLOR[zone], linestyle=style)
            relative[zone][label] = round(float(normal.loc[mask, zone].mean() / base - 1), 4)
        ax.set(title=f"{NAME[zone]} (MW)", xlabel="Giờ trong ngày", xlim=(0, 23), xticks=range(0, 24, 3))
    handles = [plt.Line2D([], [], color=MUTED, linestyle=s, label=k) for k, (_, s) in groups.items()]
    fig.legend(handles=handles, loc="upper right", ncol=3, bbox_to_anchor=(0.98, 0.95))
    title(fig, "Hình 2 · Đường tải theo giờ: ngày thường so với Thứ 7 và Chủ nhật (bỏ ngày lễ, bão, bất thường)", dev)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return relative


def figure_load_temperature(dev, temperature, out):
    normal = dev[is_normal(dev)]
    fig, axes = plt.subplots(3, 3, figsize=(13, 10), sharex="row")
    fig.subplots_adjust(top=0.92, bottom=0.07, left=0.07, right=0.98, hspace=0.34, wspace=0.2)
    stats = {}
    for row, zone in zip(axes, ZONES):
        stats[zone] = {}
        for ax, hour in zip(row, FIXED_HOURS):
            at = normal[normal.index.hour == hour]
            x, y = temperature[zone].reindex(at.index), at[zone]
            keep = x.notna() & y.notna()
            x, y = x[keep], y[keep]
            ax.scatter(x, y, s=7, color=COLOR[zone], alpha=0.3, linewidths=0)
            binned = pd.DataFrame({"x": x, "y": y}).groupby(pd.cut(x, np.arange(8, 42, 2)), observed=True)
            enough = binned.size() >= 5
            ax.plot(binned.x.mean()[enough], binned.y.mean()[enough], color=INK, marker="o", markersize=3, linewidth=1.4)
            r = float(x.corr(y))
            stats[zone][f"{hour:02d}:00"] = {"corr": round(r, 3)}
            ax.set(title=f"{NAME[zone]} lúc {hour:02d}:00 (r = {vn(r, 2)})", xlabel="Nhiệt độ (°C)")
        row[0].set_ylabel("Tải (MW)")
    title(fig, "Hình 3 · Tải theo nhiệt độ tại cùng khung giờ (đường đen: trung bình mỗi khoảng 2°C)", dev)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    for zone in ZONES:
        at = normal[normal.index.hour == 14]
        x, y = temperature[zone].reindex(at.index), at[zone]
        keep = x.notna() & y.notna()
        x, y = x[keep], y[keep]
        parts = [(x < 24), (x >= 24)]
        stats[zone]["slope_14h_mw_per_degree_below_above_24C"] = [
            round(float(np.polyfit(x[m], y[m], 1)[0])) if m.sum() >= 20 else None for m in parts]
    return stats


SEASONS = {"Đông (12–2)": (12, 1, 2), "Xuân (3–5)": (3, 4, 5), "Hè (6–8)": (6, 7, 8), "Thu (9–11)": (9, 10, 11)}


def figure_seasons(dev, temperature, out):
    """Chu kỳ mùa: tải và nhiệt độ trung bình từng tháng, mỗi năm một đường, chỉ lấy ngày thường."""
    normal = dev[ZONES].where(is_normal(dev))
    years = [y for y in sorted(set(dev.index.year)) if len(dev[dev.index.year == y]) >= 365 * 24 - 24]  # năm đủ
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.4), sharex=True)
    fig.subplots_adjust(top=0.91, bottom=0.14, left=0.07, right=0.98, hspace=0.18, wspace=0.22)
    stats = {"years": years, "index_by_month": {}, "profile_correlation_between_years": {}, "peak_hour_by_season": {}}
    for col, zone in enumerate(ZONES):
        monthly = normal[zone].groupby([normal.index.year, normal.index.month]).mean()
        temp = temperature[zone].groupby([temperature[zone].index.year, temperature[zone].index.month]).mean()
        index = {}
        for year in years:
            index[year] = monthly.loc[year] / monthly.loc[year].mean()
            style = {2022: ":", 2023: "--", 2024: "-"}.get(year, "-")
            axes[0, col].plot(index[year].index, index[year], color=shade(COLOR[zone], YEAR_SHADE[year]),
                              linestyle=style, marker="o", markersize=3.5, label=str(year))
            axes[1, col].plot(temp.loc[year].index, temp.loc[year], color=shade(MUTED, YEAR_SHADE[year]),
                              linestyle=style, marker="o", markersize=3.5, label=str(year))
        axes[0, col].axhline(1, color=MUTED, linewidth=0.8, linestyle=":")
        axes[0, col].set_title(f"{NAME[zone]} – tải tháng / tải trung bình cả năm")
        axes[1, col].set_title(f"{NAME[zone]} – nhiệt độ trung bình tháng (°C)")
        axes[1, col].set(xlabel="Tháng", xticks=range(1, 13))
        frame = pd.DataFrame(index)
        pairs = {f"{a}_vs_{b}": round(float(frame[a].corr(frame[b])), 3) for a, b in zip(years, years[1:])}
        stats["profile_correlation_between_years"][zone] = pairs
        stats["index_by_month"][zone] = {"mean_index": frame.mean(axis=1).round(3).to_dict(),
                                         "range_between_years_max": round(float((frame.max(axis=1) - frame.min(axis=1)).max()), 3)}
        stats["index_by_month"][zone]["corr_monthly_load_vs_temperature"] = round(float(
            frame.mean(axis=1).corr(temp.groupby(level=1).mean())), 3)
        stats["peak_hour_by_season"][zone] = {}
        for label, months in SEASONS.items():
            part = normal[zone][normal.index.month.isin(months)]
            by_hour = part.groupby(part.index.hour).mean()
            stats["peak_hour_by_season"][zone][label] = {"peak_hour": int(by_hour.idxmax()), "peak_mw": round(float(by_hour.max())),
                                                         "trough_hour": int(by_hour.idxmin()), "trough_mw": round(float(by_hour.min()))}
    for ax in axes[0]:  # chừa khoảng trống phía trên cho chú giải
        low, high = ax.get_ylim()
        ax.set_ylim(low, high + 0.12 * (high - low))
    axes[0, 0].legend(loc="upper left", ncol=3, fontsize=8.5)
    axes[0, 0].set_ylabel("Chỉ số mùa (1 = trung bình năm)")
    title(fig, f"Hình 6 · Chu kỳ mùa lặp lại theo năm (bỏ ngày lễ, bão, bất thường; chỉ vẽ năm đủ {years[0]}–{years[-1]})", dev)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return stats


def same_weekday_baseline(daily, flagged, day, region, radius=28):
    """Tải trung bình của các ngày thường cùng thứ trong +-radius ngày quanh `day` (bỏ ngày bị gắn cờ)."""
    window = daily.loc[day - pd.Timedelta(days=radius):day + pd.Timedelta(days=radius), region]
    keep = ~flagged.reindex(window.index) & (window.index.dayofweek == day.dayofweek) & (window.index != day)
    return window[keep].mean() if keep.sum() >= 2 else np.nan


def holiday_effects(daily, flagged):
    """Mỗi kỳ nghỉ lễ: tải trung bình ngày chênh bao nhiêu so với ngày thường cùng thứ lân cận. Chỉ kỳ nghỉ nằm trọn trong phần phát triển."""
    rows = []
    for name, start, end in EVENTS:
        kind = "tet" if name.startswith("tet_") else name.replace("holiday_", "")
        if kind not in {"tet", "newyear", "hung_kings", "30_4", "2_9"}:
            continue
        days = [d for d in pd.date_range(pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize() - pd.Timedelta(days=1))]
        if not days or days[0] not in daily.index or days[-1] not in daily.index:
            continue
        row = {"kind": kind, "year": days[0].year, "first_day": str(days[0].date()), "days": len(days)}
        for zone in ZONES:
            ratios = [daily.loc[d, zone] / same_weekday_baseline(daily, flagged, d, zone) - 1 for d in days]
            row[zone] = round(float(np.nanmean(ratios)), 4)
        rows.append(row)
    table = pd.DataFrame(rows)
    by_kind = {kind: {"years": [int(y) for y in part.year],
                      **{zone: {"mean": round(float(part[zone].mean()), 4), "min": round(float(part[zone].min()), 4),
                                "max": round(float(part[zone].max()), 4)} for zone in ZONES}}
               for kind, part in table.groupby("kind", sort=False)}
    return rows, by_kind


def tet_curves(daily, flagged, offsets=range(-14, 22)):
    """Tải mỗi ngày quanh Tết, tính theo mốc mùng 1, so với ngày thường cùng thứ cách Tết 15–35 ngày (hai phía)."""
    curves = {}
    for year, first in TET_DAY_ONE.items():
        first = pd.Timestamp(first)
        needed = [first + pd.Timedelta(days=int(o)) for o in offsets]
        if needed[-1] not in daily.index:
            continue
        outside = [first + pd.Timedelta(days=o) for o in list(range(-35, -14)) + list(range(15, 36))]
        base = daily.reindex(outside)[~flagged.reindex(outside).fillna(True).astype(bool)]
        curve = {}
        for zone in ZONES:
            values = []
            for d in needed:
                same = base[zone][base.index.dayofweek == d.dayofweek].dropna()
                values.append(daily.loc[d, zone] / same.mean() - 1 if len(same) >= 2 and d in daily.index else np.nan)
            curve[zone] = pd.Series(values, index=list(offsets))
        curves[year] = curve
    return curves


def figure_tet(dev, out):
    daily, flagged = daily_table(dev)
    curves = tet_curves(daily, flagged)
    fig, axes = plt.subplots(1, 3, figsize=(13, 5), sharey=True)
    fig.subplots_adjust(top=0.85, bottom=0.15, left=0.06, right=0.98, wspace=0.08)
    stats = {}
    for ax, zone in zip(axes, ZONES):
        ax.axhline(0, color=MUTED, linewidth=0.8, linestyle=":")
        ax.axvline(0, color=INK, linewidth=0.8)
        stats[zone] = {}
        for year, curve in curves.items():
            values = curve[zone] * 100
            style = {2022: ":", 2023: "--"}.get(year, "-")
            ax.plot(values.index, values, color=shade(COLOR[zone], YEAR_SHADE[year]), linestyle=style, label=str(year))
            stats[zone][str(year)] = {"lowest_pct": round(float(values.min()), 1), "lowest_day_offset": int(values.idxmin()),
                                      "first_day_pct": round(float(values.loc[0]), 1),
                                      "first_day_above_minus_10pct_for_3_days": next((int(o) for o in values.index if o > values.idxmin() and values.loc[o:o + 2].min() >= -10), None)}
        ax.set(title=NAME[zone], xlabel="Ngày so với mùng 1 Tết", xticks=range(-14, 22, 7))
    axes[0].set_ylabel("Chênh so với ngày thường cùng thứ (%)")
    axes[0].legend(loc="lower right", ncol=2)
    title(fig, "Hình 7 · Tải quanh Tết, mỗi năm một đường (0 = mùng 1; mốc so sánh: ngày thường cách Tết 15–35 ngày)", dev)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return stats


def feature_group_r2(dev, temperature) -> dict:
    """R² tích lũy theo nhóm đặc trưng, từng miền, chỉ giờ không gắn cờ (hàm chung ở eda_common)."""
    return {zone: eda_common.feature_group_r2(dev[zone], temperature[zone], is_normal(dev), hinge=24, with_year=True)
            for zone in ZONES}


def lag_baselines(dev) -> dict:
    """MAPE của hai đối chứng 'ngày trước' và 'tuần trước' trên phần phát triển (mốc tham chiếu độ khó)."""
    result = {}
    for zone in ZONES:
        y = dev[zone]
        result[zone] = {}
        for label, hours in (("day_prior", 24), ("week_prior", 168)):
            lag = y.shift(hours)
            keep = y.notna() & lag.notna()
            result[zone][label] = {"mape_all_percent": round(float(((lag - y).abs() / y)[keep].mean() * 100), 2),
                                   "mape_normal_days_percent": round(float(((lag - y).abs() / y)[keep & is_normal(dev)].mean() * 100), 2)}
    return result


def shared_figures(dev, tables, out) -> dict:
    """Tương quan thời tiết và tự tương quan (code chung với Tetouan)."""
    weather = {zone: tables[zone].loc[dev.index, eda_common.WEATHER] for zone in ZONES}
    normal = dev[ZONES].where(is_normal(dev))

    def finish(fig, name, heading):
        title(fig, heading, dev)
        fig.savefig(out / name, dpi=150)
        plt.close(fig)

    fig, corr = eda_common.figure_correlation(normal, weather, NAME, " (miền Bắc)")
    finish(fig, "eda_4_correlation.png", "Hình 4 · Tương quan giữa tải và thời tiết (bỏ ngày lễ, bão, bất thường)")
    fig, acf = eda_common.figure_autocorrelation(dev, NAME, normal=normal)
    finish(fig, "eda_5_autocorrelation.png", "Hình 5 · Tự tương quan: tải hiện tại giống tải k giờ trước đến mức nào")
    return {"describe": eda_common.describe(dev, weather), "correlation": corr, "autocorrelation": acf}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tables = {zone: pd.read_parquet(ROOT / f"data/vietnam/{REGION[zone]}/observations.parquet") for zone in ZONES}
    hourly = tables["zone1_load"]
    cut = hourly.index[len(hourly) * 4 // 5]  # cùng quy tắc 80/20 với phần chia tập của D
    dev = hourly[hourly.index < cut]
    temperature = {zone: tables[zone]["temperature"] for zone in ZONES}
    out = ROOT / "reports/vietnam/nsmo"
    out.mkdir(parents=True, exist_ok=True)
    daily, flagged = daily_table(dev)
    effects, effects_by_kind = holiday_effects(daily, flagged)
    summary = {
        "development": {"start": str(dev.index.min()), "end": str(dev.index.max()), "hours": len(dev),
                        "first_test_hour": str(cut)},
        "overview": figure_overview(dev, out / "eda_1_overview.png"),
        **shared_figures(dev, tables, out),
        "hourly_profile": hourly_profile_stats(dev),
        "weekday": weekday_stats(dev),
        "hourly_by_day_type": figure_hourly_by_day_type(dev, out / "eda_2_hourly_by_day_type.png"),
        "load_temperature": figure_load_temperature(dev, temperature, out / "eda_3_load_temperature.png"),
        "seasons": figure_seasons(dev, temperature, out / "eda_6_seasons.png"),
        "tet": figure_tet(dev, out / "eda_7_tet.png"),
        "feature_groups": feature_group_r2(dev, temperature),
        "lag_baselines": lag_baselines(dev),
        "holiday_effects": effects, "holiday_effects_by_kind": effects_by_kind,
    }
    write_json(out / "eda_summary.json", summary)
    print(f"Phần phát triển: {summary['development']}")
    print(f"Đã ghi hình và eda_summary.json vào {out}")


if __name__ == "__main__":
    main()
