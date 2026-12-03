# Báo cáo chất lượng dữ liệu

Sinh tự động bởi `python -m lab.data.download`. Chỉ báo cáo, dữ liệu KHÔNG bị sửa.

| Dataset | Số dòng | Từ | Đến | Vấn đề |
|---|---|---|---|---|
| BTCUSDT_last_1h | 51888 | 2021-01-01 00:00:00+00:00 | 2026-12-02 23:00:00+00:00 | ngoai_lai: 154 |
| BTCUSDT_mark_1h | 51888 | 2021-01-01 00:00:00+00:00 | 2026-12-02 23:00:00+00:00 | ngoai_lai: 158 |
| BTCUSDT last vs mark 1h | — | — | — | không có |
| BTCUSDT_last_4h | 12972 | 2021-01-01 00:00:00+00:00 | 2026-12-02 20:00:00+00:00 | ngoai_lai: 28 |
| BTCUSDT_mark_4h | 12972 | 2021-01-01 00:00:00+00:00 | 2026-12-02 20:00:00+00:00 | ngoai_lai: 26 |
| BTCUSDT last vs mark 4h | — | — | — | không có |
| BTCUSDT_last_1d | 2162 | 2021-01-01 00:00:00+00:00 | 2026-12-02 00:00:00+00:00 | không có |
| BTCUSDT_mark_1d | 2162 | 2021-01-01 00:00:00+00:00 | 2026-12-02 00:00:00+00:00 | không có |
| BTCUSDT last vs mark 1d | — | — | — | không có |
| BTCUSDT_funding | 6486 | 2021-01-01 00:00:00.002000+00:00 | 2026-12-02 16:00:00+00:00 | thieu_gia_tri: 3100 |
| BTCUSDT funding rate: vision vs API | — | — | — | không có |
| BTCUSDT 1h 2024-06: vision vs API | — | — | — | không có |
| QQQUSDT_last_1h | 5771 | 2026-04-06 13:00:00+00:00 | 2026-12-02 23:00:00+00:00 | ngoai_lai: 18 |
| QQQ_1d | 6977 | 1999-03-10 21:00:00+00:00 | 2026-12-02 21:00:00+00:00 | ngoai_lai: 5 |
| QQQ vs chỉ số ^NDX (lợi nhuận ngày) | — | — | — | lech_loi_nhuan: 145 |
| QQQ: close_adj Yahoo vs tự tính từ cổ tức | — | — | — | không có |

## Ghi chú

- BTCUSDT markPriceKlines 1h 2021-07-01: vision thiếu 24 nến → bù từ API
- BTCUSDT markPriceKlines 1h 2021-07-24: vision thiếu 24 nến → bù từ API
- BTCUSDT markPriceKlines 1h 2021-07-25: vision thiếu 24 nến → bù từ API
- BTCUSDT markPriceKlines 1h 2021-07-26: vision thiếu 24 nến → bù từ API
- BTCUSDT markPriceKlines 1h 2021-07-27: vision thiếu 24 nến → bù từ API
- BTCUSDT markPriceKlines 1h 2022-07-31: vision thiếu 24 nến → bù từ API
- BTCUSDT markPriceKlines 1h 2022-10-02: vision thiếu 24 nến → bù từ API
- BTCUSDT markPriceKlines 1h 2023-02-24: vision thiếu 24 nến → bù từ API
- BTCUSDT markPriceKlines 1h 2026-06-29: vision thiếu 24 nến → bù từ API
- BTCUSDT markPriceKlines 4h 2021-07-01: vision thiếu 6 nến → bù từ API
- BTCUSDT markPriceKlines 4h 2021-07-24: vision thiếu 6 nến → bù từ API
- BTCUSDT markPriceKlines 4h 2021-07-25: vision thiếu 6 nến → bù từ API
- BTCUSDT markPriceKlines 4h 2021-07-26: vision thiếu 6 nến → bù từ API
- BTCUSDT markPriceKlines 4h 2021-07-27: vision thiếu 6 nến → bù từ API
- BTCUSDT markPriceKlines 4h 2022-07-31: vision thiếu 6 nến → bù từ API
- BTCUSDT markPriceKlines 4h 2022-10-02: vision thiếu 6 nến → bù từ API
- BTCUSDT markPriceKlines 4h 2023-02-24: vision thiếu 6 nến → bù từ API
- BTCUSDT markPriceKlines 4h 2026-06-29: vision thiếu 6 nến → bù từ API
- BTCUSDT markPriceKlines 1d 2021-07-01: vision thiếu 1 nến → bù từ API
- BTCUSDT markPriceKlines 1d 2021-07-24: vision thiếu 1 nến → bù từ API
- BTCUSDT markPriceKlines 1d 2021-07-25: vision thiếu 1 nến → bù từ API
- BTCUSDT markPriceKlines 1d 2021-07-26: vision thiếu 1 nến → bù từ API
- BTCUSDT markPriceKlines 1d 2021-07-27: vision thiếu 1 nến → bù từ API
- BTCUSDT markPriceKlines 1d 2022-07-31: vision thiếu 1 nến → bù từ API
- BTCUSDT markPriceKlines 1d 2022-10-02: vision thiếu 1 nến → bù từ API
- BTCUSDT markPriceKlines 1d 2023-02-24: vision thiếu 1 nến → bù từ API
- BTCUSDT markPriceKlines 1d 2026-06-29: vision thiếu 1 nến → bù từ API
- BTCUSDT funding: 6 dòng mới nhất chỉ có trên API (vision chưa có file tháng này)
- fundingInfo (2026-12-03): BTCUSDT = 8 giờ
- QQQ: nguồn Yahoo chart API (raw: QQQ_chart_2026-12-03.json), đối chiếu ^NDX (7022 phiên). Split: 2000-03-20 2:1; 90 lần cổ tức. close = điều chỉnh split; close_raw = giá thật; close_adj = split + cổ tức. Không kiểm tra gap (chưa có lịch nghỉ lễ Mỹ trước 2026). Stooq/Nasdaq.com/FRED không tải tự động được ngày 2026-12-03.

