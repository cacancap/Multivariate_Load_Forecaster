"""Khai phá dữ liệu Tetouan trên PHẦN PHÁT TRIỂN (không đọc số đo của phần kiểm thử).

Đầu vào : data/tetouan/observations.parquet (tạo bằng `python -m load_forecaster.tetouan_data all`)
Đầu ra  : 7 hình trong reports/tetouan/eda/ và reports/tetouan/eda_summary.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import eda_common
from load_forecaster.acquisition import write_json
from load_forecaster.tetouan_data import LOAD_COLUMNS

ZONE_COLOR = {"zone1_load": "#2a78d6", "zone2_load": "#eb6834", "zone3_load": "#1baf7a"}
ZONE_NAME = {"zone1_load": "Zone 1", "zone2_load": "Zone 2", "zone3_load": "Zone 3"}
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
DEV_FRACTION = 0.8
FIXED_HOURS = [4, 14, 20]
RAMADAN = ("2017-05-27", "2017-06-27")  # [bắt đầu, kết thúc), ranh giới kiểm chứng ở ramadan_profile
THRESHOLD = 22  # ngưỡng nhiệt độ đọc từ hình tải - nhiệt độ, kiểm tra bằng độ dốc hai phía
# Giờ đích của cửa sổ phát hành 12:00 Chủ nhật 26/03 (13:00 -> 12:00 hôm sau), chứa bước tăng 1 giờ lớn nhất
# (18h -> 19h, +12.280) và giờ day_prior sai nặng nhất (08:00 Thứ 2 27/03, lệch 6.177).
RAMP_WINDOW = ("2017-03-26 13:00", "2017-03-27 12:00")

plt.rcParams.update({
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "font.size": 10, "legend.frameon": False,
    "lines.linewidth": 2,
})


def load_development(dev_end: str | None) -> tuple[pd.DataFrame, pd.DataFrame, pd.Timestamp]:
    """Trả về (bảng giờ tròn, bảng 10 phút, giờ đầu tiên của phần kiểm thử), cả hai bảng đã cắt tại đó."""
    obs = pd.read_parquet(ROOT / "data/tetouan/observations.parquet")
    hourly = obs[obs.index.minute == 0]
    cut = pd.Timestamp(dev_end) if dev_end else hourly.index[int(len(hourly) * DEV_FRACTION)]
    return hourly[hourly.index < cut].copy(), obs[obs.index < cut].copy(), cut


def save(fig, path: Path) -> None:
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


# ---------------------------------------------------------------- 6 hình

def figure_hourly_zones(dev, path):
    """Đường tải trung bình theo giờ của 3 vùng, dải mờ là khoảng tứ phân vị 25-75%."""
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for zone in LOAD_COLUMNS:
        group = dev[zone].groupby(dev.index.hour)
        mean = group.mean()
        ax.plot(mean.index, mean, color=ZONE_COLOR[zone], label=ZONE_NAME[zone])
        ax.fill_between(mean.index, group.quantile(0.25), group.quantile(0.75), color=ZONE_COLOR[zone],
                        alpha=0.12, linewidth=0)
    ax.set(xlabel="Giờ trong ngày", ylabel="Phụ tải (đơn vị nguồn)", xticks=range(0, 24, 2), xlim=(0, 23))
    ax.legend(ncol=3, loc="upper left")
    save(fig, path)


def figure_weekday_weekend(dev, path):
    """Ngày thường, Thứ 7 và Chủ nhật, mỗi vùng một ô."""
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), sharex=True)
    day = dev.index.dayofweek
    groups = [("Thứ 2 – Thứ 6", day < 5, "-"), ("Thứ 7", day == 5, "--"), ("Chủ nhật", day == 6, ":")]
    for ax, zone in zip(axes, LOAD_COLUMNS):
        for label, mask, style in groups:
            profile = dev.loc[mask, zone].groupby(dev.index[mask].hour).mean()
            ax.plot(profile.index, profile, color=ZONE_COLOR[zone], linestyle=style, label=label)
        ax.set(title=ZONE_NAME[zone], xlabel="Giờ", xticks=range(0, 24, 6), xlim=(0, 23))
    axes[0].set_ylabel("Phụ tải trung bình")
    axes[0].legend(handles=[plt.Line2D([], [], color=MUTED, linestyle=s, label=k) for k, _, s in groups],
                   fontsize=8.5, loc="upper left")
    save(fig, path)


def figure_load_temperature(dev, path):
    """Tải theo nhiệt độ tại cùng khung giờ; đường là trung bình theo khoảng 3 độ (ít nhất 5 điểm)."""
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.9), sharex=True)
    bins = np.arange(0, 44, 3)
    for ax, hour in zip(axes, FIXED_HOURS):
        at_hour = dev[dev.index.hour == hour]
        for zone in LOAD_COLUMNS:
            ax.scatter(at_hour.temperature, at_hour[zone], s=8, color=ZONE_COLOR[zone], alpha=0.22, linewidths=0)
            binned = at_hour.groupby(pd.cut(at_hour.temperature, bins), observed=True)
            keep = binned.size() >= 5
            ax.plot(binned.temperature.mean()[keep], binned[zone].mean()[keep], color=ZONE_COLOR[zone],
                    marker="o", markersize=4, label=ZONE_NAME[zone])
        ax.axvline(THRESHOLD, color=INK, linewidth=0.8, linestyle=":")
        ax.set(title=f"Lúc {hour:02d}:00", xlabel="Nhiệt độ")
    axes[0].set_ylabel("Phụ tải")
    axes[0].legend(fontsize=8.5, loc="upper left")
    save(fig, path)


def figure_ramp_window(dev, path):
    """Một cửa sổ 24 giờ của Zone 1: thực đo so với đối chứng copy hôm trước."""
    window = slice(*RAMP_WINDOW)
    actual, prior = dev.zone1_load.loc[window], dev.zone1_load.shift(24).loc[window]
    fig, ax = plt.subplots(figsize=(10, 3.9))
    ax.plot(actual.index, actual, color=ZONE_COLOR["zone1_load"], marker="o", markersize=4, label="Thực đo")
    ax.plot(prior.index, prior, color=MUTED, linestyle="--", label="Copy hôm trước (day_prior)")
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d/%m %Hh"))
    ax.set_ylabel("Phụ tải Zone 1")
    ax.legend(loc="upper left")
    save(fig, path)


def figure_wind(obs, path):
    """Tốc độ gió theo thời gian và phân bố giá trị (mốc 10 phút)."""
    wind = obs.wind_speed
    fig, (left, right) = plt.subplots(1, 2, figsize=(12, 3.6), gridspec_kw={"width_ratios": [2.6, 1]})
    left.scatter(obs.index, wind, s=2, color=ZONE_COLOR["zone1_load"], linewidths=0)
    left.set_ylabel("wind_speed")
    left.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%m/%Y"))
    right.hist(wind, bins=np.arange(0, 7.25, 0.25), color=ZONE_COLOR["zone1_load"], edgecolor="white", linewidth=1)
    right.set(xlabel="wind_speed", ylabel="Số mốc 10 phút")
    save(fig, path)


def figure_year_coverage(cut, path):
    """Vị trí trong năm (year_cos, year_sin). Chỉ dùng lịch của phần kiểm thử, không đọc số đo nào."""
    days = pd.date_range("2017-01-01", "2017-12-30", freq="D")
    angle = 2 * np.pi * (days.dayofyear - 1) / 365
    later = days >= cut.normalize()
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.set_axisbelow(True)
    for mask, color, label in [(~later, "#2a78d6", f"Phát triển: 01/01 – {cut:%d/%m}"),
                               (later, "#eb6834", f"Kiểm thử: {cut:%d/%m} – 30/12")]:
        ax.scatter(np.cos(angle[mask]), np.sin(angle[mask]), s=26, color=color, linewidths=0, label=label)
    for month in range(1, 13):
        a = 2 * np.pi * (pd.Timestamp(2017, month, 1).dayofyear - 1) / 365
        ax.plot(np.cos(a), np.sin(a), marker="o", markersize=2.5, color=INK)
        ax.annotate(f"1/{month}", (1.14 * np.cos(a), 1.14 * np.sin(a)), ha="center", va="center",
                    fontsize=8.5, color=MUTED)
    ax.set(xlabel="year_cos", ylabel="year_sin", xlim=(-1.3, 1.3), ylim=(-1.3, 1.3), aspect="equal")
    ax.legend(loc="center left", bbox_to_anchor=(1.04, 0.5))
    save(fig, path)


def night_to_afternoon(dev):
    """Tải trung bình 0-3h chia cho tải trung bình 13-16h của từng ngày."""
    day = dev.index.normalize()
    night, noon = dev.index.hour.isin([0, 1, 2, 3]), dev.index.hour.isin([13, 14, 15, 16])
    return dev.loc[night, LOAD_COLUMNS].groupby(day[night]).mean() / dev.loc[noon, LOAD_COLUMNS].groupby(day[noon]).mean()


def figure_ramadan(dev, path):
    """Tỉ số tải đêm / chiều theo ngày; dải xám là Ramadan."""
    ratio = night_to_afternoon(dev).dropna()
    fig, ax = plt.subplots(figsize=(10, 3.9))
    ax.axvspan(pd.Timestamp(RAMADAN[0]), pd.Timestamp(RAMADAN[1]), color=MUTED, alpha=0.13, linewidth=0,
               label="Ramadan (27/05 – 26/06)")
    for zone in LOAD_COLUMNS:
        ax.plot(ratio.index, ratio[zone], color=ZONE_COLOR[zone], linewidth=1.3, label=ZONE_NAME[zone])
    ax.axhline(1, color=INK, linewidth=0.8, linestyle=":")
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%m/%Y"))
    ax.set_ylabel("Tải 0–3h / tải 13–16h")
    ax.set_ylim(top=ratio.max().max() * 1.18)
    ax.legend(ncol=4, loc="upper left", fontsize=8.5)
    save(fig, path)


# ---------------------------------------------------------------- số liệu cho eda_summary.json

def overview_stats(dev) -> dict:
    monthly = dev[[*LOAD_COLUMNS, "temperature"]].resample("MS").mean()
    return {"monthly_mean": {str(k.date()): v.round(1).to_dict() for k, v in monthly.iterrows()}}


def shared_stats(dev) -> dict:
    """Mô tả, tháng × giờ, tương quan, tự tương quan: lấy số từ hàm chung, bỏ hình kèm theo."""
    weather = {zone: dev[eda_common.WEATHER] for zone in LOAD_COLUMNS}
    with plt.rc_context():
        fig_month, month = eda_common.figure_month_hour(dev, ZONE_NAME, "đơn vị nguồn")
        fig_corr, corr = eda_common.figure_correlation(dev, weather, ZONE_NAME, "", remove_month=True)
        fig_acf, acf = eda_common.figure_autocorrelation(dev, ZONE_NAME)
        for fig in (fig_month, fig_corr, fig_acf):
            plt.close(fig)
    return {"describe": eda_common.describe(dev, weather), "month_hour": month,
            "correlation": corr, "autocorrelation": acf}


def hourly_profile_stats(dev) -> dict:
    """Giờ đỉnh, giờ đáy và tỷ lệ đỉnh/đáy của đường tải điển hình."""
    mean = dev.groupby(dev.index.hour)[LOAD_COLUMNS].mean()
    return {"peak_hour": mean.idxmax().to_dict(), "trough_hour": mean.idxmin().to_dict(),
            "peak_to_trough": (mean.max() / mean.min()).round(3).to_dict(),
            "shape": (mean / mean.mean()).round(3).to_dict()}


def weekday_weekend_stats(dev) -> dict:
    """Chênh lệch tải trung bình của từng nhóm ngày so với trung bình cả kỳ."""
    day = dev.index.dayofweek
    groups = {"Thứ 2 – Thứ 6": day < 5, "Thứ 7": day == 5, "Chủ nhật": day == 6}
    return {zone: {label: round(float(dev.loc[mask, zone].mean() / dev[zone].mean() - 1), 4)
                   for label, mask in groups.items()}
            for zone in LOAD_COLUMNS}


def load_temperature_stats(dev) -> dict:
    corr = {}
    for hour in FIXED_HOURS:
        at_hour = dev[dev.index.hour == hour]
        corr[f"{hour:02d}:00"] = {z: round(float(at_hour[z].corr(at_hour.temperature)), 3) for z in LOAD_COLUMNS}
    midday = dev[dev.index.hour == 14]
    cool, warm = midday[midday.temperature < THRESHOLD], midday[midday.temperature >= THRESHOLD]
    slopes = {z: [float(np.polyfit(part.temperature, part[z], 1)[0]) for part in (cool, warm)] for z in LOAD_COLUMNS}
    monthly = dev[["zone3_load", "temperature"]].resample("MS").mean()
    return {"corr_at_fixed_hour": corr, "threshold": THRESHOLD,
            "slope_per_degree_at_14h_below_above": {z: [round(a), round(b)] for z, (a, b) in slopes.items()},
            "zone3_monthly": {str(k.date()): [round(v.zone3_load), round(v.temperature, 1)]
                              for k, v in monthly.iterrows()}}


def ramadan_profile(dev, start=RAMADAN[0], end=RAMADAN[1]):
    """Ramadan + Eid 2017, ranh giới kiểm chứng bằng tỉ lệ tải 1-3h / 16-17h (nhảy 27/05, về lại 27/06)."""
    inside = (dev.index >= start) & (dev.index < end)
    ratio = (dev.loc[inside, "zone1_load"].groupby(dev.index[inside].hour).mean()
             / dev.loc[~inside, "zone1_load"].groupby(dev.index[~inside].hour).mean())
    return {"window": [start, end], "zone1_ratio_by_hour": ratio.round(3).to_dict()}


def ramadan_stats(dev) -> dict:
    """So sánh Ramadan với 30 ngày trước và sau; MAPE của cách chép tải hôm trước theo nhóm ngày."""
    day = dev.index.normalize()
    between = lambda a, b: (day >= a) & (day <= b)
    periods = {"30_ngay_truoc": ("2017-04-27", "2017-05-26"), "ramadan": ("2017-05-27", "2017-06-26"),
               "30_ngay_sau": ("2017-06-28", "2017-07-27")}
    night, noon = dev.index.hour.isin([0, 1, 2, 3]), dev.index.hour.isin([13, 14, 15, 16])
    table = {}
    for name, (a, b) in periods.items():
        inside = between(a, b)
        night_mean = dev.loc[inside & night, LOAD_COLUMNS].mean()
        table[name] = {"window": [a, b], "night_load": night_mean.round(1).to_dict(),
                       "night_to_afternoon": (night_mean / dev.loc[inside & noon, LOAD_COLUMNS].mean())
                       .round(3).to_dict()}
    ape = (dev[LOAD_COLUMNS] - dev[LOAD_COLUMNS].shift(24)).abs() / dev[LOAD_COLUMNS] * 100
    switch = day.isin(pd.to_datetime(["2017-05-27", "2017-06-27"]))
    groups = {"2_ngay_chuyen_pha": switch,
              "ramadan_con_lai": between("2017-05-28", "2017-06-26"),
              "ngoai_ramadan": (day >= "2017-01-02") & ~between("2017-05-27", "2017-06-27")}
    errors = {name: {"days": int(mask.sum() // 24), "all_hours": ape[mask].mean().round(2).to_dict(),
                     "hours_0_3": ape[mask & night].mean().round(2).to_dict()}
              for name, mask in groups.items()}
    return {"periods": table, "day_prior_mape": errors}


def feature_group_r2(dev) -> dict:
    """R² tích lũy theo nhóm đặc trưng, từng vùng, bỏ giờ chuyển tải 20–21/04 (hàm chung ở eda_common).
    Một năm dữ liệu nên không có nhóm "xu hướng (năm)"; thêm cờ Ramadan sau nhiệt độ."""
    start, end = RAMADAN
    ramadan = pd.Series((dev.index >= start) & (dev.index < end), index=dev.index)
    keep = dev["event_id"].eq("")
    return {zone: eda_common.feature_group_r2(dev[zone], dev["temperature"], keep, hinge=THRESHOLD,
                                              flag=ramadan, flag_name="Cờ Ramadan (27/05–26/06)")
            for zone in LOAD_COLUMNS}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dev-end", help="Giờ đầu tiên của phần kiểm thử (do D chốt). Mặc định: 80%% lưới giờ.")
    args = parser.parse_args(argv)
    dev, obs, cut = load_development(args.dev_end)
    report_dir = ROOT / "reports/tetouan"
    figure_dir = report_dir / "eda"
    figure_dir.mkdir(parents=True, exist_ok=True)

    figure_hourly_zones(dev, figure_dir / "eda_hourly_zones.png")
    figure_weekday_weekend(dev, figure_dir / "eda_weekday_weekend.png")
    figure_load_temperature(dev, figure_dir / "eda_temp_load.png")
    figure_ramp_window(dev, figure_dir / "eda_ramp_window.png")
    figure_wind(obs, figure_dir / "eda_wind.png")
    figure_year_coverage(cut, figure_dir / "eda_year_coverage.png")

    figure_ramadan(dev, figure_dir / "eda_ramadan.png")

    summary = {
        "development": {"start": str(dev.index.min()), "end": str(dev.index.max()), "hours": len(dev),
                        "first_test_hour": str(cut), "source": "--dev-end" if args.dev_end else "80% mặc định"},
        "overview": overview_stats(dev),
        **shared_stats(dev),
        "hourly_profile": hourly_profile_stats(dev),
        "weekday_weekend": weekday_weekend_stats(dev),
        "load_temperature": load_temperature_stats(dev),
        "feature_groups": feature_group_r2(dev),
        "ramadan": ramadan_profile(dev),
        "ramadan_compare": ramadan_stats(dev),
    }
    write_json(report_dir / "eda_summary.json", summary)
    print(f"Phần phát triển: {summary['development']['start']} -> {summary['development']['end']} "
          f"({len(dev):,} giờ; giờ test đầu tiên {cut}, nguồn: {summary['development']['source']})")
    print("Đã ghi 7 hình vào reports/tetouan/eda/ và eda_summary.json vào reports/tetouan/")


if __name__ == "__main__":
    main()
