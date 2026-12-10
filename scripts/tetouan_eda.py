#Khai phá dữ liệu Tetouan trên PHẦN PHÁT TRIỂN (không đọc phần kiểm thử).

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import eda_common
from eda_common import vn
from load_forecaster.acquisition import write_json
from load_forecaster.tetouan_data import LOAD_COLUMNS

ZONE_COLOR = {"zone1_load": "#2a78d6", "zone2_load": "#eb6834", "zone3_load": "#1baf7a"}
ZONE_NAME = {"zone1_load": "Zone 1", "zone2_load": "Zone 2", "zone3_load": "Zone 3"}
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
DEV_FRACTION = 0.8
FIXED_HOURS = [4, 14, 20]
RAMADAN = ("2017-05-27", "2017-06-27")  # [bắt đầu, kết thúc), ranh giới kiểm chứng ở ramadan_profile
THRESHOLD = 22  # ngưỡng nhiệt độ đọc từ Hình 4, kiểm tra bằng độ dốc hai phía

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "font.size": 9.5, "axes.titlesize": 10.5, "axes.titlecolor": INK,
    "legend.frameon": False, "lines.linewidth": 2,
})


def load_development(dev_end: str | None) -> tuple[pd.DataFrame, pd.Timestamp]:
    obs = pd.read_parquet(ROOT / "data/tetouan/observations.parquet")
    hourly = obs[obs.index.minute == 0]
    cut = pd.Timestamp(dev_end) if dev_end else hourly.index[int(len(hourly) * DEV_FRACTION)]
    return hourly[hourly.index < cut].copy(), cut


def caption(fig, scope: str, note: str, hypothesis: str) -> None:
    lines = [f"Phạm vi: {scope}", f"Nhận xét: {note}", f"Giả thuyết: {hypothesis}"]
    text = "\n".join(textwrap.fill(line, 150) for line in lines)
    fig.text(0.01, 0.01, text, ha="left", va="bottom", fontsize=8.5, color=MUTED, linespacing=1.5)


def scope_text(dev: pd.DataFrame, extra: str = "") -> str:
    start, end = dev.index.min(), dev.index.max()
    return (f"phần phát triển {start:%d/%m/%Y %H:%M} – {end:%d/%m/%Y %H:%M}, "
            f"{vn(len(dev))} giờ tròn (giá trị tại mốc HH:00){extra}. Đơn vị tải: đơn vị nguồn.")


