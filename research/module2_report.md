# Module 2 — Khám phá thống kê

- Dữ liệu: BTCUSDT 2021-01-01 → 2025-12-02; QQQ 1999-03-10 → 2025-12-02. Holdout (≥ 2025-12-03) đã cắt bởi `load()`.
- BTC 4h/1d gộp từ 1h (nến thiếu giờ bị bỏ: BTC_1h 43128 nến, BTC_4h 10782 nến, BTC_1d 1797 nến). QQQ dùng `close_adj` (split + cổ tức).
- Return = log return. Chỉ là thống kê mô tả, **không** phải kết quả chiến lược; không ghi `trials.csv`.
- Cấu hình: `{'acf_lags': 48, 'vol_window_days': 30, 'regime_ma': {'ma_long': 200, 'ma_mid': 50, 'slope_n': 20, 'slope_min': 0.01}, 'regime_momentum': {'n': 60, 'thr': 0.1}}`

## 1. Phân phối return

| | BTC_1h | BTC_4h | BTC_1d | QQQ_1d |
|---|---|---|---|---|
| n | 4.313e+04 | 1.078e+04 | 1796 | 6725 |
| mean | 2.657e-05 | 0.0001054 | 0.0006318 | 0.0003966 |
| std | 0.006441 | 0.01281 | 0.03089 | 0.01703 |
| ann_vol | 0.6029 | 0.5994 | 0.5902 | 0.2704 |
| skew | -0.1807 | -0.1281 | -0.105 | 0.006531 |
| excess_kurt | 17.18 | 8.594 | 3.74 | 6.57 |
| jarque_bera | 5.309e+05 | 3.321e+04 | 1050 | 1.21e+04 |
| jb_pvalue | 0 | 0 | 9.796e-229 | 0 |
| hill_alpha | 2.583 | 2.871 | 3.368 | 3.122 |
| min | -0.099 | -0.1098 | -0.1673 | -0.1276 |
| q0.1% | -0.03947 | -0.07605 | -0.1536 | -0.08606 |
| q1% | -0.01943 | -0.03949 | -0.08784 | -0.04923 |
| q99% | 0.01879 | 0.03828 | 0.09262 | 0.04867 |
| q99.9% | 0.03728 | 0.0674 | 0.1178 | 0.09984 |
| max | 0.1193 | 0.1374 | 0.1787 | 0.1557 |
| >3sd_obs | 837 | 223 | 33 | 116 |
| >3sd_normal | 116.4 | 29.11 | 4.849 | 18.16 |
| >4sd_obs | 371 | 84 | 8 | 46 |
| >4sd_normal | 2.732 | 0.6829 | 0.1138 | 0.426 |
| >5sd_obs | 179 | 37 | 3 | 20 |
| >5sd_normal | 0.02472 | 0.006181 | 0.00103 | 0.003855 |

`>ksd_obs` = số lần |r − mean| > k·std thực tế; `>ksd_normal` = số lần kỳ vọng nếu return là phân phối chuẩn. `hill_alpha` = chỉ số đuôi Hill (5% đuôi |r|): đuôi P(|r|>x) ~ x^−α, α càng nhỏ đuôi càng dày; α < 4 nghĩa là kurtosis lý thuyết không hữu hạn → con số kurtosis mẫu không ổn định.

![BTC_1h](fig/dist_BTC_1h.png)
![BTC_4h](fig/dist_BTC_4h.png)
![BTC_1d](fig/dist_BTC_1d.png)
![QQQ_1d](fig/dist_QQQ_1d.png)

## 2. Autocorrelation của return và 3. Volatility clustering

| | BTC_1h | BTC_4h | BTC_1d | QQQ_1d |
|---|---|---|---|---|
| acf_r_lag1 | -0.003635 | -0.02849 | -0.03921 | -0.05672 |
| dải_chuẩn | 0.009438 | 0.01888 | 0.04625 | 0.0239 |
| dải_robust_lag1 | 0.01844 | 0.02859 | 0.06002 | 0.0435 |
| số lag ngoài dải chuẩn (/48) | 15 | 11 | 5 | 12 |
| số lag ngoài dải robust (/48) | 3 | 4 | 5 | 5 |
| acf_abs_r_lag1 | 0.2812 | 0.2308 | 0.1463 | 0.2958 |
| acf_abs_r_lag48 | 0.1572 | 0.1343 | 0.0902 | 0.216 |

Kỳ vọng ngẫu nhiên: ~5% số lag (2.4/48) nằm ngoài dải 95% dù không có tự tương quan thật. Dải chuẩn ±1.96/√n giả định i.i.d.; khi có volatility clustering dải robust mới đúng. ACF của |r| dương và giảm chậm = volatility clustering.

![BTC_1h](fig/acf_BTC_1h.png)
![BTC_4h](fig/acf_BTC_4h.png)
![BTC_1d](fig/acf_BTC_1d.png)
![QQQ_1d](fig/acf_QQQ_1d.png)

![rolling vol](fig/rolling_vol.png)

## 4. Trạng thái thị trường BTC (D1) — định nghĩa TẠM

### MA (2021-08-08 → 2025-12-02, 1578 ngày)

