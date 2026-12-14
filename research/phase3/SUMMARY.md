# Phase 3 — tổng kết Momentum, Volatility, Monte Carlo (2026-12-10)

Báo cáo chi tiết: `REPORT_BTCUSDT.md`, `REPORT_QQQUSDT.md`, `REPORT_XAUUSD.md`. Thiết kế khai báo trước: `design.md`,
`design_xau_gate.md`. Trạng thái dashboard: `output/dashboard_status.json` (`python -m research.phase3.dashboard`).

Phase 3 tạo các trial **T00325–T00339** (BTC, QQQ). XAUUSD: xem §6. Không trial cũ nào bị sửa. Các lần chạy lại sau
counter-review là trial mới, và các trial cũ vẫn được tính vào multiple testing.

## 1. Tổng quan trạng thái

| | BTCUSDT | QQQUSDT | XAUUSD (Dukascopy spot) |
|---|---|---|---|
| dữ liệu | đạt (audit 2026-12-09, không lặp lại) | đạt; phí cá nhân CHƯA xác minh | BID đủ 263 tháng; **cổng không đạt G5, G6** |
| momentum | **NOT VALIDATED** (underpowered) | EXPLORATORY (245 ngày) | xem §6 |
| volatility | **PARTIAL**: EWMA94 thắng RW30 | EXPLORATORY: RW30 không bị vượt | xem §6 |
| momentum × vol | NOT VALIDATED (không cải thiện) | bảng trạng thái BLOCKED; 4 kiểm định EXPLORATORY, không cải thiện | xem §6 |
| Monte Carlo đường giá | **PARTIAL**: FHS hiệu chỉnh đuôi ở 1–2 ngày | BLOCKED (< 250 residual) | xem §6 |
| Monte Carlo lệnh | STRATEGY_NOT_VALIDATED | STRATEGY_NOT_VALIDATED (không có lệnh) | STRATEGY_NOT_VALIDATED |
| tín hiệu giao dịch | **không có** | **không có** | **không có** |

Không có mục nào đạt VERIFIED. Lý do: BTC chỉ còn dữ liệu đã khám phá và dữ liệu đã mở holdout. QQQUSDT có toàn bộ
dữ liệu sau cutoff. XAUUSD là tài liệu tham chiếu, không phải công cụ giao dịch.

## 2. Momentum — so sánh

- **BTC.** 24 kiểm định gồm ROC/log-return, chuẩn hoá theo vol, phân vị; lookback 130/65/14/2; horizon 1 và 2 ngày.
  - Mọi Holm p = 1.00. IC validation nằm trong −0.044 … +0.019.
  - Độ chính xác hướng không vượt tỉ lệ "luôn đoán tăng".
  - Variance ratio quanh 1, nên không có tiếp diễn hay đảo chiều có ý nghĩa.
- **ROC so với log-return:** về mặt xếp hạng, hai cách này giống hệt nhau (hàm đơn điệu), nên chỉ cần kiểm định một.
- **Chuẩn hoá theo volatility** không thay đổi kết luận: IC thay đổi tối đa 0.02.
- **Không horizon nào có ý nghĩa.** Momentum không có giá trị dự báo cả trước lẫn sau khi điều chỉnh theo vol.
- **Dài hạn mâu thuẫn trung hạn** (130 dương, 65 âm): lợi suất sau đó âm ở cả discovery lẫn validation. Đây chỉ là giả
  thuyết đáng kiểm định riêng, không phải tín hiệu: một trong rất nhiều so sánh, và CI phần lớn chứa 0.
- **Trung hạn âm, ngắn hạn dương** trên BTC: thường là **nhịp hồi trong xu hướng giảm**. Khoảng 75 % trường hợp z65
  vẫn âm sau 20 ngày. Lợi suất sau đó không khác 0 có ý nghĩa.
- **QQQUSDT:** mọi IC âm, nghiêng về đảo chiều. Nhưng mẫu khoảng 98 ngày chỉ phát hiện được IC ≥ 0.28 (0.36 sau Holm),
  nên chưa kết luận được.
- **Khả năng dự báo hướng ≠ khả năng tạo lợi nhuận.** Ngay cả khi có IC 0.04–0.08, phí 1–2 ngày (QQQUSDT) đã ăn hết.

## 3. Volatility — so sánh (cùng mẫu, cùng target, horizon 1–2 ngày)

- **BTC.** Quy tắc khai báo chọn **EWMA94**.
  - HAR-RV (15 phút) có QLIKE thấp nhất ở cả hai horizon và phản ứng với cú sốc sau 1 ngày (các mô hình khác: nhiều
    tuần).
  - Nhưng HAR-RV không tốt hơn EWMA một cách có ý nghĩa (p 0.051 / 0.071). Đây là ứng viên số 1 để kiểm định forward.
  - GJR không vượt RW30 sau Holm.