def figure_overview(dev, out):
    columns = [*LOAD_COLUMNS, "temperature"]
    full_day = dev.zone1_load.resample("D").size() == 24  # ngày cuối bị cắt dở sẽ tạo cú tụt giả
    daily = dev[columns].resample("D").mean()[full_day]
    fig, axes = plt.subplots(2, 1, figsize=(13, 7.4), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    fig.subplots_adjust(top=0.92, bottom=0.18, left=0.07, right=0.98, hspace=0.12)
    for ax in axes:
        ax.axvspan(pd.Timestamp("2017-05-27"), pd.Timestamp("2017-06-27"), color=MUTED, alpha=0.1, linewidth=0)
        ax.axvline(pd.Timestamp("2017-04-20"), color=INK, linewidth=0.8, linestyle=":")
    for zone in LOAD_COLUMNS:
        axes[0].plot(daily.index, daily[zone], color=ZONE_COLOR[zone], linewidth=1.2, label=ZONE_NAME[zone])
    axes[0].set(ylabel="Tải trung bình ngày")
    axes[0].set_ylim(top=daily[LOAD_COLUMNS].max().max() * 1.15)
    axes[0].legend(loc="upper left", ncol=3)
    axes[0].annotate("Ramadan", (pd.Timestamp("2017-06-11"), 0.97), xycoords=("data", "axes fraction"),
                     ha="center", va="top", color=INK, fontsize=8.5)
    axes[0].annotate("Chuyển tải 20/04", (pd.Timestamp("2017-04-20"), 0.97), xycoords=("data", "axes fraction"),
                     xytext=(-4, 0), textcoords="offset points", ha="right", va="top", color=INK, fontsize=8.5)
    axes[1].plot(daily.index, daily.temperature, color=MUTED, linewidth=1.2)
    axes[1].set(ylabel="Nhiệt độ TB ngày")
    axes[1].xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%m/%Y"))
    fig.suptitle("Hình 1 · Toàn cảnh phần phát triển: tải ba vùng và nhiệt độ", x=0.01, ha="left",
                 fontsize=12, color=INK, fontweight="bold")
    monthly = dev[columns].resample("MS").mean()
    z3 = monthly.zone3_load
    top1, top2 = monthly.zone1_load.idxmax().month, monthly.zone2_load.idxmax().month
    summer = f"tháng {top1}" if top1 == top2 else f"tháng {top1} và tháng {top2}"
    caption(fig, scope_text(dev),
            f"Zone 1 và 2 cao nhất vào hè ({summer}); Zone 3 đạt đỉnh tháng {z3.idxmax().month} rồi giảm còn "
            f"{vn(z3.min() / z3.max() * 100)}% mức đỉnh vào tháng {z3.idxmin().month}.",
            "mức tải đổi theo mùa nên mô hình cần tải trễ gần để bám mức hiện tại; một năm dữ liệu chưa đủ "
            "để học quy luật mùa.")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return {"monthly_mean": {str(k.date()): v.round(1).to_dict() for k, v in monthly.iterrows()}}


def finish(fig, out, heading, scope, note, hypothesis) -> None:
    fig.suptitle(heading, x=0.01, ha="left", fontsize=12, color=INK, fontweight="bold")
    caption(fig, scope, note, hypothesis)
    fig.savefig(out, dpi=150)
    plt.close(fig)


def shared_figures(dev, out) -> dict:
    """Tháng × giờ, tương quan thời tiết, tự tương quan (code chung với bộ Việt Nam)."""
    weather = {zone: dev[eda_common.WEATHER] for zone in LOAD_COLUMNS}
    per_zone = lambda values, digits=2: ", ".join(
        f"{vn(values[z], digits)} (Z{i})" for i, z in enumerate(LOAD_COLUMNS, 1))

    fig, month = eda_common.figure_month_hour(dev, ZONE_NAME, "đơn vị nguồn", bottom_in=1.4)
    finish(fig, out / "eda_2_month_hour.png", "Hình 2 · Tải trung bình theo tháng và giờ trong ngày",
           scope_text(dev, "; tháng 10 chỉ gồm đến ngày 19"),
           "đỉnh tối xuất hiện ở mọi tháng nhưng giờ đỉnh và độ cao đổi theo mùa; tỉ số tháng cao nhất / thấp "
           f"nhất là {per_zone({z: month[z]['highest_to_lowest'] for z in LOAD_COLUMNS})}.",
           "đặc trưng giờ nên đi cùng thông tin mùa (tháng hoặc tải trễ gần), nhất là cho Zone 3.")

    fig, corr = eda_common.figure_correlation(dev, weather, ZONE_NAME, "", bottom_in=1.35)
    adjusted = corr["hour_of_day_removed"]
    column = lambda name: per_zone({z: adjusted[z][name] for z in LOAD_COLUMNS})
    finish(fig, out / "eda_5_correlation.png", "Hình 5 · Tương quan giữa tải và thời tiết (hệ số Pearson)",
           scope_text(dev, "; \"loại chu kỳ ngày\" = trừ trung bình theo giờ trước khi tính"),
           f"nhiệt độ liên hệ rõ nhất, r = {column('temperature')} sau khi loại chu kỳ ngày. Gió cũng có r = "
           f"{column('wind_speed')}, nhưng cột này nghi lỗi (chỉ hai mức, đổi theo mùa). Độ ẩm và bức xạ yếu.",
           "lợi ích của thời tiết chủ yếu đến từ nhiệt độ; r của gió nhiều khả năng phản ánh mùa, không phải gió.")

    fig, acf = eda_common.figure_autocorrelation(dev, ZONE_NAME, bottom_in=1.35)
    at = lambda lag: per_zone({z: acf[z]["all"][lag] for z in LOAD_COLUMNS})
    finish(fig, out / "eda_6_autocorrelation.png",
           "Hình 6 · Tự tương quan: tải hiện tại giống tải k giờ trước đến mức nào", scope_text(dev),
           f"đỉnh lặp lại mỗi 24 giờ. Trễ 24h: r = {at('24')}; trễ 168h: r = {at('168')}; trễ 12h gần 0 "
           "hoặc âm.",
           "tải cùng giờ hôm trước và tuần trước là đặc trưng mạnh. Trễ 1h tính từ giờ đích chỉ dùng được cho "
           "horizon 1; với horizon xa, B dùng tải mới nhất tại giờ phát hành.")
    return {"describe": eda_common.describe(dev, weather), "month_hour": month,
            "correlation": corr, "autocorrelation": acf}


def hourly_profile_stats(dev) -> dict:
    """Giờ đỉnh, giờ đáy và tỷ lệ đỉnh/đáy của đường tải điển hình (bảng, không vẽ hình)."""
    mean = dev.groupby(dev.index.hour)[LOAD_COLUMNS].mean()
    return {"peak_hour": mean.idxmax().to_dict(), "trough_hour": mean.idxmin().to_dict(),
            "peak_to_trough": (mean.max() / mean.min()).round(3).to_dict(),
            "shape": (mean / mean.mean()).round(3).to_dict()}


def figure_weekday_weekend(dev, out):
    day = dev.index.dayofweek
    groups = {"Thứ 2 – Thứ 6": day < 5, "Thứ 7": day == 5, "Chủ nhật": day == 6}
    styles = {"Thứ 2 – Thứ 6": "-", "Thứ 7": "--", "Chủ nhật": ":"}
    fig, axes = plt.subplots(1, 3, figsize=(13, 5.4), sharex=True)
    fig.subplots_adjust(bottom=0.29, top=0.85, wspace=0.22, left=0.06, right=0.98)
    relative = {}
    for ax, zone in zip(axes, LOAD_COLUMNS):
        base = dev[zone].mean()
        relative[zone] = {}
        for label, mask in groups.items():
            profile = dev.loc[mask, zone].groupby(dev.index[mask].hour).mean()
            ax.plot(profile.index, profile, color=ZONE_COLOR[zone], linestyle=styles[label], label=label)
            relative[zone][label] = round(float(dev.loc[mask, zone].mean() / base - 1), 4)
        ax.set(title=ZONE_NAME[zone], xlabel="Giờ trong ngày", xlim=(0, 23), xticks=range(0, 24, 6))
    axes[0].set_ylabel("Tải trung bình")
    handles = [plt.Line2D([], [], color=MUTED, linestyle=s, label=k) for k, s in styles.items()]
    fig.legend(handles=handles, loc="upper right", ncol=3, bbox_to_anchor=(0.98, 0.95))
    fig.suptitle("Hình 3 · Đường tải theo giờ: ngày thường so với cuối tuần", x=0.01, ha="left",
                 fontsize=12, color=INK, fontweight="bold")
    pct = lambda z, k: ("+" if relative[z][k] >= 0 else "") + vn(relative[z][k] * 100, 1) + "%"
    caption(fig, scope_text(dev),
            f"so với trung bình cả kỳ, Chủ nhật thay đổi {pct('zone1_load', 'Chủ nhật')} (Z1), "
            f"{pct('zone2_load', 'Chủ nhật')} (Z2), {pct('zone3_load', 'Chủ nhật')} (Z3); Thứ 7 chỉ "
            f"{pct('zone1_load', 'Thứ 7')} (Z1), {pct('zone2_load', 'Thứ 7')} (Z2). Chênh lệch nằm chủ yếu ở "
            "buổi sáng – trưa; đỉnh tối gần như giữ nguyên.",
            "cờ nhị phân \"cuối tuần\" (T7+CN) kém hơn mã hóa thứ trong tuần (hoặc cờ riêng Chủ nhật); "
            "đối chứng tuần trước sẽ tốt hơn đối chứng ngày trước vào Chủ nhật và Thứ 2.")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return relative


def figure_load_temperature(dev, out):
    fig, axes = plt.subplots(1, 3, figsize=(13, 5.4), sharex=True)
    fig.subplots_adjust(bottom=0.29, top=0.85, wspace=0.22, left=0.06, right=0.96)
    corr = {}
    bins = np.arange(0, 44, 3)
    for ax, hour in zip(axes, FIXED_HOURS):
        at_hour = dev[dev.index.hour == hour]
        corr[f"{hour:02d}:00"] = {}
        for zone in LOAD_COLUMNS:
            color = ZONE_COLOR[zone]
            ax.scatter(at_hour.temperature, at_hour[zone], s=9, color=color, alpha=0.25, linewidths=0)
            binned = at_hour.groupby(pd.cut(at_hour.temperature, bins), observed=True)
            centers = binned.temperature.mean()[binned.size() >= 5]
            means = binned[zone].mean()[binned.size() >= 5]
            r = at_hour[zone].corr(at_hour.temperature)
            corr[f"{hour:02d}:00"][zone] = round(float(r), 3)
            ax.plot(centers, means, color=color, marker="o", markersize=4,
                    label=f"{ZONE_NAME[zone]} (r = {vn(r, 2)})")
        ax.set(title=f"Lúc {hour:02d}:00", xlabel="Nhiệt độ (đơn vị nguồn, có thể là °C)")
        ax.legend(loc="upper left", fontsize=8.5)
    axes[0].set_ylabel("Tải")
    fig.suptitle("Hình 4 · Tải theo nhiệt độ tại cùng khung giờ (điểm: từng ngày; đường: trung bình theo khoảng 3°)",
                 x=0.01, ha="left", fontsize=12, color=INK, fontweight="bold")
    midday = dev[dev.index.hour == 14]
    cool, warm = midday[midday.temperature < THRESHOLD], midday[midday.temperature >= THRESHOLD]
    slopes = {z: [float(np.polyfit(part.temperature, part[z], 1)[0]) for part in (cool, warm)] for z in LOAD_COLUMNS}
    monthly = dev[["zone3_load", "temperature"]].resample("MS").mean()
    jul, sep = monthly.loc["2017-07-01"], monthly.loc["2017-09-01"]
    caption(fig, scope_text(dev, "; cố định giờ để loại ảnh hưởng của chu kỳ ngày"),
            f"quan hệ có ngưỡng: lúc 14:00, mỗi độ tăng thêm làm tải tăng {vn(slopes['zone1_load'][0])} (Z1) / "
            f"{vn(slopes['zone3_load'][0])} (Z3) khi dưới {THRESHOLD}°, nhưng {vn(slopes['zone1_load'][1])} / "
            f"{vn(slopes['zone3_load'][1])} khi từ {THRESHOLD}° trở lên. Mùa cũng gây nhiễu: Zone 3 tháng 7 trung "
            f"bình {vn(jul.zone3_load)} ở {jul.temperature:.0f}°, tháng 9 chỉ {vn(sep.zone3_load)} dù vẫn "
            f"{sep.temperature:.0f}°.",
            f"Ridge với nhiệt độ thô không bắt được ngưỡng – B thử thêm max(0, nhiệt độ − {THRESHOLD}); RF tự học được "
            "ngưỡng. Thời tiết có thể giúp Zone 3 nhiều nhất, nhưng đợt tăng tháng 7–8 có thể do dân số mùa hè chứ "
            "không chỉ do nhiệt (B/D kiểm tra bằng thí nghiệm có/không thời tiết).")
    fig.savefig(out, dpi=150)
    plt.close(fig)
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
    dev, cut = load_development(args.dev_end)
    out = ROOT / "reports/tetouan"
    out.mkdir(parents=True, exist_ok=True)
    summary = {
        "development": {"start": str(dev.index.min()), "end": str(dev.index.max()), "hours": len(dev),
                        "first_test_hour": str(cut), "source": "--dev-end" if args.dev_end else "80% mặc định"},
        "overview": figure_overview(dev, out / "eda_1_overview.png"),
        **shared_figures(dev, out),
        "hourly_profile": hourly_profile_stats(dev),
        "weekday_weekend": figure_weekday_weekend(dev, out / "eda_3_weekday_weekend.png"),
        "load_temperature": figure_load_temperature(dev, out / "eda_4_load_temperature.png"),
        "feature_groups": feature_group_r2(dev),
        "ramadan": ramadan_profile(dev),
    }
    write_json(out / "eda_summary.json", summary)
    print(f"Phần phát triển: {summary['development']['start']} -> {summary['development']['end']} "
          f"({len(dev):,} giờ; giờ test đầu tiên {cut}, nguồn: {summary['development']['source']})")
    print("Đã ghi 6 hình eda_*.png và eda_summary.json vào reports/tetouan/")


if __name__ == "__main__":
    main()
