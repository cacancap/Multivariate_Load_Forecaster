# Báo cáo Bước 5: Chốt mô hình trên CV & Kiểm thử độc lập Holdout Test

- **Chế độ chạy:** `FULL (24 horizons)`
- **Khoảng Train cuối cùng:** `2017-01-01 01:00:00` → `2017-10-29 23:00:00`
- **Embargo / Gap:** `25h`
- **Khoảng Holdout Test (60 ngày cuối):** `2017-10-31 00:00:00` → `2017-12-29 23:00:00`

## 1. Lựa chọn đã khóa ở Pha A (trên 4-fold CV, trước khi mở Holdout)

- **Mô hình chính được khóa (`selected_primary_model`):** `ensemble_50_50`
- **Mô hình đơn tốt nhất (`best_single_model`):** `ridge_v3_base`
- **Ensemble đối chứng:** `ensemble_50_50`
- **Quy tắc chọn:** Lowest cv_mape_overall; if a candidate is within 0.05 pp MAPE and has strictly lower cv_rmse_overall, prefer the lower-RMSE candidate.

## 2. Kết quả tổng thể trên Holdout Test (Trung bình 3 Zones)

| Model | MAE | RMSE | MAPE (%) | Chênh với `naive_24h` | Mean Signed Error | Under-pred (%) |
|---|---:|---:|---:|---:|---:|---:|
| `ensemble_50_50` | 679.71 | 1033.14 | 3.597% | -0.985 pp | +59.81 | 46.5% |
| `xgboost_v3_base` | 693.45 | 1063.54 | 3.716% | -0.866 pp | -52.53 | 53.0% |
| `xgboost_v3_weather` | 700.12 | 1065.02 | 3.756% | -0.827 pp | -87.91 | 54.7% |
| `ridge_v3_base` | 765.84 | 1119.46 | 3.946% | -0.637 pp | +207.53 | 41.2% |
| `ridge_v3_weather` | 775.82 | 1128.91 | 3.980% | -0.603 pp | +161.97 | 43.5% |
| `naive_24h` | 900.50 | 1466.12 | 4.582% | +0.000 pp | +12.16 | 48.9% |
| `naive_168h` | 1040.90 | 1612.56 | 5.985% | +1.403 pp | +61.22 | 48.1% |

## 3. Chi tiết Holdout MAPE (%) theo từng Zone

| Model | `zone_1` | `zone_2` | `zone_3` |
|---|---:|---:|---:|
| `ensemble_50_50` | 2.460% | 3.165% | 5.168% |
| `xgboost_v3_base` | 2.349% | 3.262% | 5.538% |
| `xgboost_v3_weather` | 2.280% | 3.388% | 5.598% |
| `ridge_v3_base` | 3.271% | 3.286% | 5.281% |
| `ridge_v3_weather` | 3.201% | 3.441% | 5.297% |
| `naive_24h` | 3.259% | 4.978% | 5.510% |
| `naive_168h` | 3.085% | 4.352% | 10.519% |

## 4. Peak Error 24h trên Holdout Test (Đối chứng trực diện với `naive_24h`)

| Model | Peak MAE | Δ Peak MAE vs `naive_24h` | Peak MAPE | Peak Bias | Under-pred (%) | Timing Error (h) | Δ Timing vs `naive_24h` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ensemble_50_50` | 715.84 | -234.41 | 2.545% | -239.02 | 59.5% | 1.17h | -0.43h |
| `xgboost_v3_base` | 746.99 | -203.25 | 2.699% | -270.91 | 61.6% | 1.10h | -0.50h |
| `xgboost_v3_weather` | 755.93 | -194.32 | 2.719% | -313.94 | 64.8% | 1.07h | -0.53h |
| `ridge_v3_base` | 780.79 | -169.46 | 2.745% | -164.10 | 54.7% | 1.36h | -0.24h |
| `ridge_v3_weather` | 836.46 | -113.78 | 2.926% | -251.69 | 57.2% | 1.44h | -0.16h |
| `naive_24h` | 950.25 | +0.00 | 3.241% | -216.08 | 56.9% | 1.60h | +0.00h |
| `naive_168h` | 1113.17 | +162.92 | 4.392% | -66.21 | 49.5% | 1.13h | -0.47h |

## 5. Stress-test 3 kịch bản trên Holdout Test (Ngưỡng Q95/Q90 chỉ tính trên Train)

**Ngưỡng Ramp 1h từ tập Train (`<= 2017-10-29 23:00`):**
- `zone_1`: `Q95_pos_ramp = 4844.27`, `Q90_abs_ramp = 4795.77`
- `zone_2`: `Q95_pos_ramp = 3057.72`, `Q90_abs_ramp = 2912.68`
- `zone_3`: `Q95_pos_ramp = 3590.99`, `Q90_abs_ramp = 3326.06`

| Model | Normal | Type 1 (>8%) | Type 2 (Double >8%) | Type 3a (Ramp >=Q95) | Type 3b (|Ramp|>=Q90) |
|---|---:|---:|---:|---:|---:|
| `ensemble_50_50` | 2.610% | 8.280% | 11.752% | 2.972% | 2.872% |
| `xgboost_v3_base` | 2.683% | 8.697% | 12.414% | 3.064% | 2.995% |
| `xgboost_v3_weather` | 2.741% | 8.647% | 12.358% | 3.059% | 2.996% |
| `ridge_v3_base` | 3.023% | 8.273% | 11.421% | 3.203% | 3.115% |
| `ridge_v3_weather` | 3.071% | 8.199% | 11.342% | 3.436% | 3.285% |
| `naive_24h` | 2.447% | 15.279% | 17.327% | 4.176% | 3.748% |
| `naive_168h` | 5.398% | 9.156% | 16.541% | 4.836% | 4.658% |
