import json
import pandas as pd

# 1. Tệp G2 (Của D tạo ra): Ranh giới chia train / val / test
with open("data/tetouan_mock/splits.json", encoding="utf-8") as f:
        splits = json.load(f)
        
print("=== 1. SPLITS.JSON (G2) ===")
print(f"type: {type(splits)}")
print("Số fold validation:", len(splits["folds"]))
print("Fold 1:", splits["folds"][0])
print("Test:", splits["test"])

# 2. Tệp G3 (Của B giao cho D): Chứa nhãn thật y_true và 2 cột làm đối chứng
samples = pd.read_parquet("data/tetouan_mock/samples_zone1.parquet")
print("\n=== 2. SAMPLES_ZONE1.PARQUET (G3 của B) ===")
print("Kích thước:", samples.shape)
print(samples[["zone", "origin_time", "target_time", "horizon", "day_lag", "week_lag", "y_true"]].head(4))

# 3. Tệp G4 (Của C giao cho D): Chứa dự đoán của các mô hình ML
preds = pd.read_parquet("data/tetouan_mock/predictions.parquet")
print("\n=== 3. PREDICTIONS.PARQUET (G4 của C) ===")
print("Kích thước:", preds.shape)
print("Các mô hình có trong file:", preds["model"].unique().tolist())
print("Các tập split:", preds["split"].unique().tolist())
print(preds.head(4))

# 4. Tệp G5 (Đích đến của D): Bảng điểm D phải xuất ra
scores = pd.read_csv("data/tetouan_mock/scores.csv")
print("\n=== 4. SCORES.CSV (G5 của D) ===")
print("Kích thước:", scores.shape)
print(scores.head(6))