# Bài 14 — Entry Timing (tầng 2), bước 1: event study trên BTC, không dùng sổ lệnh (khai báo trước)

Khai báo 2026-12-07, **trước khi tính kết quả**. Cấu trúc ba tầng: SPEC mục 11. Dữ liệu: `data_sources.md`.
`[~]` = mặc định Claude Code chọn khi chủ dự án yêu cầu làm ngay ("làm cả 3, tôi cần kết quả"); ghi rõ để duyệt lại,
nhưng **không được đổi sau khi đã xem kết quả**.

## Phạm vi bước 1
- **Chỉ BTCUSDT perp**, 2021-01-01 → 2025-12-02 (holdout cắt). Train → 2023-12-31, validation 2024-01-01 →.
- **Chỉ các thành phần không cần sổ lệnh** của hai setup: liquidity, sweep, close-through, executed volume (delta
  taker), micro structure break. Limit order tồn tại / replenish / bị rút: **UNVERIFIED** (chờ L2 tự ghi, bước 3).
- NQ/ES: chờ báo giá Databento (chủ dự án tạo tài khoản), không có trong bước 1.
- Event study = lợi nhuận **GROSS** sau sự kiện, so với ngưỡng chi phí. Chưa phải backtest; biến thể đạt mới sang
  bước 2 (backtest đầy đủ bằng engine, khai báo bổ sung trước khi chạy).

## Dữ liệu
- M5: `BTCUSDT_flow_5m` (OHLCV + taker buy). M15: `BTCUSDT_last_15m` + `BTCUSDT_flow_15m`. H1: gộp từ M15.
- Delta của nến = 2 × taker_buy − volume (mua chủ động − bán chủ động).

## Tầng 1 (bias) — cố định, không tối ưu
- `momentum.mtf_direction`, biến thể chính bài 13 (B + lọc dài hạn, 130/65/14/2), trên D1 UTC.
- Bias cho nến entry tại thời điểm τ = hướng của nến D1 **đã đóng** gần nhất (`mtf.align_closed`). Bias = 0 → không
  có sự kiện có điều kiện.

## Vùng liquidity (một pool chung `[~]`; báo cáo theo loại chỉ để mô tả)
| Loại | Định nghĩa | Biết từ |
|---|---|---|
| PDH / PDL | high / low ngày UTC trước | 00:00 UTC |
| PWH / PWL | high / low tuần ISO (UTC) trước | 00:00 UTC thứ Hai |
| Asia H/L | phiên 20:00–00:00 New York (SPEC mục 9) | đóng nến cuối phiên |
| London H/L | phiên 02:00–05:00 New York | đóng nến cuối phiên |
| Swing H4 | fractal n = 3 trên H4 | đóng nến H4 xác nhận |
| Equal highs / lows | 2 swing H4 cùng loại, chênh ≤ 0.1 × ATR(14, H4), cách nhau ≥ 5 nến H4; mức = cực trị của cặp | khi swing thứ hai được biết |
- Tuổi tối đa 5 ngày `[~]`. Mức **phía trên** giá là buy-side (high), **phía dưới** là sell-side (low).
- Mỗi mức tạo **tối đa 1 sự kiện mỗi biến thể setup**; mức được "dùng" khi đã tạo sự kiện.

## Setup (d = hướng bias; tất cả chỉ dùng nến đã đóng)
**Liquidity Breakout (LB)** — mức nằm phía d (long: một high phía trên).
- LB0: nến t là nến đầu tiên **đóng cửa** vượt mức (close·d > level·d) kể từ khi mức được biết.
- LB1: LB0 + executed volume ủng hộ: delta_t·d > 0 **và** volume_t ≥ trung vị volume 96 nến trước `[~]`.
- LB2: LB1 + acceptance: 2 nến kế tiếp đều đóng cửa vượt mức `[~]`; sự kiện ở đóng nến thứ 2.
**Absorption Rejection (AR)** — mức nằm phía −d (long: một low phía dưới).
- AR0: nến t quét mức (low_t < level với long) và **đóng cửa quay lại** (close_t > level).
- AR1: AR0 + hấp thụ (bản không sổ lệnh): bên chủ động đẩy ngược hướng mạnh (delta_t·d < 0 và |delta_t| ≥ phân vị 75
  của |delta| 96 nến trước `[~]`) nhưng giá vẫn đóng quay lại → lực chủ động không tạo được tiến triển giá.
- AR2: AR1 + micro structure break: trong 3 nến kế tiếp có nến đóng cửa vượt high của nến quét (long) `[~]`; sự kiện
  ở đóng nến đó.
- Không có: limit order còn tồn tại / replenish (cần L2), phân kỳ CVD nhiều nến (để bước sau, tránh thêm test).

## Cửa sổ và giới hạn
- Sự kiện chính: nến sự kiện **đóng trong 09:00–12:00 New York** `[~]` (bao 21:20–23:00 giờ VN ở cả hai mùa:
  mùa đông = 09:20–11:00 NY, mùa hè = 10:20–12:00 NY). Mọi giờ: chỉ mô tả.
- Tối đa **1 sự kiện mỗi ngày** cho mỗi (setup, biến thể, khung) — lấy sự kiện đầu tiên (C9: ưu tiên 1 lệnh/ngày).
- Khung: **M5, M15, H1** (RQ-E1), mỗi khung là một test riêng.

## Kết quả đo
- r(h) = d × log(open[t+h] / open[t+1]) — vào ở giá mở nến sau sự kiện. **h chính = 4 giờ** `[~]`; 1 giờ và 24 giờ
  chỉ mô tả. Đơn vị bps.
- Ngưỡng chi phí: **12 bps** khứ hồi (taker 5 + 5 bps + trượt giá 2 bps, như bài 5).

## Kiểm định (họ E, 18 test = 2 setup × 3 biến thể × 3 khung)
- H0: mean r(4h) ≤ 12 bps. Block bootstrap trên chuỗi sự kiện theo thời gian (khối 5, 10, 20; 10 000 lần; seed 0);
  p = **lớn nhất** trong ba độ dài khối. Holm trên 18.
- **Đạt bước 1:** Holm p < 0.05, mean > 12 bps ở **cả** train và validation, ≥ 100 sự kiện.
- **H-B (bias có giúp không):** với mỗi test, cùng setup không lọc bias (hướng = hướng tự nhiên của setup) → chênh
  lệch mean, CI bootstrap. Chỉ mô tả ở bước 1.
- Mỗi test ghi một dòng vào `research/trials.csv` (strategy `a14_event`). Tổng trial tăng 18.

## Sau bước 1
- Có biến thể đạt → khai báo bước 2 (SL sau điểm sweep / cấu trúc + buffer, TP liquidity đối diện ≥ 1.5R sau chi phí,
  giữ qua đêm, engine BTC) **trước khi chạy**.
- Không có biến thể đạt → ghi kết quả âm; phần L2 vẫn kiểm tra được khi đủ dữ liệu tự ghi (bước 3).
- **Holdout:** chủ dự án cho phép (2026-12-07). Chỉ dùng **một lần**, cho luật đã chốt sau bước 2, không dùng để thiết kế.