## Chi tiết (tối đa 20 dòng mỗi loại)

### BTCUSDT_last_1h

| check | time | detail |
|---|---|---|
| ngoai_lai | 2021-01-02 20:00:00+00:00 | log return -0.0689, điểm 20.2 |
| ngoai_lai | 2021-01-05 03:00:00+00:00 | log return -0.0359, điểm 10.6 |
| ngoai_lai | 2021-01-06 04:00:00+00:00 | log return +0.0370, điểm 10.9 |
| ngoai_lai | 2021-01-06 20:00:00+00:00 | log return +0.0358, điểm 10.5 |
| ngoai_lai | 2021-01-08 02:00:00+00:00 | log return -0.0395, điểm 11.6 |
| ngoai_lai | 2021-01-08 10:00:00+00:00 | log return +0.0357, điểm 10.5 |
| ngoai_lai | 2021-01-11 06:00:00+00:00 | log return -0.0595, điểm 17.5 |
| ngoai_lai | 2021-01-11 07:00:00+00:00 | log return +0.0438, điểm 12.9 |
| ngoai_lai | 2021-01-11 13:00:00+00:00 | log return -0.0434, điểm 12.8 |
| ngoai_lai | 2021-01-11 15:00:00+00:00 | log return -0.0525, điểm 15.4 |
| ngoai_lai | 2021-01-11 20:00:00+00:00 | log return +0.0369, điểm 10.8 |
| ngoai_lai | 2021-01-12 13:00:00+00:00 | log return -0.0495, điểm 14.6 |
| ngoai_lai | 2021-01-13 00:00:00+00:00 | log return -0.0449, điểm 13.2 |
| ngoai_lai | 2021-01-13 07:00:00+00:00 | log return +0.0350, điểm 10.3 |
| ngoai_lai | 2021-01-15 15:00:00+00:00 | log return -0.0359, điểm 10.5 |
| ngoai_lai | 2021-01-21 08:00:00+00:00 | log return -0.0413, điểm 12.1 |
| ngoai_lai | 2021-01-21 14:00:00+00:00 | log return -0.0346, điểm 10.2 |
| ngoai_lai | 2021-01-22 00:00:00+00:00 | log return -0.0437, điểm 12.8 |
| ngoai_lai | 2021-01-29 08:00:00+00:00 | log return +0.1193, điểm 35.0 |
| ngoai_lai | 2021-02-08 12:00:00+00:00 | log return +0.0967, điểm 28.4 |
| ngoai_lai | … | còn 134 dòng nữa |

### BTCUSDT_mark_1h

