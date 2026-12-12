"""Bước 1: Khám phá và kiểm toán dữ liệu thô Tetouan (3 Zones).

Nguồn dữ liệu: data/tetouan/raw/uci849.zip (Tetuan City power consumption.csv)
"""
import zipfile
import pandas as pd

with zipfile.ZipFile("data/tetouan/raw/uci849.zip") as zf:
    with zf.open("Tetuan City power consumption.csv") as f:
        df = pd.read_csv(f)
        
print(f"Raw dataset contains {len(df.columns)} columns, including: {df.columns}")
print(f"Shape: {df.shape}, \nDtype: \n{df.dtypes}")
print(f"Number of rows containing nan: {df.isna().sum()}")

df["DateTime"] = pd.to_datetime(df["DateTime"], format="%m/%d/%Y %H:%M", errors="coerce")
print("Số dòng lỗi định dạng (NaT):", df["DateTime"].isna().sum())
ts = df["DateTime"]
print("Bắt đầu:", ts.min(), "| Kết thúc:", ts.max())
print("Tăng dần đơn điệu (monotonic):", ts.is_monotonic_increasing)
dup_count = ts.duplicated().sum()
if dup_count > 0:
    print("Các mốc trùng:\n", df[ts.duplicated(keep=False)])
    
print("\nPhân bố khoảng cách thời gian (diff):")
print(ts.diff().value_counts(dropna=False))
full_grid = pd.date_range(start=ts.min(), end=ts.max(), freq="10min")
actual_index = pd.DatetimeIndex(ts)
missing_ts = full_grid.difference(actual_index)
extra_ts = actual_index.difference(full_grid)
print(f"\nSố mốc trên lưới chuẩn 10 phút: {len(full_grid)}")
print(f"Số mốc thực tế: {len(actual_index)}")
print(f"Số mốc bị thiếu: {len(missing_ts)}")
if len(missing_ts) > 0:
    print("Ví dụ mốc thiếu:", missing_ts[:10])
print(f"Số mốc lệch lưới (dư): {len(extra_ts)}")

# Chuẩn hóa tên cột (xử lý bẫy 2 dấu cách ở Zone 2 & Zone 3)
df = df.rename(columns={
    "Temperature": "temp",
    "Humidity": "humidity",
    "Wind Speed": "wind_speed",
    "general diffuse flows": "gen_diffuse_flows",
    "diffuse flows": "diffuse_flows",
    "Zone 1 Power Consumption": "zone_1",
    "Zone 2  Power Consumption": "zone_2",
    "Zone 3  Power Consumption": "zone_3",
})

print("Shape:", df.shape)
print("\nDtypes:\n", df.dtypes)
print("\nMissing values:\n", df.isna().sum())
print("\n5 dòng đầu:\n", df.head())

numeric_cols = ["temp", "humidity", "wind_speed", "gen_diffuse_flows", "diffuse_flows", "zone_1", "zone_2", "zone_3"]
print("\nThống kê mô tả:\n", df[numeric_cols].describe().T[["min", "25%", "50%", "75%", "max", "mean", "std"]])

# Kiểm tra nhanh giá trị <= 0 (rất quan trọng nếu sau này dùng MAPE)
print("\nSố lượng giá trị <= 0:")
print((df[numeric_cols] <= 0).sum())

corr = df[numeric_cols].corr(method="pearson")

print("\nMa trận tương quan đầy đủ (làm tròn 3 chữ số):")
print(corr.round(3))

print("\nTương quan của 3 Zone với các biến:")
print(corr[["zone_1", "zone_2", "zone_3"]].round(3))

import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(8, 6))
im = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)
ax.set_xticks(range(len(numeric_cols)))
ax.set_yticks(range(len(numeric_cols)))
ax.set_xticklabels(numeric_cols, rotation=45, ha="right")
ax.set_yticklabels(numeric_cols)

for i in range(len(numeric_cols)):
    for j in range(len(numeric_cols)):
        ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=8)

fig.colorbar(im, ax=ax)
plt.title("Correlation Matrix - Tetouan (10-min raw)")
plt.tight_layout()
plt.savefig("tetouan_3zones/outputs/step1_correlation.png", dpi=150)
plt.close()
df_indexed = df.set_index("DateTime").sort_index()
df_hourly = df_indexed[numeric_cols].resample("1h", label="right", closed="right").mean()

from pathlib import Path
import matplotlib.pyplot as plt

out_dir = Path("tetouan_3zones/outputs")
out_dir.mkdir(parents=True, exist_ok=True)

zone_cols = ["zone_1", "zone_2", "zone_3"]

# Gộp về mức giờ theo chuẩn nhân quả đã chọn (mean, right/right)
df_hourly = df_indexed[zone_cols].resample("1h", closed="right", label="right").mean()
# Trung bình theo ngày (lọc ngày đủ 144 mẫu 10 phút để tránh ngày đầu/cuối bị hụt làm tụt giả)
daily_counts = df_indexed["zone_1"].resample("D").count()
df_daily = df_indexed[zone_cols].resample("D").mean()[daily_counts == 144]

fig, axes = plt.subplots(2, 1, figsize=(13, 8))

# Subplot 1: Xu hướng trung bình ngày cả năm 2017
for col in zone_cols:
    axes[0].plot(df_daily.index, df_daily[col], label=col, linewidth=1.4)
axes[0].set_title("Phụ tải trung bình theo ngày - Tetouan 2017 (3 Zones)")
axes[0].set_ylabel("Power Consumption")
axes[0].legend()
axes[0].grid(alpha=0.3)

# Subplot 2: Phóng to 14 ngày đầu theo giờ để xem chu kỳ ngày - đêm
sample_14d = df_hourly.iloc[1 : 1 + 24 * 14]  # bỏ giờ 00:00 đầu tiên chỉ có 1 mẫu
for col in zone_cols:
    axes[1].plot(sample_14d.index, sample_14d[col], label=col, linewidth=1.2)
axes[1].set_title("Phóng to 14 ngày đầu (theo giờ - mean)")
axes[1].set_xlabel("DateTime")
axes[1].set_ylabel("Power Consumption")
axes[1].legend()
axes[1].grid(alpha=0.3)

plt.tight_layout()
plt.savefig(out_dir / "step1_load_over_time.png", dpi=150)
plt.close()
print("Đã lưu biểu đồ:", out_dir / "step1_load_over_time.png")