- **Mức độ sát thực tế:** EWMA thắng RW30 cả 4 năm. σ thấp hơn thực tế khoảng 7 %; sau giai đoạn yên tĩnh khoảng 16 %.
- **Tail risk:** mọi mô hình dùng phân phối chuẩn đều đánh giá thấp đuôi (VaR 1 % bị vượt 1.1–2.4 %). Dùng residual
  thực nghiệm (FHS) sửa được ở 1–2 ngày.
- **QQQUSDT:** RW30 ≥ EWMA. σ thấp hơn thực tế khoảng 15 %. GJR/HAR BLOCKED.
- **Đầu ra dùng được** (dashboard), mỗi mục có nhãn và cảnh báo "không phải mục tiêu giá":
  - σ 1 và 2 ngày, rv21;
  - chế độ và phân vị;
  - dải xác suất FHS 80/90/98 % cho giá đóng cửa;
  - dải bất định |r|/σ.

## 4. Kết hợp Momentum + Volatility

- BTC: 4 kiểm định khai báo trước, mọi Holm p = 1.00. Trung bình các trạng thái đổi dấu giữa discovery và validation.
- QQQ: 4 kiểm định, không cái nào có ý nghĩa sau Holm. Lọc theo vol làm tỉ lệ đúng giảm, không tăng.
- **Kết hợp không cải thiện khả năng dự báo hướng ngoài mẫu.**
- Volatility vẫn có ích cho *quy mô rủi ro* (độ rộng phân phối, drawdown), không có ích cho *hướng*.

## 5. Monte Carlo

- **Đường giá (BTC, walk-forward 2022–2025, 1 132 gốc cùng mẫu):**
  - **FHS (EWMA hoặc GJR) hiệu chỉnh đuôi tốt nhất ở 1–5 ngày**: vượt VaR 1 % ở 0.8–1.5 %, dải 98 % phủ 96–98 %.
  - Phân phối chuẩn: vượt VaR 1 % ở 1.7–2.1 %.
  - Bootstrap không điều kiện thì quá rộng.
  - Ở 10–20 ngày mọi phương pháp phủ thiếu, vì chế độ biến động thay đổi.
  - Max drawdown 20 ngày: P(MDD ≥ 10 %) dự báo 0.42, thực tế 0.39.
- **Lệnh thật** (BTC T00101–T00104):
  - mean R có CI chứa 0, P(lỗ) 0.30–0.63;
  - chuỗi thua p95 là 11–17 lệnh;
  - ở 1 % rủi ro/lệnh, P(DD ≥ 20 %) tới 26 %.
  - **STRATEGY_NOT_VALIDATED.**

## 6. XAUUSD

**BLOCKED: cổng dữ liệu G1–G7 không đạt** (`output/XAU/gate.json`, chạy 2026-12-10 khi đã có đủ 263/263 tháng BID).

| | kết quả | ngưỡng | đạt |
|---|---|---|---|
| G1 đủ tháng | 263/263 | 263 | có |
| G2 liên tục | từ 2004-01 | không thiếu tháng | có |
| G3 spread | trung vị 2.8 bp, 0 spread âm | — | có |
| G4 bước nhảy bất thường | 1 cờ, 0 trong giai đoạn validation | — | có |
| G5 phiên ngắn | 1.76 % (99 phiên thiếu nến 16:00 NY) | ≤ 1 % | **không** |
| G6 tương quan với GC=F | 0.900 | ≥ 0.95 | **không** |
| G7 độ dài | 22.6 năm | — | có |

- Không chạy phân tích phase 3 cho XAUUSD; không nới ngưỡng.
- Cần chủ dự án quyết định:
  - G5: 99 phiên thiếu nến 16:00 NY là lỗi dữ liệu thật hay đặc điểm của Dukascopy (ví dụ đóng sớm ngày lễ).
  - G6: 0.90 có thể do lệch giờ chốt giá (GC=F chốt khoảng 13:30 NY, spot chốt 17:00 NY), chứ không phải dữ liệu sai.
    Cần kiểm tra riêng, sau đó chủ dự án duyệt lại quy tắc. Không tự đổi.
- Trial Family R vẫn chờ chữ ký **và** cổng đạt.

## 7. Mô hình nên dùng cho từng tài sản

| tài sản | momentum | volatility | khoảng giá / rủi ro |
|---|---|---|---|
| BTCUSDT | không dùng để dự báo hướng; z 130/65/14/2 chỉ mô tả trạng thái | EWMA94 (HAR-RV là ứng viên) | FHS-EWMA |
| QQQUSDT | không dùng | RW30 (EXPLORATORY) | phân phối chuẩn, có cảnh báo đuôi; FHS khi đủ 250 ngày |
| XAUUSD | xem §6 | xem §6 | xem §6 |