| check | time | detail |
|---|---|---|
| ngoai_lai | 2021-01-02 20:00:00+00:00 | log return -0.0686, điểm 20.2 |
| ngoai_lai | 2021-01-04 07:00:00+00:00 | log return -0.0340, điểm 10.0 |
| ngoai_lai | 2021-01-05 03:00:00+00:00 | log return -0.0356, điểm 10.5 |
| ngoai_lai | 2021-01-06 04:00:00+00:00 | log return +0.0368, điểm 10.8 |
| ngoai_lai | 2021-01-06 20:00:00+00:00 | log return +0.0340, điểm 10.0 |
| ngoai_lai | 2021-01-08 02:00:00+00:00 | log return -0.0394, điểm 11.6 |
| ngoai_lai | 2021-01-08 10:00:00+00:00 | log return +0.0359, điểm 10.6 |
| ngoai_lai | 2021-01-11 06:00:00+00:00 | log return -0.0611, điểm 18.0 |
| ngoai_lai | 2021-01-11 07:00:00+00:00 | log return +0.0450, điểm 13.2 |
| ngoai_lai | 2021-01-11 11:00:00+00:00 | log return -0.0346, điểm 10.2 |
| ngoai_lai | 2021-01-11 13:00:00+00:00 | log return -0.0427, điểm 12.6 |
| ngoai_lai | 2021-01-11 15:00:00+00:00 | log return -0.0524, điểm 15.5 |
| ngoai_lai | 2021-01-11 20:00:00+00:00 | log return +0.0359, điểm 10.6 |
| ngoai_lai | 2021-01-12 13:00:00+00:00 | log return -0.0498, điểm 14.7 |
| ngoai_lai | 2021-01-13 00:00:00+00:00 | log return -0.0476, điểm 14.0 |
| ngoai_lai | 2021-01-13 07:00:00+00:00 | log return +0.0347, điểm 10.2 |
| ngoai_lai | 2021-01-15 15:00:00+00:00 | log return -0.0364, điểm 10.7 |
| ngoai_lai | 2021-01-21 08:00:00+00:00 | log return -0.0406, điểm 12.0 |
| ngoai_lai | 2021-01-21 14:00:00+00:00 | log return -0.0348, điểm 10.3 |
| ngoai_lai | 2021-01-22 00:00:00+00:00 | log return -0.0451, điểm 13.3 |
| ngoai_lai | … | còn 138 dòng nữa |

### BTCUSDT_last_4h

| check | time | detail |
|---|---|---|
| ngoai_lai | 2021-01-11 00:00:00+00:00 | log return -0.0746, điểm 10.9 |
| ngoai_lai | 2021-01-11 12:00:00+00:00 | log return -0.0790, điểm 11.6 |
| ngoai_lai | 2021-01-11 20:00:00+00:00 | log return +0.0924, điểm 13.5 |
| ngoai_lai | 2021-01-21 08:00:00+00:00 | log return -0.0728, điểm 10.6 |
| ngoai_lai | 2021-01-29 08:00:00+00:00 | log return +0.1374, điểm 20.0 |
| ngoai_lai | 2021-01-29 16:00:00+00:00 | log return -0.0789, điểm 11.5 |
| ngoai_lai | 2021-02-08 12:00:00+00:00 | log return +0.1031, điểm 15.0 |
| ngoai_lai | 2021-02-08 20:00:00+00:00 | log return +0.0738, điểm 10.7 |
| ngoai_lai | 2021-02-23 08:00:00+00:00 | log return -0.0688, điểm 10.1 |
| ngoai_lai | 2021-02-23 20:00:00+00:00 | log return +0.0716, điểm 10.4 |
| ngoai_lai | 2021-04-18 00:00:00+00:00 | log return -0.0913, điểm 13.3 |
| ngoai_lai | 2021-05-12 20:00:00+00:00 | log return -0.0937, điểm 13.7 |
| ngoai_lai | 2021-05-17 00:00:00+00:00 | log return -0.0769, điểm 11.2 |
| ngoai_lai | 2021-05-19 20:00:00+00:00 | log return -0.0698, điểm 10.2 |
| ngoai_lai | 2021-05-21 12:00:00+00:00 | log return -0.1098, điểm 16.0 |
| ngoai_lai | 2021-07-26 00:00:00+00:00 | log return +0.0790, điểm 11.5 |
| ngoai_lai | 2021-09-07 12:00:00+00:00 | log return -0.0891, điểm 13.0 |
| ngoai_lai | 2021-09-24 08:00:00+00:00 | log return -0.0759, điểm 11.1 |
| ngoai_lai | 2021-10-06 12:00:00+00:00 | log return +0.0700, điểm 10.2 |
| ngoai_lai | 2021-12-04 04:00:00+00:00 | log return -0.0960, điểm 14.0 |
| ngoai_lai | … | còn 8 dòng nữa |

