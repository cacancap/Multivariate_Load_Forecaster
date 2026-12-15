# Báo cáo Khảo nghiệm Can thiệp Sự kiện Ramadan (4-fold CV)

- **Chế độ chạy:** `FULL (24 horizons)` | `horizons = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24]`
- **Nguyên tắc:** Toàn bộ đặc trưng v3 được tính trên lưới giờ liên tục trước khi lọc/gắn cờ trên `(X_train, y_train)`. Holdout Test được khóa kín 100%.

## 1. Dấu vết hành vi Ramadan 2017 trên tập Development (27/05 – 26/06 vs 27/04 – 26/05)

| Zone | TB 0h–3h Trước Ramadan | TB 0h–3h Trong Ramadan | Mức tăng 0h–3h | TB `|Δ24h|` Trước | TB `|Δ24h|` Ramadan |
|---|---:|---:|---:|---:|---:|
| `zone_1` | 28057.9 | 39847.5 | +43.27% | 585.8 | 965.3 |
| `zone_2` | 17099.3 | 23694.6 | +39.95% | 483.3 | 907.4 |
| `zone_3` | 17132.5 | 24661.1 | +45.33% | 396.8 | 496.6 |

## 2. Kết quả chính (Residual Δy) — Toàn bộ giờ CV

| Model | Strategy | Avg Train Rows | MAE | RMSE | MAPE (%) | Δ vs `S0_keep_all` |
|---|---|---:|---:|---:|---:|---:|
| `ensemble_50_50` | `S2_exclude_boundaries_only` | 5086 | 885.96 | 1298.62 | 3.6610% | -0.1632 pp |
| `ensemble_50_50` | `S1_exclude_ramadan_train` | 4498 | 932.79 | 1340.88 | 3.8121% | -0.0121 pp |
| `ensemble_50_50` | `S0_keep_all` | 5255 | 934.98 | 1365.68 | 3.8242% | +0.0000 pp |
| `ensemble_50_50` | `S3_intervention_dummy` | 5255 | 965.42 | 1397.53 | 3.9241% | +0.0999 pp |
| `naive_24h` | `baseline` | 0 | 1148.13 | 1721.64 | 4.7626% | — |
| `ridge_v3_base` | `S2_exclude_boundaries_only` | 5086 | 910.01 | 1304.48 | 3.7484% | -0.2582 pp |
| `ridge_v3_base` | `S0_keep_all` | 5255 | 981.83 | 1395.10 | 4.0066% | +0.0000 pp |
| `ridge_v3_base` | `S1_exclude_ramadan_train` | 4498 | 1038.04 | 1448.45 | 4.1774% | +0.1708 pp |
| `ridge_v3_base` | `S3_intervention_dummy` | 5255 | 1049.69 | 1480.87 | 4.2398% | +0.2332 pp |
| `xgboost_v3_weather` | `S2_exclude_boundaries_only` | 5086 | 933.16 | 1383.30 | 3.8789% | -0.1180 pp |
| `xgboost_v3_weather` | `S1_exclude_ramadan_train` | 4498 | 943.92 | 1392.92 | 3.9205% | -0.0764 pp |
| `xgboost_v3_weather` | `S0_keep_all` | 5255 | 972.29 | 1449.57 | 3.9969% | +0.0000 pp |
| `xgboost_v3_weather` | `S3_intervention_dummy` | 5255 | 974.13 | 1449.99 | 3.9984% | +0.0014 pp |

## 3. Lát cắt khung giờ đêm `0h–3h` (Nơi chịu ảnh hưởng Ramadan nặng nhất)

| Model | Strategy | MAE (`0h–3h`) | MAPE (`0h–3h`) | Δ vs `S0_keep_all` |
|---|---|---:|---:|---:|
| `ensemble_50_50` | `S2_exclude_boundaries_only` | 669.52 | 2.9921% | -0.1348 pp |
| `ensemble_50_50` | `S0_keep_all` | 708.03 | 3.1269% | +0.0000 pp |
| `ensemble_50_50` | `S1_exclude_ramadan_train` | 728.12 | 3.1801% | +0.0532 pp |
| `ensemble_50_50` | `S3_intervention_dummy` | 733.73 | 3.2137% | +0.0868 pp |
| `naive_24h` | `baseline` | 697.12 | 3.1589% | — |
| `ridge_v3_base` | `S2_exclude_boundaries_only` | 701.02 | 3.0971% | -0.3136 pp |
| `ridge_v3_base` | `S0_keep_all` | 785.27 | 3.4108% | +0.0000 pp |
| `ridge_v3_base` | `S3_intervention_dummy` | 841.38 | 3.6089% | +0.1982 pp |
| `ridge_v3_base` | `S1_exclude_ramadan_train` | 899.36 | 3.7952% | +0.3845 pp |
| `xgboost_v3_weather` | `S1_exclude_ramadan_train` | 697.04 | 3.1357% | -0.0524 pp |
| `xgboost_v3_weather` | `S2_exclude_boundaries_only` | 705.69 | 3.1777% | -0.0104 pp |
| `xgboost_v3_weather` | `S0_keep_all` | 712.42 | 3.1881% | +0.0000 pp |
| `xgboost_v3_weather` | `S3_intervention_dummy` | 714.91 | 3.1914% | +0.0033 pp |

## 4. Thí nghiệm chứng minh cơ chế: `Raw y` vs `Residual Δy` (4 horizons: 1, 6, 12, 24)

| Target Mode | Model | Strategy | Overall MAPE | Δ vs `S0` (Overall) | `0h–3h` MAPE | Δ vs `S0` (`0h–3h`) |
|---|---|---|---:|---:|---:|---:|
| `raw` | `ensemble_50_50` | `S0_keep_all` | 4.0407% | +0.0000 pp | 3.2973% | +0.0000 pp |
| `raw` | `ensemble_50_50` | `S1_exclude_ramadan_train` | 3.9512% | -0.0895 pp | 3.1597% | -0.1376 pp |
| `raw` | `ridge_v3_base` | `S0_keep_all` | 3.5102% | +0.0000 pp | 3.0355% | +0.0000 pp |
| `raw` | `ridge_v3_base` | `S1_exclude_ramadan_train` | 3.6074% | +0.0972 pp | 3.1923% | +0.1568 pp |
| `raw` | `xgboost_v3_weather` | `S0_keep_all` | 5.1978% | +0.0000 pp | 4.1936% | +0.0000 pp |
| `raw` | `xgboost_v3_weather` | `S1_exclude_ramadan_train` | 4.9075% | -0.2903 pp | 3.7664% | -0.4272 pp |
| `residual` | `ensemble_50_50` | `S0_keep_all` | 3.3596% | +0.0000 pp | 2.7600% | +0.0000 pp |
| `residual` | `ensemble_50_50` | `S1_exclude_ramadan_train` | 3.3515% | -0.0082 pp | 2.7506% | -0.0094 pp |
| `residual` | `ridge_v3_base` | `S0_keep_all` | 3.5080% | +0.0000 pp | 3.0335% | +0.0000 pp |
| `residual` | `ridge_v3_base` | `S1_exclude_ramadan_train` | 3.6054% | +0.0974 pp | 3.1894% | +0.1559 pp |
| `residual` | `xgboost_v3_weather` | `S0_keep_all` | 3.5729% | +0.0000 pp | 2.8528% | +0.0000 pp |
| `residual` | `xgboost_v3_weather` | `S1_exclude_ramadan_train` | 3.5210% | -0.0519 pp | 2.7832% | -0.0697 pp |
