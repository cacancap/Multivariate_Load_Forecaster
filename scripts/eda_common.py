"""Các hình khai phá dùng chung cho Tetouan và ba miền Việt Nam.

Mỗi hàm nhận bảng THEO GIỜ của phần phát triển và trả về (fig, số liệu).
Script gọi hàm tự thêm tiêu đề, chú thích rồi lưu hình.
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

LOADS = ["zone1_load", "zone2_load", "zone3_load"]
WEATHER = ["temperature", "humidity", "wind_speed", "general_diffuse", "diffuse"]
WEATHER_NAME = ["Nhiệt độ", "Độ ẩm", "Gió", "Bức xạ tổng", "Bức xạ k.tán"]
COLORS = {"zone1_load": "#2a78d6", "zone2_load": "#eb6834", "zone3_load": "#1baf7a"}
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
LAGS = (1, 2, 3, 6, 12, 24, 48, 72, 168, 336)
SEQUENTIAL = LinearSegmentedColormap.from_list("seq", ["#eaf2fb", "#9cc3ee", "#2a78d6", "#0d3a70"])
DIVERGING = LinearSegmentedColormap.from_list("div", ["#2a78d6", "#f0efec", "#d03b3b"])


def vn(value: float, decimals: int = 0) -> str:
    """Số kiểu Việt Nam: dấu chấm ngăn hàng nghìn, dấu phẩy thập phân."""
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def describe(dev: pd.DataFrame, weather: dict[str, pd.DataFrame]) -> dict:
    """Thống kê mô tả của tải và thời tiết. weather: bảng thời tiết ứng với từng vùng."""
    result = {"load": {}, "weather": {}}
    for zone in LOADS:
        y = dev[zone].dropna()
        result["load"][zone] = {
            "count": int(y.size), "mean": round(float(y.mean()), 1), "std": round(float(y.std()), 1),
            "min": round(float(y.min()), 1), "q25": round(float(y.quantile(0.25)), 1),
            "median": round(float(y.median()), 1), "q75": round(float(y.quantile(0.75)), 1),
            "max": round(float(y.max()), 1), "cv": round(float(y.std() / y.mean()), 3),
            "skew": round(float(y.skew()), 3)}
        result["weather"][zone] = {
            column: {k: round(float(getattr(weather[zone][column], k)()), 2) for k in ("mean", "min", "max")}
            for column in WEATHER}
    return result


def _axes(rows, cols, width, height, bottom_in, top_in, **margins):
    fig, axes = plt.subplots(rows, cols, figsize=(width, height))
    fig.subplots_adjust(bottom=bottom_in / height, top=1 - top_in / height, **margins)
    return fig, axes


def figure_month_hour(dev, names, unit, bottom_in=0.5):
    fig, axes = _axes(1, 3, 13, 4.6 + bottom_in, bottom_in + 0.35, 0.8, left=0.05, right=0.95, wspace=0.2)
    month = dev.index.to_period("M")
    stats = {}
    for ax, zone in zip(axes, LOADS):
        table = dev[zone].groupby([dev.index.hour, month]).mean().unstack()
        image = ax.imshow(table.to_numpy(), aspect="auto", origin="lower", cmap=SEQUENTIAL)
        step = max(1, -(-len(table.columns) // 5))  # khoảng 5 nhãn tháng
        ax.set_xticks(range(0, len(table.columns), step))
        ax.set_xticklabels([f"{p.month:02d}/{p.year % 100}" for p in table.columns[::step]], fontsize=8)
        ax.set_yticks(range(0, 24, 3))
        if zone != LOADS[0]:
            ax.set_yticklabels([])
        ax.set(title=f"{names[zone]} ({unit})", xlabel="Tháng")
        ax.grid(False)
        fig.colorbar(image, ax=ax, fraction=0.045, pad=0.02).outline.set_visible(False)
        monthly = table.mean()
        stats[zone] = {"highest_month": str(monthly.idxmax()), "lowest_month": str(monthly.idxmin()),
                       "highest_to_lowest": round(float(monthly.max() / monthly.min()), 3)}
    axes[0].set_ylabel("Giờ trong ngày")
    return fig, stats


def feature_group_r2(y: pd.Series, temperature: pd.Series, keep: pd.Series, hinge: float,
                     with_year: bool = False, flag: pd.Series | None = None, flag_name: str = "") -> list[dict]:
    """Mỗi nhóm đặc trưng giải thích thêm bao nhiêu biến thiên của tải (R² tích lũy, hồi quy tuyến tính).

    Chỉ trên giờ có `keep` = True. Thứ tự thêm nhóm ảnh hưởng đến phần tăng thêm: nhóm thêm sau chỉ được
    tính phần chưa bị nhóm trước giải thích. Đây là mô tả trong mẫu phát triển, không phải kết quả dự báo.
    Tải trễ lấy từ chuỗi đầy đủ rồi mới lọc giờ, nên giờ trước đó không cần là giờ bình thường."""
    frame = pd.DataFrame({"y": y, "temp": temperature.reindex(y.index),
                          "lag24": y.shift(24), "lag168": y.shift(168)})
    frame["year"], frame["hour"] = y.index.year, y.index.hour
    frame["weekday"], frame["month"] = y.index.dayofweek, y.index.month
    frame["hour_month"] = frame["hour"] * 100 + frame["month"]
    frame["hot"] = (frame["temp"] - hinge).clip(lower=0)
    if flag is not None:
        frame["flag"] = flag.astype(float)
    frame = frame[keep.reindex(y.index).to_numpy()].dropna()

    def dummies(column):
        return pd.get_dummies(frame[column], prefix=column, drop_first=True, dtype=float)

    steps = [("Xu hướng (năm)", [dummies("year")])] if with_year else []
    steps += [("Giờ trong ngày", [dummies("hour")]),
              ("Thứ trong tuần", [dummies("weekday")]),
              ("Tháng", [dummies("month")]),
              (f"Nhiệt độ (tuyến tính + phần trên {hinge:g}°C)", [frame[["temp", "hot"]]])]
    if flag is not None:
        steps.append((flag_name, [frame[["flag"]]]))
    steps += [("Giờ × tháng", [dummies("hour_month")]), ("Tải trễ 24h và 168h", [frame[["lag24", "lag168"]]])]
    values = frame["y"].to_numpy()
    total = ((values - values.mean()) ** 2).sum()
    parts, previous, rows = [pd.DataFrame({"const": np.ones(len(frame))}, index=frame.index)], 0.0, []
    for name, blocks in steps:
        parts.extend(blocks)
        x = pd.concat(parts, axis=1).to_numpy(dtype=float)
        beta = np.linalg.lstsq(x, values, rcond=None)[0]
        r2 = 1 - ((values - x @ beta) ** 2).sum() / total
        rows.append({"group": name, "r2_cumulative": round(float(r2), 4), "r2_added": round(float(r2 - previous), 4)})
        previous = r2
    return rows


def _matrix(ax, values, rows, columns, title):
    ax.imshow(values, cmap=DIVERGING, vmin=-1, vmax=1, aspect="auto")
    for (i, j), value in np.ndenumerate(values):
        ax.text(j, i, vn(value, 2), ha="center", va="center", fontsize=8.5,
                color="#ffffff" if abs(value) > 0.65 else INK)
    ax.set_xticks(range(len(columns)))
    ax.set_xticklabels(columns, rotation=35, ha="right", fontsize=8)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(rows, fontsize=8.5)
    ax.set_title(title, fontsize=9.5)
    ax.grid(False)


def figure_correlation(dev, weather, names, between_label, bottom_in=0.4, remove_month=False):
    """Tương quan Pearson tải – thời tiết: thô, và sau khi trừ trung bình theo giờ trong ngày.

    remove_month=True chỉ vẽ một bảng: sau khi trừ trung bình theo (tháng, giờ), để loại cả phần cùng đổi
    theo mùa. Số thô và số loại theo giờ vẫn được trả về để đối chiếu."""
    raw, adjusted, seasonal = [], [], []
    for zone in LOADS:
        frame = weather[zone][WEATHER].assign(load=dev[zone]).dropna()
        raw.append(frame.corr()["load"][WEATHER].to_numpy())
        residual = frame - frame.groupby(frame.index.hour).transform("mean")
        adjusted.append(residual.corr()["load"][WEATHER].to_numpy())
        if remove_month:
            both = frame - frame.groupby([frame.index.month, frame.index.hour]).transform("mean")
            seasonal.append(both.corr()["load"][WEATHER].to_numpy())
    between = weather[LOADS[0]][WEATHER].corr().to_numpy()
    rows = [names[z] for z in LOADS]
    as_dict = lambda m: {z: {c: round(float(v), 3) for c, v in zip(WEATHER, row)} for z, row in zip(LOADS, m)}
    stats = {"raw": as_dict(raw), "hour_of_day_removed": as_dict(adjusted),
             "radiation_pair": round(float(between[3, 4]), 3)}
    if remove_month:
        fig, ax = _axes(1, 1, 10.5, 3.0 + bottom_in, bottom_in + 0.8, 0.85, left=0.09, right=0.98)
        _matrix(ax, np.array(seasonal), rows, WEATHER_NAME, "Tải với thời tiết (đã loại chu kỳ ngày và tháng)")
        stats["month_and_hour_removed"] = as_dict(seasonal)
        return fig, stats
    fig, axes = _axes(1, 3, 13, 3.6 + bottom_in, bottom_in + 1.0, 0.85, left=0.075, right=0.99, wspace=0.34)
    _matrix(axes[0], np.array(raw), rows, WEATHER_NAME, "Tải với thời tiết (thô)")
    _matrix(axes[1], np.array(adjusted), rows, WEATHER_NAME, "Tải với thời tiết (đã loại chu kỳ ngày)")
    _matrix(axes[2], between, WEATHER_NAME, WEATHER_NAME, f"Giữa các biến thời tiết{between_label}")
    return fig, stats


def autocorrelation(series: pd.Series, max_lag: int) -> pd.Series:
    """Tương quan giữa y(t) và y(t-k) trên lưới giờ đều; cặp có giá trị rỗng bị bỏ."""
    return pd.Series({k: series.corr(series.shift(k)) for k in range(1, max_lag + 1)})


def figure_autocorrelation(dev, names, normal: pd.DataFrame | None = None, bottom_in=0.55):
    fig, axes = _axes(3, 1, 12, 7.2 + bottom_in, bottom_in + 0.15, 0.75, left=0.07, right=0.98, hspace=0.38)
    stats = {}
    for ax, zone in zip(axes, LOADS):
        values = autocorrelation(dev[zone], 192)
        ax.axhline(0, color=MUTED, linewidth=0.8)
        for lag in (24, 48, 72, 96, 120, 144, 168):
            ax.axvline(lag, color=GRID, linewidth=1.2)
        ax.plot(values.index, values, color=COLORS[zone], label="Mọi giờ")
        lowest = min(values.min(), 0)
        stats[zone] = {"all": {str(k): round(float(dev[zone].corr(dev[zone].shift(k))), 3) for k in LAGS}}
        if normal is not None:
            clean = autocorrelation(normal[zone], 192)
            lowest = min(lowest, clean.min())
            ax.plot(clean.index, clean, color=INK, linewidth=1, linestyle="--", label="Bỏ ngày lễ, bão, bất thường")
            stats[zone]["normal"] = {str(k): round(float(normal[zone].corr(normal[zone].shift(k))), 3) for k in LAGS}
        marks = ", ".join(f"{k}h = {vn(values[k], 2)}" for k in (1, 24, 168))
        ax.set(title=f"{names[zone]}   ({marks})", xlim=(1, 192), xticks=range(0, 193, 24), ylabel="Hệ số r")
        ax.set_ylim(lowest - 0.08, 1.05)
    if normal is not None:
        fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right", ncol=2, fontsize=8.5)
    axes[2].set_xlabel("Độ trễ k (giờ)")
    return fig, stats