### BTCUSDT_mark_4h

| check | time | detail |
|---|---|---|
| ngoai_lai | 2021-01-11 00:00:00+00:00 | log return -0.0757, điểm 11.0 |
| ngoai_lai | 2021-01-11 12:00:00+00:00 | log return -0.0784, điểm 11.4 |
| ngoai_lai | 2021-01-11 20:00:00+00:00 | log return +0.0926, điểm 13.4 |
| ngoai_lai | 2021-01-21 08:00:00+00:00 | log return -0.0729, điểm 10.6 |
| ngoai_lai | 2021-01-29 08:00:00+00:00 | log return +0.1381, điểm 20.0 |
| ngoai_lai | 2021-01-29 16:00:00+00:00 | log return -0.0790, điểm 11.5 |
| ngoai_lai | 2021-02-08 12:00:00+00:00 | log return +0.1033, điểm 15.0 |
| ngoai_lai | 2021-02-08 20:00:00+00:00 | log return +0.0731, điểm 10.6 |
| ngoai_lai | 2021-02-23 20:00:00+00:00 | log return +0.0719, điểm 10.4 |
| ngoai_lai | 2021-04-18 00:00:00+00:00 | log return -0.0906, điểm 13.2 |
| ngoai_lai | 2021-05-12 20:00:00+00:00 | log return -0.0929, điểm 13.5 |
| ngoai_lai | 2021-05-17 00:00:00+00:00 | log return -0.0783, điểm 11.4 |
| ngoai_lai | 2021-05-19 20:00:00+00:00 | log return -0.0703, điểm 10.2 |
| ngoai_lai | 2021-05-21 12:00:00+00:00 | log return -0.1111, điểm 16.2 |
| ngoai_lai | 2021-07-26 00:00:00+00:00 | log return +0.0786, điểm 11.4 |
| ngoai_lai | 2021-09-07 12:00:00+00:00 | log return -0.0889, điểm 12.9 |
| ngoai_lai | 2021-09-24 08:00:00+00:00 | log return -0.0768, điểm 11.2 |
| ngoai_lai | 2021-10-06 12:00:00+00:00 | log return +0.0701, điểm 10.2 |
| ngoai_lai | 2021-12-04 04:00:00+00:00 | log return -0.0967, điểm 14.1 |
| ngoai_lai | 2022-06-19 08:00:00+00:00 | log return +0.0730, điểm 10.6 |
| ngoai_lai | … | còn 6 dòng nữa |

### BTCUSDT_funding

| check | time | detail |
|---|---|---|
| thieu_gia_tri | 2021-01-01 00:00:00.002000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-01 08:00:00.006000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-01 16:00:00.003000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-02 00:00:00+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-02 08:00:00+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-02 16:00:00.006000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-03 00:00:00.018000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-03 08:00:00+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-03 16:00:00.002000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-04 00:00:00+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-04 08:00:00+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-04 16:00:00+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-05 00:00:00.020000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-05 08:00:00.003000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-05 16:00:00.003000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-06 00:00:00.010000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-06 08:00:00.003000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-06 16:00:00+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-07 00:00:00.007000+00:00 | mark_price trống |
| thieu_gia_tri | 2021-01-07 08:00:00+00:00 | mark_price trống |
| thieu_gia_tri | … | còn 3080 dòng nữa |

### QQQUSDT_last_1h

| check | time | detail |
|---|---|---|
| ngoai_lai | 2026-04-07 22:00:00+00:00 | log return +0.0193, điểm 14.5 |
| ngoai_lai | 2026-06-09 14:00:00+00:00 | log return -0.0151, điểm 11.4 |
| ngoai_lai | 2026-06-09 15:00:00+00:00 | log return -0.0191, điểm 14.4 |
| ngoai_lai | 2026-06-11 17:00:00+00:00 | log return +0.0155, điểm 11.7 |
| ngoai_lai | 2026-06-24 20:00:00+00:00 | log return +0.0191, điểm 14.4 |
| ngoai_lai | 2026-06-25 13:00:00+00:00 | log return -0.0297, điểm 22.5 |
| ngoai_lai | 2026-07-29 19:00:00+00:00 | log return -0.0253, điểm 19.1 |
| ngoai_lai | 2026-11-04 14:00:00+00:00 | log return +0.0138, điểm 10.4 |
| ngoai_lai | 2026-11-05 14:00:00+00:00 | log return -0.0274, điểm 20.7 |
| ngoai_lai | 2026-11-05 15:00:00+00:00 | log return -0.0201, điểm 15.2 |
| ngoai_lai | 2026-11-05 20:00:00+00:00 | log return -0.0134, điểm 10.2 |
| ngoai_lai | 2026-11-09 14:00:00+00:00 | log return +0.0166, điểm 12.5 |
| ngoai_lai | 2026-11-17 15:00:00+00:00 | log return -0.0145, điểm 11.0 |
| ngoai_lai | 2026-11-19 15:00:00+00:00 | log return -0.0148, điểm 11.2 |
| ngoai_lai | 2026-11-20 15:00:00+00:00 | log return -0.0204, điểm 15.5 |
| ngoai_lai | 2026-11-23 13:00:00+00:00 | log return +0.0293, điểm 22.0 |
| ngoai_lai | 2026-11-25 17:00:00+00:00 | log return +0.0160, điểm 12.0 |
| ngoai_lai | 2026-11-27 14:00:00+00:00 | log return -0.0161, điểm 12.2 |