## 8. Ổn định ngoài mẫu

- σ BTC: lợi thế so với RW30 dương ở 4/4 năm.
- Đuôi FHS ổn định ở 1–2 ngày.
- Momentum: IC dương ở 0–3 trên 5 năm.
- Trạng thái kết hợp: đổi dấu giữa hai đoạn.
- Chỉ phần *đo rủi ro* là ổn định; phần *dự báo hướng* thì không.

## 9. Rủi ro khi đưa vào giao dịch thật

1. **Không có edge hướng đã chứng minh.** Mọi lệnh theo momentum hiện là cược không có lợi thế, trước phí.
2. **σ phản ứng chậm sau cú sốc.** Ngay sau một ngày biến động mạnh, rủi ro thật lớn hơn σ hiển thị. Dải FHS chỉ đúng
   trung bình, không đúng cho từng ngày.
3. **Đuôi:** stop-loss tính theo bội số σ chuẩn sẽ bị chạm thường hơn dự kiến khoảng 2 lần ở mức 1 %.
4. **Đòn bẩy:** QQQUSDT 10x chỉ cách mức thanh lý khoảng 4 σ, và gap cuối tuần có thể vượt qua.
5. **Phí chưa xác minh** (QQQUSDT). Phí khứ hồi bằng 8–19 % biến động ngày điển hình.
6. **Không có dữ liệu ngoài mẫu sạch** cho BTC, và multiple testing tích luỹ (hơn 330 trial). Kết quả PARTIAL có thể
   yếu đi trên dữ liệu forward.
7. **Chế độ hiện tại** (2026-12-09): BTC ở HIGH (phân vị 99), σ khoảng 4.9 %/ngày. Đây đúng là chế độ mà mô hình
   σ-cao-sau-biến-động có xu hướng *đánh giá cao* σ, còn mô hình vừa qua giai đoạn yên tĩnh thì *đánh giá thấp*.

## 10. Giả thuyết không được xác nhận

- Momentum 130/65/14/2 dự báo hướng 1–2 ngày (BTC, QQQUSDT).
- Chuẩn hoá theo vol hoặc theo phân vị cải thiện momentum.
- Lọc theo chiều vol cải thiện tỉ lệ đúng hướng.
- GJR tốt hơn EWMA trên BTC.
- HAR tốt hơn EWMA trên BTC: gần đạt (p 0.05–0.07), chưa đủ.

## 11. Còn BLOCKED

- QQQUSDT: GJR/HAR, FHS, Monte Carlo đường giá, bảng trạng thái interaction. Cần khoảng 250–500 ngày, tức khoảng giữa
  năm 2027.
- QQQUSDT: phí cá nhân và bảng bậc MMR. Cần API key chỉ đọc hoặc chủ dự án đọc trên trang hợp đồng.
- XAUUSD: trial Family R theo đăng ký chuẩn. Chờ **chủ dự án ký** `research/gold/XAUUSD_SIGNOFF.md` (dòng bắt đầu
  bằng `APPROVED`) và cổng G1–G7 đạt. Runner có sẵn: `python -m research.gold.xauusd_v11_run`. Nó tự từ chối chạy nếu
  thiếu một trong hai điều kiện.
- Mọi Monte Carlo trên lệnh cho QQQUSDT/XAUUSD: không có trade record.

## 12. Khuyến nghị nghiên cứu tiếp

1. **HAR-RV cho BTC trên dữ liệu forward** (từ 2026-12-09), so với EWMA bằng đúng quy tắc này. Đây là cải tiến duy nhất
   có bằng chứng gần ngưỡng, và nó sửa đúng điểm yếu lớn nhất (phản ứng chậm sau sốc).
2. **Đưa FHS vào dashboard chính** (`lab/live/presession.py`) thay cho dải chuẩn. Đã kiểm chứng trên BTC 2022–2025.
3. **Giả thuyết "130+/65− → lợi suất âm"**: khai báo riêng và chỉ kiểm định trên dữ liệu forward, không dùng lại mẫu cũ.
4. **QQQUSDT:** tiếp tục thu dữ liệu. Chạy lại phase 3 khi đủ 500 ngày. Xác minh phí trước mọi backtest.
5. **Dừng tìm tín hiệu hướng từ momentum thuần** trên các tài sản này ở thang 1–2 ngày. Bằng chứng nhất quán là không
   có, và phí đòi hỏi IC lớn hơn mức dữ liệu có thể chứng minh.
