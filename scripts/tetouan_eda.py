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

from load_forecaster.acquisition import write_json
from load_forecaster.tetouan_data import KNOWN_EVENTS, LOAD_COLUMNS

ZONE_COLOR = {"zone1_load": "#2a78d6", "zone2_load": "#eb6834", "zone3_load": "#1baf7a"}
ZONE_NAME = {"zone1_load": "Zone 1", "zone2_load": "Zone 2", "zone3_load": "Zone 3"}
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
DEV_FRACTION = 0.8
FIXED_HOURS = [4, 14, 20]
THRESHOLD = 22  # ngưỡng nhiệt độ đọc từ Hình 3, kiểm tra bằng độ dốc hai phía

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


WEEKDAY_VN = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]


def vn(value: float, decimals: int = 0) -> str:
    """Số kiểu Việt Nam: dấu chấm ngăn hàng nghìn, dấu phẩy thập phân."""
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def caption(fig, scope: str, note: str, hypothesis: str) -> None:
    lines = [f"Phạm vi: {scope}", f"Nhận xét: {note}", f"Giả thuyết: {hypothesis}"]
    text = "\n".join(textwrap.fill(line, 150) for line in lines)
    fig.text(0.01, 0.01, text, ha="left", va="bottom", fontsize=8.5, color=MUTED, linespacing=1.5)


def scope_text(dev: pd.DataFrame, extra: str = "") -> str:
    start, end = dev.index.min(), dev.index.max()
    return (f"phần phát triển {start:%d/%m/%Y %H:%M} – {end:%d/%m/%Y %H:%M}, "
            f"{vn(len(dev))} giờ tròn (giá trị tại mốc HH:00){extra}. Đơn vị tải: đơn vị nguồn.")


