# Báo cáo Bước 4C: Kiểm định Laplace vs Gaussian & Khảo nghiệm Hàm mất mát (CV Only)

- **Chế độ chạy:** `FULL (24 horizons)` | `horizons = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24]`
- **Chiến lược Ramadan áp dụng trên Train:** `S2_exclude_boundaries_only`
- **Lưu ý kỹ thuật XGBoost Huber:** `reg:pseudohubererror` mặc định `huber_slope=1.0` sẽ bị sụp về `0` với $\Delta y$ thang nghìn kW; đã đặt `huber_slope = std(y_fit)` tính riêng trên tập Train của từng fold.

## 1. Kiểm định độ khớp phân phối phần dư $\Delta y_{24\text{h}}$ (Development Set)

| Zone | Kurtosis | Gaussian AIC | Laplace AIC | ΔAIC (Gauss − Lap) | Gaussian KS | Laplace KS | Kết luận |
|---|---:|---:|---:|---:|---:|---:|---|
| `zone_1` | 4.72 | 130,858.9 | 128,798.7 | **+2,060.3** | 0.1150 | 0.0432 | Laplace |
| `zone_2` | 4.19 | 129,994.8 | 128,107.1 | **+1,887.7** | 0.1271 | 0.0548 | Laplace |
| `zone_3` | 5.87 | 120,412.5 | 118,501.8 | **+1,910.7** | 0.0967 | 0.0206 | Laplace |

## 2. Đối chứng tổng thể trên 4-fold CV (`L2` vs `L1` vs `Huber`)

| Model | Family | Loss | MAE | RMSE | MAPE (%) | ΔMAPE vs L2 | ΔRMSE vs L2 | Bias | Under-pred |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `ens_hybrid_ridge_hgb_l1` | Ensemble 50/50 | Hybrid (L2 + L1 HGB) | 871.13 | 1276.44 | 3.5999% | -0.0611 pp | -22.19 | +53.34 | 49.8% |
| `ens_hybrid_3way` | Ensemble 50/50 | Hybrid 3-way (L2 + L1) | 870.79 | 1287.76 | 3.6054% | -0.0556 pp | -10.86 | +89.45 | 48.2% |
| `ens_hybrid_ridge_xgb_l1` | Ensemble 50/50 | Hybrid (L2 + L1 XGB) | 873.40 | 1285.18 | 3.6095% | -0.0515 pp | -13.44 | +60.95 | 49.5% |
| `ens_l2` | Ensemble 50/50 | L2 (MSE) | 885.96 | 1298.62 | 3.6610% | +0.0000 pp | +0.00 | +59.40 | 49.7% |
| `hgb_l1_mae` | HistGBM | L1 (MAE) | 900.03 | 1333.22 | 3.7430% | -0.2650 pp | -83.12 | +146.46 | 45.7% |
| `linear_l2_ridge` | Linear | L2 (MSE) | 910.01 | 1304.48 | 3.7484% | +0.0000 pp | +0.00 | -39.77 | 53.4% |
| `xgb_l1_mae` | XGBoost | L1 (MAE) | 904.71 | 1354.89 | 3.7623% | -0.1166 pp | -28.41 | +161.67 | 45.1% |
| `xgb_huber` | XGBoost | Huber | 921.98 | 1371.18 | 3.8285% | -0.0504 pp | -12.11 | +164.23 | 45.1% |
| `xgb_l2_mse` | XGBoost | L2 (MSE) | 933.16 | 1383.30 | 3.8789% | +0.0000 pp | +0.00 | +158.57 | 45.4% |
| `ens_huber` | Ensemble 50/50 | Huber | 945.97 | 1409.24 | 3.9344% | +0.2734 pp | +110.62 | +90.64 | 46.7% |
| `ens_l1_huber` | Ensemble 50/50 | L1 + Huber | 951.80 | 1424.16 | 3.9593% | +0.2983 pp | +125.54 | +89.36 | 46.7% |
| `hgb_l2_mse` | HistGBM | L2 (MSE) | 962.73 | 1416.34 | 4.0080% | +0.0000 pp | +0.00 | +126.27 | 46.8% |
| `linear_huber` | Linear | Huber | 1107.81 | 1665.37 | 4.5889% | +0.8405 pp | +360.89 | +17.05 | 48.9% |
| `naive_24h` | Baseline | Naive | 1148.13 | 1721.64 | 4.7626% | — | — | +36.48 | 48.5% |

