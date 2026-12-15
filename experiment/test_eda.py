import zipfile
import pandas as pd

zip_path = "data/tetouan/raw/uci849.zip"

with zipfile.ZipFile(zip_path) as zf:
    print("Files inside ZIP: " , zf.namelist())
    # Investigated that the only one file inside is csv
    dataName = zf.namelist()[0]
    with zf.open(dataName) as f:
        df_raw = pd.read_csv(f, encoding="utf-8-sig")
        
print(f"Row: {df_raw.shape[0]}, Col: {df_raw.shape[1]}")
print(f"Col names: {list(df_raw.columns)}")
print("First 3 samples:")
print(df_raw.head(3))


import numpy as np
df = df_raw.copy()
df.insert(0, "source_line", np.arange(len(df)) + 2)
print(df[["source_line", "DateTime", "Zone 1 Power Consumption"]].head(3))

df["observation_time"] = pd.to_datetime(
    df["DateTime"], format="%m/%d/%Y %H:%M", errors="raise"
)

df = df.set_index("observation_time").sort_index()

rename_map = {
    "Zone 1 Power Consumption": "zone1_load",
    "Zone 2  Power Consumption": "zone2_load",  # lưu ý 2 dấu cách ở tên gốc
    "Zone 3  Power Consumption": "zone3_load",
    "Temperature": "temperature",
    "Humidity": "humidity",
    "Wind Speed": "wind_speed",
    "general diffuse flows": "general_diffuse",
    "diffuse flows": "diffuse",
}

df = df.drop(columns=["DateTime"]).rename(columns=rename_map)

# Đảm bảo 8 cột số đo là kiểu float
for col in rename_map.values():
    df[col] = pd.to_numeric(df[col], errors="raise")

# Lọc các mốc đúng giờ tròn (phút == 0)
hourly = df.loc[df.index.minute == 0]
print("Tổng số mốc 10 phút:", len(df))
print("Tổng số mốc giờ tròn (HH:00):", len(hourly))
print(hourly[["source_line", "zone1_load", "temperature"]].head(5))

obs_mock = pd.read_parquet("data/tetouan_mock/observations.parquet")
print("Shape mock:", obs_mock.shape)
print(obs_mock.head(3))

print(df.loc["2017-03-01 13:00:00", ["source_line", "zone1_load"]])