### QQQ_1d

| check | time | detail |
|---|---|---|
| ngoai_lai | 2000-01-07 21:00:00+00:00 | log return +0.1166, điểm 10.5 |
| ngoai_lai | 2001-01-03 21:00:00+00:00 | log return +0.1557, điểm 14.1 |
| ngoai_lai | 2008-10-13 20:00:00+00:00 | log return +0.1148, điểm 10.4 |
| ngoai_lai | 2020-03-16 20:00:00+00:00 | log return -0.1276, điểm 11.8 |
| ngoai_lai | 2025-04-09 20:00:00+00:00 | log return +0.1134, điểm 10.3 |

### QQQ vs chỉ số ^NDX (lợi nhuận ngày)

| check | time | detail |
|---|---|---|
| lech_loi_nhuan | 1999-04-19 20:00:00+00:00 | QQQ -4.69% vs NDX -5.70% |
| lech_loi_nhuan | 1999-04-21 20:00:00+00:00 | QQQ +4.94% vs NDX +3.72% |
| lech_loi_nhuan | 1999-07-27 20:00:00+00:00 | QQQ +2.01% vs NDX +3.37% |
| lech_loi_nhuan | 1999-09-14 20:00:00+00:00 | QQQ +0.55% vs NDX +1.59% |
| lech_loi_nhuan | 1999-10-20 20:00:00+00:00 | QQQ +3.05% vs NDX +4.40% |
| lech_loi_nhuan | 1999-10-21 20:00:00+00:00 | QQQ +1.63% vs NDX +0.44% |
| lech_loi_nhuan | 1999-11-22 21:00:00+00:00 | QQQ -1.53% vs NDX +0.69% |
| lech_loi_nhuan | 1999-11-23 21:00:00+00:00 | QQQ +0.46% vs NDX -1.63% |
| lech_loi_nhuan | 1999-12-01 21:00:00+00:00 | QQQ +2.17% vs NDX +1.03% |
| lech_loi_nhuan | 1999-12-21 21:00:00+00:00 | QQQ +5.38% vs NDX +4.09% |
| lech_loi_nhuan | 1999-12-22 21:00:00+00:00 | QQQ -0.31% vs NDX +0.96% |
| lech_loi_nhuan | 2000-01-03 21:00:00+00:00 | QQQ +3.69% vs NDX +2.23% |
| lech_loi_nhuan | 2000-01-05 21:00:00+00:00 | QQQ -2.55% vs NDX -1.10% |
| lech_loi_nhuan | 2000-01-06 21:00:00+00:00 | QQQ -6.87% vs NDX -4.75% |
| lech_loi_nhuan | 2000-01-07 21:00:00+00:00 | QQQ +12.37% vs NDX +5.65% |
| lech_loi_nhuan | 2000-01-10 21:00:00+00:00 | QQQ +2.78% vs NDX +5.32% |
| lech_loi_nhuan | 2000-01-13 21:00:00+00:00 | QQQ +6.03% vs NDX +3.85% |
| lech_loi_nhuan | 2000-01-19 21:00:00+00:00 | QQQ +2.26% vs NDX +0.88% |
| lech_loi_nhuan | 2000-01-20 21:00:00+00:00 | QQQ -0.98% vs NDX +1.34% |
| lech_loi_nhuan | 2000-01-21 21:00:00+00:00 | QQQ +1.25% vs NDX +0.21% |
| lech_loi_nhuan | … | còn 125 dòng nữa |