## 3. MAPE (%) theo từng Zone

| Model | `zone_1` | `zone_2` | `zone_3` |
|---|---:|---:|---:|
| `ens_hybrid_ridge_hgb_l1` | 3.041% | 3.821% | 3.938% |
| `ens_hybrid_3way` | 3.020% | 3.846% | 3.950% |
| `ens_hybrid_ridge_xgb_l1` | 3.050% | 3.850% | 3.929% |
| `ens_l2` | 3.077% | 3.921% | 3.985% |
| `hgb_l1_mae` | 3.101% | 3.993% | 4.135% |
| `linear_l2_ridge` | 3.242% | 3.970% | 4.034% |
| `xgb_l1_mae` | 3.098% | 4.090% | 4.099% |
| `xgb_huber` | 3.160% | 4.160% | 4.165% |
| `xgb_l2_mse` | 3.174% | 4.219% | 4.244% |
| `ens_huber` | 3.249% | 4.465% | 4.089% |
| `ens_l1_huber` | 3.267% | 4.513% | 4.099% |
| `hgb_l2_mse` | 3.261% | 4.394% | 4.370% |
| `linear_huber` | 3.876% | 5.589% | 4.302% |
| `naive_24h` | 3.989% | 6.006% | 4.293% |

## 4. Peak Error 24h & Stress-test 3 kịch bản trên 4-fold CV

| Model | Peak MAE | Timing (h) | Normal | Type 1 (>8%) | Type 2 (Double >8%) | Type 3a (Ramp >=Q95) | Type 3b (|Ramp|>=Q90) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ens_hybrid_ridge_hgb_l1` | 1007.32 | 0.76h | 2.742% | 7.926% | 11.151% | 3.597% | 3.289% |
| `ens_hybrid_3way` | 989.02 | 0.74h | 2.682% | 8.235% | 11.518% | 3.525% | 3.235% |
| `ens_hybrid_ridge_xgb_l1` | 997.85 | 0.74h | 2.707% | 8.133% | 11.316% | 3.572% | 3.275% |
| `ens_l2` | 1016.80 | 0.77h | 2.807% | 7.981% | 11.217% | 3.630% | 3.337% |
| `hgb_l1_mae` | 1005.54 | 0.78h | 2.787% | 8.546% | 12.015% | 3.535% | 3.267% |
| `linear_l2_ridge` | 1070.51 | 0.82h | 2.997% | 7.585% | 10.538% | 3.850% | 3.509% |
| `xgb_l1_mae` | 986.61 | 0.80h | 2.709% | 8.987% | 12.364% | 3.500% | 3.244% |
| `xgb_huber` | 1016.81 | 0.77h | 2.867% | 8.680% | 12.143% | 3.576% | 3.332% |
| `xgb_l2_mse` | 1026.96 | 0.81h | 2.927% | 8.684% | 12.156% | 3.611% | 3.370% |
| `ens_huber` | 991.52 | 0.86h | 2.468% | 10.723% | 12.964% | 3.676% | 3.352% |
| `ens_l1_huber` | 990.80 | 0.86h | 2.437% | 10.977% | 13.185% | 3.692% | 3.352% |
| `hgb_l2_mse` | 1076.43 | 0.83h | 3.138% | 8.467% | 11.921% | 3.772% | 3.495% |
| `linear_huber` | 1109.83 | 1.06h | 2.614% | 13.361% | 14.459% | 4.187% | 3.711% |
| `naive_24h` | 1148.00 | 1.09h | 2.712% | 13.812% | 14.742% | 4.330% | 3.797% |