| | % thời gian | số đợt | độ dài TB (ngày) | dài nhất | r(t+1) TB % | r(t+1) std % |
|---|---|---|---|---|---|---|
| down | 14.01 | 10 | 22.1 | 85 | -0.1404 | 3.458 |
| pullback_down | 4.436 | 9 | 7.778 | 23 | -0.1652 | 3.033 |
| pullback_up | 16.79 | 35 | 7.571 | 44 | -0.1484 | 2.532 |
| range | 32.07 | 27 | 18.74 | 78 | 0.2695 | 2.948 |
| up | 32.7 | 29 | 17.79 | 73 | 0.03732 | 2.401 |

**Markov chain (nhãn TẠM — tính lại khi Module 3 chốt regime)**

Số lần chuyển (hàng = hôm qua, cột = hôm nay):

| | down | pullback_down | pullback_up | range | up |
|---|---|---|---|---|---|
| down | 211 | 9 | 0 | 1 | 0 |
| pullback_down | 7 | 61 | 0 | 2 | 0 |
| pullback_up | 0 | 0 | 230 | 17 | 18 |
| range | 3 | 0 | 12 | 479 | 11 |
| up | 0 | 0 | 23 | 6 | 487 |

P(hôm nay | hôm qua) %:

| | down | pullback_down | pullback_up | range | up |
|---|---|---|---|---|---|
| down | 95.5 | 4.1 | 0.0 | 0.5 | 0.0 |
| pullback_down | 10.0 | 87.1 | 0.0 | 2.9 | 0.0 |
| pullback_up | 0.0 | 0.0 | 86.8 | 6.4 | 6.8 |
| range | 0.6 | 0.0 | 2.4 | 94.9 | 2.2 |
| up | 0.0 | 0.0 | 4.5 | 1.2 | 94.4 |

Thời gian ở lại kỳ vọng 1/(1−P_ii):

| | P(ở lại) | 1/(1−P) ngày | đợt thực tế TB (ngày) |
|---|---|---|---|
| down | 0.95 | 22.10 | 22.10 |
| pullback_down | 0.87 | 7.78 | 7.78 |
| pullback_up | 0.87 | 7.57 | 7.57 |
| range | 0.95 | 19.42 | 18.74 |
| up | 0.94 | 17.79 | 17.79 |

Hai cột cuối khớp **theo cấu tạo**, không phải bằng chứng Markov: P_ii ước lượng từ chính các đợt đó nên 1/(1−P̂) = số ngày / số lần rời đi ≈ độ dài đợt TB (lệch nhỏ do đợt cuối chưa kết thúc). Kiểm tra thật là G² dưới đây.


Kiểm tra tính Markov (H0: bậc 1 đủ, hôm kia không thêm thông tin): G² = 50.7, df = 26, p = 0.00262, n = 1576 bộ ba.

### Momentum (2021-03-02 → 2025-12-02, 1737 ngày)

| | % thời gian | số đợt | độ dài TB (ngày) | dài nhất | r(t+1) TB % | r(t+1) std % |
|---|---|---|---|---|---|---|
| down | 27.92 | 37 | 13.11 | 95 | -0.08497 | 3.502 |
| range | 31.38 | 76 | 7.171 | 80 | -0.06684 | 2.665 |
| up | 40.7 | 40 | 17.68 | 99 | 0.1992 | 2.797 |

**Markov chain (nhãn TẠM — tính lại khi Module 3 chốt regime)**

Số lần chuyển (hàng = hôm qua, cột = hôm nay):

| | down | range | up |
|---|---|---|---|
| down | 448 | 36 | 0 |
| range | 37 | 469 | 39 |
| up | 0 | 40 | 667 |

P(hôm nay | hôm qua) %:

| | down | range | up |
|---|---|---|---|
| down | 92.6 | 7.4 | 0.0 |
| range | 6.8 | 86.1 | 7.2 |
| up | 0.0 | 5.7 | 94.3 |

Thời gian ở lại kỳ vọng 1/(1−P_ii):

| | P(ở lại) | 1/(1−P) ngày | đợt thực tế TB (ngày) |
|---|---|---|---|
| down | 0.93 | 13.44 | 13.11 |
| range | 0.86 | 7.17 | 7.17 |
| up | 0.94 | 17.68 | 17.68 |

Hai cột cuối khớp **theo cấu tạo**, không phải bằng chứng Markov: P_ii ước lượng từ chính các đợt đó nên 1/(1−P̂) = số ngày / số lần rời đi ≈ độ dài đợt TB (lệch nhỏ do đợt cuối chưa kết thúc). Kiểm tra thật là G² dưới đây.


Kiểm tra tính Markov (H0: bậc 1 đủ, hôm kia không thêm thông tin): G² = 63.7, df = 6, p = 7.77e-12, n = 1735 bộ ba.

### Hai định nghĩa đồng ý đến đâu (% số ngày, hàng = MA, cột = Momentum)

| | down | range | up |
|---|---|---|---|
| down | 10.6 | 3.3 | 0.1 |
| pullback_down | 1.6 | 1.8 | 1.1 |
| pullback_up | 2.8 | 9.7 | 4.3 |
| range | 11.0 | 9.0 | 12.0 |
| up | 0.0 | 9.6 | 23.1 |

`r(t+1)` chỉ để mô tả: ước lượng từ ít đợt, các ngày phụ thuộc nhau, không có kiểm định — **không** dùng làm bằng chứng edge.

![regimes](fig/regimes.png)
