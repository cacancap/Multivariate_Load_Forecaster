# Báo cáo Bước 5: Chốt mô hình trên CV & Kiểm thử độc lập Holdout Test

- **Chế độ chạy:** `FULL (24 horizons)`
- **Chiến lược Ramadan:** `S2_exclude_boundaries_only`
- **Chế độ hàm mất mát:** `hybrid_l1`
- **Khoảng Train cuối cùng:** `2017-01-01 01:00:00` → `2017-10-29 23:00:00`
- **Embargo / Gap:** `25h`
- **Khoảng Holdout Test (60 ngày cuối):** `2017-10-31 00:00:00` → `2017-12-29 23:00:00`

## 1. Lựa chọn đã khóa ở Pha A (trên 4-fold CV, trước khi mở Holdout)

- **Mô hình chính được khóa (`selected_primary_model`):** `ens_hybrid_ridge_hgb_l1`
- **Mô hình đơn tốt nhất (`best_single_model`):** `ridge_v3_base`
- **Ensemble đối chứng:** `ens_hybrid_ridge_hgb_l1`
- **Quy tắc chọn:** Lowest cv_mape_overall; if a candidate is within 0.05 pp MAPE and has strictly lower cv_rmse_overall, prefer the lower-RMSE candidate.

## 2. Kết quả tổng thể trên Holdout Test (Trung bình 3 Zones)

| Model | MAE | RMSE | MAPE (%) | Chênh với `naive_24h` | Mean Signed Error | Under-pred (%) |
|---|---:|---:|---:|---:|---:|---:|
| `ens_hybrid_ridge_xgb_l1` | 643.53 | 1002.67 | 3.443% | -1.140 pp | +27.96 | 48.6% |
| `ens_hybrid_3way` | 638.54 | 999.21 | 3.448% | -1.135 pp | +15.07 | 49.6% |
| `ens_hybrid_ridge_hgb_l1` | 648.66 | 1005.64 | 3.487% | -1.095 pp | +42.36 | 48.1% |
| `xgb_l1_v3_weather` | 651.58 | 1020.98 | 3.537% | -1.045 pp | -39.52 | 53.2% |
| `hgb_l1_v3_base` | 682.19 | 1045.61 | 3.721% | -0.862 pp | -10.72 | 52.0% |
| `ridge_v3_base` | 707.39 | 1060.36 | 3.723% | -0.859 pp | +95.44 | 45.2% |
| `naive_24h` | 900.50 | 1466.12 | 4.582% | +0.000 pp | +12.16 | 48.9% |
| `naive_168h` | 1040.90 | 1612.56 | 5.985% | +1.403 pp | +61.22 | 48.1% |

## 3. Chi tiết Holdout MAPE (%) theo từng Zone

| Model | `zone_1` | `zone_2` | `zone_3` |
|---|---:|---:|---:|
| `ens_hybrid_ridge_xgb_l1` | 2.256% | 3.002% | 5.070% |
| `ens_hybrid_3way` | 2.180% | 2.981% | 5.181% |
| `ens_hybrid_ridge_hgb_l1` | 2.252% | 3.024% | 5.186% |
| `xgb_l1_v3_weather` | 2.180% | 3.051% | 5.380% |
| `hgb_l1_v3_base` | 2.289% | 3.165% | 5.708% |
| `ridge_v3_base` | 2.637% | 3.264% | 5.269% |
| `naive_24h` | 3.259% | 4.978% | 5.510% |
| `naive_168h` | 3.085% | 4.352% | 10.519% |

## 4. Peak Error 24h trên Holdout Test (Đối chứng trực diện với `naive_24h`)

| Model | Peak MAE | Δ Peak MAE vs `naive_24h` | Peak MAPE | Peak Bias | Under-pred (%) | Timing Error (h) | Δ Timing vs `naive_24h` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ens_hybrid_3way` | 676.95 | -273.30 | 2.444% | -228.31 | 60.8% | 1.11h | -0.49h |
| `ens_hybrid_ridge_xgb_l1` | 683.28 | -266.96 | 2.444% | -237.44 | 60.0% | 1.15h | -0.45h |
| `xgb_l1_v3_weather` | 686.16 | -264.09 | 2.501% | -219.01 | 61.9% | 1.09h | -0.51h |
| `ens_hybrid_ridge_hgb_l1` | 689.13 | -261.12 | 2.478% | -232.96 | 60.0% | 1.16h | -0.44h |
| `hgb_l1_v3_base` | 728.80 | -221.45 | 2.685% | -210.05 | 60.1% | 1.18h | -0.42h |
| `ridge_v3_base` | 752.57 | -197.68 | 2.664% | -255.87 | 58.7% | 1.35h | -0.25h |
| `naive_24h` | 950.25 | +0.00 | 3.241% | -216.08 | 56.9% | 1.60h | +0.00h |
| `naive_168h` | 1113.17 | +162.92 | 4.392% | -66.21 | 49.5% | 1.13h | -0.47h |

## 5. Stress-test 3 kịch bản trên Holdout Test (Ngưỡng Q95/Q90 chỉ tính trên Train)

**Ngưỡng Ramp 1h từ tập Train (`<= 2017-10-29 23:00`):**
- `zone_1`: `Q95_pos_ramp = 4844.27`, `Q90_abs_ramp = 4795.77`
- `zone_2`: `Q95_pos_ramp = 3057.72`, `Q90_abs_ramp = 2912.68`
- `zone_3`: `Q95_pos_ramp = 3590.99`, `Q90_abs_ramp = 3326.06`

| Model | Normal | Type 1 (>8%) | Type 2 (Double >8%) | Type 3a (Ramp >=Q95) | Type 3b (|Ramp|>=Q90) |
|---|---:|---:|---:|---:|---:|
| `ens_hybrid_ridge_xgb_l1` | 2.418% | 8.318% | 11.947% | 2.880% | 2.774% |
| `ens_hybrid_3way` | 2.403% | 8.455% | 12.276% | 2.867% | 2.773% |
| `ens_hybrid_ridge_hgb_l1` | 2.481% | 8.289% | 12.002% | 2.920% | 2.819% |
| `xgb_l1_v3_weather` | 2.427% | 8.916% | 12.881% | 2.897% | 2.823% |
| `hgb_l1_v3_base` | 2.667% | 8.851% | 12.980% | 3.054% | 3.007% |
| `ridge_v3_base` | 2.801% | 8.045% | 11.233% | 3.168% | 3.033% |
| `naive_24h` | 2.447% | 15.279% | 17.327% | 4.176% | 3.748% |
| `naive_168h` | 5.398% | 9.156% | 16.541% | 4.836% | 4.658% |
