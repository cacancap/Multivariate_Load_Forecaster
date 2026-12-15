# Tóm tắt Khảo sát Thuộc tính Hiện tại (Development Set Only)

- **Khoảng dữ liệu Development:** `2017-01-01 01:00:00` → `2017-10-30 23:00:00` (7,271 giờ)
- **Ranh giới Holdout Test (được khóa kín):** bắt đầu từ `2017-10-31 00:00:00`

## 1. Dịch chuyển phân phối qua 4 folds CV (Raw y vs Residual Δy)

| Zone | TB 4 folds `raw_y` OOR% | TB 4 folds `residual_dy` OOR% | `fold_1` `raw_y` OOR% | `fold_1` `residual_dy` OOR% |
|---|---:|---:|---:|---:|
| `zone_1` | 0.63% | 0.00% | 2.39% | 0.00% |
| `zone_2` | 3.19% | 0.28% | 12.33% | 1.11% |
| `zone_3` | 5.24% | 0.10% | 17.61% | 0.42% |

## 2. Độ lệch phân phối & Ngoại lai đáng chú ý (Top Skew & IQR Outlier)

| Feature / Target | Skew | Kurtosis | IQR Outlier % | Min | Max |
|---|---:|---:|---:|---:|---:|
| `diffuse_flows_lag24h` | 2.19 | 5.59 | 6.46% | 0.07 | 869.67 |
| `diffuse_flows_now` | 2.19 | 5.59 | 6.46% | 0.07 | 869.67 |
| `gen_diffuse_flows_now` | 1.17 | -0.03 | 0.14% | 0.02 | 946.17 |
| `gen_diffuse_flows_lag24h` | 1.17 | -0.03 | 0.14% | 0.02 | 946.17 |
| `zone_3_lag24h` | 1.02 | 0.95 | 1.65% | 7746.68 | 47086.19 |
| `target_raw_zone_3` | 1.02 | 0.95 | 1.65% | 7746.68 | 47086.19 |
| `zone_3_now` | 1.02 | 0.95 | 1.65% | 7746.68 | 47086.19 |
| `target_is_weekend` | 0.94 | -1.11 | 0.00% | 0.00 | 1.00 |

## 3. Độ liên quan theo Horizon (h=1, 12, 24 — trung bình 3 Zones)

### Target = Raw y(T+h) (Top 10 theo |Spearman| trung bình)
| Feature | h=1 | h=6 | h=12 | h=18 | h=24 | Mean |Spearman| | Mean MI |
|---|---:|---:|---:|---:|---:|---:|---:|
| `[CAND] target_load_lag24h` | 0.955 | 0.954 | 0.955 | 0.955 | 0.955 | 0.955 | 1.499 |
| `[CAND] target_load_lag168h` | 0.941 | 0.941 | 0.941 | 0.941 | 0.941 | 0.941 | 1.256 |
| `target_hour_sin` | 0.662 | 0.662 | 0.662 | 0.662 | 0.662 | 0.662 | 0.469 |
| `load_now` | 0.934 | 0.177 | 0.215 | 0.169 | 0.955 | 0.490 | 0.756 |
| `load_lag24h` | 0.892 | 0.167 | 0.223 | 0.162 | 0.940 | 0.477 | 0.623 |
| `load_lag48h` | 0.878 | 0.159 | 0.227 | 0.157 | 0.930 | 0.470 | 0.583 |
| `load_lag168h` | 0.880 | 0.159 | 0.217 | 0.151 | 0.916 | 0.465 | 0.544 |
| `load_lag1h` | 0.788 | 0.154 | 0.215 | 0.250 | 0.892 | 0.460 | 0.527 |
| `load_roll24_mean` | 0.464 | 0.447 | 0.438 | 0.433 | 0.425 | 0.441 | 0.284 |
| `load_roll24_max` | 0.452 | 0.431 | 0.422 | 0.423 | 0.424 | 0.430 | 0.265 |

