# Báo cáo Bước 5: Chốt mô hình trên CV & Kiểm thử độc lập Holdout Test

- **Chế độ chạy:** `FULL (24 horizons)`
- **Chiến lược Ramadan:** `S2_exclude_boundaries_only`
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
| `ensemble_50_50` | 654.74 | 1008.77 | 3.502% | -1.080 pp | +3.33 | 49.6% |
| `xgboost_v3_base` | 685.99 | 1051.06 | 3.684% | -0.899 pp | -56.60 | 53.6% |
| `ridge_v3_base` | 707.39 | 1060.36 | 3.723% | -0.859 pp | +95.44 | 45.2% |
| `xgboost_v3_weather` | 693.98 | 1053.26 | 3.733% | -0.849 pp | -88.78 | 55.0% |
| `ridge_v3_weather` | 721.82 | 1073.86 | 3.773% | -0.809 pp | +44.23 | 48.0% |
| `naive_24h` | 900.50 | 1466.12 | 4.582% | +0.000 pp | +12.16 | 48.9% |
| `naive_168h` | 1040.90 | 1612.56 | 5.985% | +1.403 pp | +61.22 | 48.1% |

## 3. Chi tiết Holdout MAPE (%) theo từng Zone

| Model | `zone_1` | `zone_2` | `zone_3` |
|---|---:|---:|---:|
| `ensemble_50_50` | 2.245% | 3.103% | 5.158% |
| `xgboost_v3_base` | 2.366% | 3.161% | 5.524% |
| `ridge_v3_base` | 2.637% | 3.264% | 5.269% |
| `xgboost_v3_weather` | 2.311% | 3.283% | 5.606% |
| `ridge_v3_weather` | 2.606% | 3.435% | 5.279% |
| `naive_24h` | 3.259% | 4.978% | 5.510% |
| `naive_168h` | 3.085% | 4.352% | 10.519% |

## 4. Peak Error 24h trên Holdout Test (Đối chứng trực diện với `naive_24h`)

| Model | Peak MAE | Δ Peak MAE vs `naive_24h` | Peak MAPE | Peak Bias | Under-pred (%) | Timing Error (h) | Δ Timing vs `naive_24h` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ensemble_50_50` | 702.37 | -247.87 | 2.508% | -282.59 | 62.2% | 1.14h | -0.46h |
| `xgboost_v3_base` | 741.82 | -208.43 | 2.685% | -268.32 | 61.6% | 1.14h | -0.46h |
| `xgboost_v3_weather` | 751.35 | -198.90 | 2.709% | -309.30 | 65.0% | 1.17h | -0.43h |
| `ridge_v3_base` | 752.57 | -197.68 | 2.664% | -255.87 | 58.7% | 1.35h | -0.25h |
| `ridge_v3_weather` | 816.88 | -133.36 | 2.867% | -350.73 | 61.7% | 1.43h | -0.17h |
| `naive_24h` | 950.25 | +0.00 | 3.241% | -216.08 | 56.9% | 1.60h | +0.00h |
| `naive_168h` | 1113.17 | +162.92 | 4.392% | -66.21 | 49.5% | 1.13h | -0.47h |

## 5. Stress-test 3 kịch bản trên Holdout Test (Ngưỡng Q95/Q90 chỉ tính trên Train)

**Ngưỡng Ramp 1h từ tập Train (`<= 2017-10-29 23:00`):**
- `zone_1`: `Q95_pos_ramp = 4844.27`, `Q90_abs_ramp = 4795.77`
- `zone_2`: `Q95_pos_ramp = 3057.72`, `Q90_abs_ramp = 2912.68`
- `zone_3`: `Q95_pos_ramp = 3590.99`, `Q90_abs_ramp = 3326.06`

| Model | Normal | Type 1 (>8%) | Type 2 (Double >8%) | Type 3a (Ramp >=Q95) | Type 3b (|Ramp|>=Q90) |
|---|---:|---:|---:|---:|---:|
| `ensemble_50_50` | 2.528% | 8.129% | 11.640% | 2.941% | 2.833% |
| `xgboost_v3_base` | 2.666% | 8.607% | 12.352% | 3.042% | 2.980% |
| `ridge_v3_base` | 2.801% | 8.045% | 11.233% | 3.168% | 3.033% |
| `xgboost_v3_weather` | 2.739% | 8.539% | 12.293% | 3.060% | 3.003% |
| `ridge_v3_weather` | 2.863% | 7.986% | 11.163% | 3.448% | 3.238% |
| `naive_24h` | 2.447% | 15.279% | 17.327% | 4.176% | 3.748% |
| `naive_168h` | 5.398% | 9.156% | 16.541% | 4.836% | 4.658% |