def figure_daily_profile(dev, out):
    by_hour = dev.groupby(dev.index.hour)[LOAD_COLUMNS]
    mean, q1, q3 = by_hour.mean(), by_hour.quantile(0.25), by_hour.quantile(0.75)
    shape = mean / mean.mean()
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.6))
    fig.subplots_adjust(bottom=0.27, top=0.88, wspace=0.18, left=0.07, right=0.98)
    for zone in LOAD_COLUMNS:
        color = ZONE_COLOR[zone]
        axes[0].fill_between(mean.index, q1[zone], q3[zone], color=color, alpha=0.15, linewidth=0)
        axes[0].plot(mean.index, mean[zone], color=color, label=ZONE_NAME[zone])
        axes[1].plot(shape.index, shape[zone], color=color, label=ZONE_NAME[zone])
    axes[0].set(title="Tải trung bình theo giờ (dải mờ: 25%–75%)", xlabel="Giờ trong ngày", ylabel="Tải")
    axes[1].axhline(1, color=MUTED, linewidth=0.8, linestyle=":")
    axes[1].set(title="Hình dạng: tải / trung bình ngày của chính vùng đó", xlabel="Giờ trong ngày",
                ylabel="Hệ số so với trung bình")
    for ax in axes:
        ax.set_xticks(range(0, 24, 3))
        ax.set_xlim(0, 23)
    axes[0].legend(loc="upper left")
    fig.suptitle("Hình 1 · Đường tải điển hình theo giờ của ba vùng", x=0.01, ha="left",
                 fontsize=12, color=INK, fontweight="bold")
    peak, trough = mean.idxmax(), mean.idxmin()
    ratio = mean.max() / mean.min()
    caption(fig, scope_text(dev),
            f"cả ba vùng cùng hình dạng: đáy lúc {trough['zone1_load']}–{trough['zone3_load']}h, "
            f"đỉnh lúc {peak['zone1_load']}h; đỉnh/đáy = {vn(ratio['zone1_load'], 2)} (Z1), "
            f"{vn(ratio['zone2_load'], 2)} (Z2), {vn(ratio['zone3_load'], 2)} (Z3). Dốc lên mạnh nhất là 18h→20h.",
            "giờ trong ngày của giờ đích là đặc trưng mạnh nhất; sai số lớn nhất sẽ rơi vào các horizon "
            "có giờ đích 18–21h (D kiểm tra bằng sai số theo giờ đích).")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return {"peak_hour": peak.to_dict(), "trough_hour": trough.to_dict(),
            "peak_to_trough": ratio.round(3).to_dict(), "shape": shape.round(3).to_dict()}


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
    fig.suptitle("Hình 2 · Tải ngày thường so với cuối tuần", x=0.01, ha="left",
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
    fig.suptitle("Hình 3 · Tải theo nhiệt độ tại cùng khung giờ (điểm: từng ngày; đường: trung bình theo khoảng 3°)",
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


def find_ramp_window(dev, zone="zone1_load", origin_hour=12):
    series = dev[zone]
    best = None
    for origin in series.index[series.index.hour == origin_hour]:
        window = series.reindex(pd.date_range(origin, periods=25, freq="h"))
        if window.isna().any():
            continue
        # Bỏ cửa sổ mà giờ đích hoặc đối chứng ngày trước (24 giờ trước) chạm sự kiện đã biết.
        first, last = origin - pd.Timedelta(hours=24), origin + pd.Timedelta(hours=24)
        if any(first < pd.Timestamp(e["end"]) and last >= pd.Timestamp(e["start"]) for e in KNOWN_EVENTS):
            continue
        rise = window.diff()
        if best is None or rise.max() > best[1]:
            best = (origin, float(rise.max()), rise.idxmax())
    return best


def figure_ramp_window(dev, out):
    zone = "zone1_load"
    origin, rise, ramp_end = find_ramp_window(dev, zone)
    targets = pd.date_range(origin, periods=25, freq="h")
    actual = dev[zone].reindex(targets)
    day_before = pd.Series(dev[zone].reindex(targets - pd.Timedelta(hours=24)).to_numpy(), index=targets)
    fig, ax = plt.subplots(figsize=(12, 5.6))
    fig.subplots_adjust(bottom=0.27, top=0.88, left=0.07, right=0.97)
    ax.axvspan(ramp_end - pd.Timedelta(hours=1), ramp_end, color=ZONE_COLOR[zone], alpha=0.12, linewidth=0)
    ax.plot(targets, day_before.to_numpy(), color=MUTED, linestyle="--", linewidth=1.5,
            label="Cùng giờ hôm trước (đối chứng ngày trước)")
    ax.plot(targets, actual.to_numpy(), color=ZONE_COLOR[zone], marker="o", markersize=5,
            label="Zone 1 thực đo")
    ax.axvline(origin, color=INK, linewidth=0.8)
    ax.annotate("Giờ phát hành", (origin, 1), xycoords=("data", "axes fraction"), xytext=(4, -12),
                textcoords="offset points", color=INK, fontsize=8.5)
    ax.annotate(f"+{vn(rise)} trong 1 giờ", (ramp_end - pd.Timedelta(minutes=30), actual[ramp_end]),
                xytext=(-8, 0), textcoords="offset points", ha="right", va="center", color=INK, fontsize=9)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d/%m\n%H:%M"))
    ax.set(ylabel="Tải", xlim=(targets[0] - pd.Timedelta(minutes=30), targets[-1] + pd.Timedelta(minutes=30)))
    ax.legend(loc="lower left")
    fig.suptitle(f"Hình 4 · Cửa sổ 24 giờ có tải tăng nhanh nhất: phát hành {origin:%H:%M %d/%m/%Y}",
                 x=0.01, ha="left", fontsize=12, color=INK, fontweight="bold")
    gap = actual - day_before
    worst = gap.iloc[1:].abs().idxmax()
    rise_before = day_before.diff()[ramp_end]
    caption(fig, "Zone 1, các cửa sổ phát hành lúc 12:00 trong phần phát triển, bỏ cửa sổ mà giờ đích hoặc "
                 "đối chứng ngày trước chạm sự kiện chuyển tải 20–21/04; chọn cửa sổ có bước tăng 1 giờ lớn nhất.",
            f"tải tăng {vn(rise)} trong giờ {ramp_end - pd.Timedelta(hours=1):%H:%M}→{ramp_end:%H:%M} "
            f"({WEEKDAY_VN[origin.dayofweek]} → {WEEKDAY_VN[worst.dayofweek]}). Hôm trước cùng giờ cũng tăng {vn(rise_before)} nên đối chứng ngày trước "
            f"bắt được dốc tối; nó sai nhiều nhất lúc {worst:%H:%M %d/%m} ({vn(abs(gap[worst]))}, "
            f"{'thấp' if gap[worst] > 0 else 'cao'} hơn thực đo).",
            "dốc tối là quy luật lặp lại hằng ngày nên dễ dự báo; sai số lớn hơn đến từ chuyển ngày (Chủ nhật → "
            "Thứ 2) – đặc trưng thứ trong tuần và tải trễ 168h giúp ở đây (D chấm riêng giờ tăng mạnh).")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return {"origin": str(origin), "max_1h_rise": round(rise, 3), "ramp_end": str(ramp_end),
            "day_before_rise_same_hour": round(float(rise_before), 3),
            "day_before_worst_abs_error": {"time": str(worst), "actual_minus_baseline": round(float(gap[worst]), 3)}}


def ramadan_profile(dev, start="2017-05-27", end="2017-06-27"):
    """Ramadan + Eid 2017, ranh giới kiểm chứng bằng tỉ lệ tải 1-3h / 16-17h (nhảy 27/05, về lại 27/06)."""
    inside = (dev.index >= start) & (dev.index < end)
    ratio = (dev.loc[inside, "zone1_load"].groupby(dev.index[inside].hour).mean()
             / dev.loc[~inside, "zone1_load"].groupby(dev.index[~inside].hour).mean())
    return {"window": [start, end], "zone1_ratio_by_hour": ratio.round(3).to_dict()}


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
        "fig1_daily_profile": figure_daily_profile(dev, out / "eda_1_daily_profile.png"),
        "fig2_weekday_weekend": figure_weekday_weekend(dev, out / "eda_2_weekday_weekend.png"),
        "fig3_load_temperature": figure_load_temperature(dev, out / "eda_3_load_temperature.png"),
        "fig4_ramp_window": figure_ramp_window(dev, out / "eda_4_ramp_window.png"),
        "ramadan": ramadan_profile(dev),
    }
    write_json(out / "eda_summary.json", summary)
    print(f"Phần phát triển: {summary['development']['start']} -> {summary['development']['end']} "
          f"({len(dev):,} giờ; giờ test đầu tiên {cut}, nguồn: {summary['development']['source']})")
    print("Đã ghi 4 hình eda_*.png và eda_summary.json vào reports/tetouan/")


if __name__ == "__main__":
    main()