### Target = Residual Δy = y(T+h) - y(T+h-24h) (Top 10 theo |Spearman| trung bình)
| Feature | h=1 | h=6 | h=12 | h=18 | h=24 | Mean |Spearman| | Mean MI |
|---|---:|---:|---:|---:|---:|---:|---:|
| `load_diff_24h` | 0.871 | 0.444 | 0.204 | 0.040 | 0.246 | 0.361 | 0.276 |
| `target_is_weekend` | 0.298 | 0.298 | 0.297 | 0.297 | 0.297 | 0.297 | 0.070 |
| `target_dow_sin` | 0.207 | 0.207 | 0.206 | 0.206 | 0.206 | 0.206 | 0.175 |
| `target_dow_cos` | 0.157 | 0.157 | 0.158 | 0.158 | 0.158 | 0.158 | 0.106 |
| `[CAND] target_load_lag24h` | 0.108 | 0.108 | 0.109 | 0.109 | 0.109 | 0.109 | 0.059 |
| `load_roll24_mean` | 0.019 | 0.080 | 0.133 | 0.150 | 0.126 | 0.102 | 0.111 |
| `load_roll24_min` | 0.048 | 0.042 | 0.113 | 0.140 | 0.136 | 0.096 | 0.138 |
| `load_roll24_max` | 0.056 | 0.086 | 0.108 | 0.112 | 0.097 | 0.092 | 0.126 |
| `load_roll24_std` | 0.137 | 0.123 | 0.086 | 0.055 | 0.039 | 0.088 | 0.083 |
| `load_now` | 0.134 | 0.092 | 0.011 | 0.073 | 0.109 | 0.084 | 0.049 |

## 4. Đa cộng tuyến (High Collinearity & VIF)

- **Tổ hợp tuyến tính chính xác (`R² >= 1 - 1e-9`, VIF = ∞):** ['load_now', 'load_lag1h', 'load_lag24h', 'load_diff_1h', 'load_diff_24h', 'temp_now', 'temp_lag24h', 'temp_diff_24h']
- **Số cặp đặc trưng có `|r| >= 0.85`:** 26

**Top 10 cặp tương quan cao nhất:**
| Feature A | Feature B | Pearson r |
|---|---|---:|
| `zone_3_now` | `zone_3_lag24h` | 0.9884 |
| `load_lag24h` | `load_lag48h` | 0.9590 |
| `load_now` | `load_lag24h` | 0.9589 |
| `load_now` | `load_lag48h` | 0.9503 |
| `load_now` | `load_lag168h` | 0.9469 |
| `load_lag48h` | `load_lag168h` | 0.9382 |
| `load_lag24h` | `load_lag168h` | 0.9353 |
| `zone_2_now` | `zone_2_lag24h` | 0.9254 |
| `temp_now` | `temp_lag24h` | 0.9242 |
| `load_now` | `load_lag1h` | 0.9171 |

**Top 10 VIF cao nhất (loại các cột vô hạn nếu có hoặc liệt kê trực tiếp):**
| Feature | R² với các cột khác | VIF |
|---|---:|---:|
| `load_now` | 1.000000 | ∞ (exact combo) |
| `load_lag1h` | 1.000000 | ∞ (exact combo) |
| `load_lag24h` | 1.000000 | ∞ (exact combo) |
| `load_diff_1h` | 1.000000 | ∞ (exact combo) |
| `load_diff_24h` | 1.000000 | ∞ (exact combo) |
| `temp_now` | 1.000000 | ∞ (exact combo) |
| `temp_lag24h` | 1.000000 | ∞ (exact combo) |
| `temp_diff_24h` | 1.000000 | ∞ (exact combo) |
| `zone_3_lag24h` | 0.980447 | 51.14 |
| `zone_3_now` | 0.979981 | 49.95 |

## 5. Tự tương quan ACF ở các mốc chu kỳ chính

| Lag | zone_1 | zone_2 | zone_3 |
|---:|---:|---:|---:|
| 1h | 0.9175 | 0.9368 | 0.9502 |
| 2h | 0.7323 | 0.7947 | 0.8431 |
| 12h | -0.4069 | -0.1154 | 0.1435 |
| 24h | 0.9595 | 0.9261 | 0.9885 |
| 48h | 0.9506 | 0.8958 | 0.9835 |
| 168h | 0.9468 | 0.9254 | 0.9560 |
