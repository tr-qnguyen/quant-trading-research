# QQQUSDT — báo cáo phase 3 (2026-12-10)

**Trạng thái tổng: EXPLORATORY.** Dữ liệu sạch và đầy đủ, nhưng mẫu quá ngắn để xác nhận bất kỳ mô hình nào.
Bảng trạng thái Interaction và Monte Carlo đường giá: **BLOCKED** (chưa đủ 250 quan sát σ / residual); 4 kiểm định interaction theo chiều vol vẫn chạy được và được báo cáo là EXPLORATORY (§4). Chiến lược:
**STRATEGY_NOT_VALIDATED** (không có lệnh thật).

- **Trial:**
  - T00331 momentum (bản đầu; p-value bootstrap của nó không hợp lệ, xem §2);
  - T00335 momentum (bản sửa p-value) và T00338 (chạy lại sau counter-review);
  - T00332 volatility; T00333 interaction (bản đầu, I-2 có lỗi NaN) và T00339 (bản sửa); T00334 Monte Carlo (BLOCKED).
- **Code:** `research/phase3/run.py`, `qqq_checks.py`, `book_sample.py`.
- **Kết quả:** `research/phase3/output/QQQ/results.json`, `qqq_checks.json`.
- **Dữ liệu:**
  - QQQUSDT perp, nến ngày UTC: ngày mở nến 2026-04-07 → 2026-12-08 (tức đóng nến 2026-04-08 → 2026-12-09), 246 dòng, 245 lợi suất;
  - **toàn bộ nằm sau mốc holdout 2025-12-03**, nên chỉ có tính khám phá;
  - không có kết quả NQ, ^NDX hay QQQ ETF nào được chuyển sang.

## 1. Chất lượng dữ liệu

Audit 2026-12-09 (`research/qqqusdt/REPORT.md`, trial T00324) vẫn đúng:
- 5 915 nến giờ, 0 giờ thiếu;
- last/mark p99 0.067 %;
- tương quan với QQQ ETF 0.9994.

Kiểm tra lại trong phase 3, đọc trực tiếp từ raw (`qqq_checks.json`):

| mục | kết quả |
|---|---|
| funding | 763 sự kiện thật (fundingTime + fundingRate). Khoảng cách: 745 × 8 h, 12 × 1 h, 3 × 4 h; 2 sự kiện `Special` (2026-06-22 cách sự kiện Regular 8 ms; 2026-09-21). **Không được giả định 8 h** |
| chi phí funding giữ lệnh long | xem §1b |
| commission | **CHƯA XÁC MINH.** Chưa có API key, nên không gọi được `commissionRate`. Mọi mức phí bên dưới là **ASSUMED** |
| MMR / thanh lý | exchangeInfo 2026-12-09: maintenance 2.5 %, required 5 %, liquidationFee 1.5 %. Bảng bậc (leverageBracket) cần key ký, nên tạm giả định maintenance amount = 0 ở bậc 1 |
| spread / slippage | mẫu sổ lệnh thật 20 phút, xem §1c |

### 1b. Chi phí funding thật khi giữ lệnh long (`qqq_checks.json` → `funding`)

Tính trên mọi điểm bắt đầu theo giờ (UTC), cộng đúng các sự kiện funding rơi vào khoảng giữ lệnh:

| giữ | trung bình | p05 | p95 | tệ nhất | số sự kiện trung bình |
|---|---|---|---|---|---|
| 1 ngày | 0.006 % | −0.022 % | 0.081 % | 0.43 % | 3.1 |
| 2 ngày | 0.012 % | −0.065 % | 0.137 % | 0.60 % | 6.1 |

- 65 % sự kiện có rate = 0; |rate| lớn nhất là 0.51 %. Tổng cả giai đoạn là +1.52 % cho một vị thế long.
- Hai sự kiện `Special` (2026-06-22 và 2026-09-21, đều khoảng −0.11 %) cách sự kiện Regular 8 ms và 1 s. Đây là
  hai sự kiện riêng và đều được tính.
- Funding trung bình nhỏ so với phí, nhưng đuôi không nhỏ: một lần xấu (0.4–0.6 %) bằng 4–6 lần phí khứ hồi.

### 1c. Spread và độ sâu (mẫu sổ lệnh thật, 40 lần chụp, 05:23–05:43 UTC ngày 2026-12-10, ngoài giờ Mỹ)

Raw: `data/raw/binance_api/book_sample_20261210/depth.jsonl` (0 lỗi).

| | QQQUSDT | BTCUSDT |
|---|---|---|
| spread trung vị (max) | 0.15 bp (0.31) | 0.02 bp (0.06) |
| độ sâu trong ±10 bp | khoảng 1.18 triệu USDT | khoảng 0.85 triệu USDT |
| chi phí vào lệnh market 200 USDT so với giá giữa | 0.08 bp | 0.01 bp |
| 2 000 USDT (p90) | 0.16 bp | 0.01 bp |
| 20 000 USDT (p90 / max) | 0.45 / 1.19 bp | 0.03 / 0.84 bp |

- Với cỡ lệnh của chủ dự án (vài trăm USDT), trượt giá khi sổ lệnh bình thường **dưới 0.2 bp**, nhỏ hơn rất nhiều so
  với phí.
- Mức 0.01 %/chiều (1 bp) dùng trong backtest là **thận trọng** so với mẫu này.
- Mẫu chỉ có 20 phút ngoài phiên Mỹ. Không đại diện cho lúc tin tức hoặc lúc mở cửa thị trường Mỹ.

### 1d. Độ nhạy phí (mọi mức đều ASSUMED, chưa mức nào được xác minh)

Phí khứ hồi = 2 × taker + 2 × trượt giá thực đo (0.08 bp). σ 1 ngày là độ lệch chuẩn 60 ngày gần nhất = 1.81 %.
Trung vị |lợi suất| cả giai đoạn: 1 ngày 0.61 %, 2 ngày 1.08 %.

| mức phí (maker / taker) | nguồn | khứ hồi taker | khứ hồi ÷ trung vị \|r 1 ngày\| | khứ hồi ÷ trung vị \|r 2 ngày\| | IC hoà vốn xấp xỉ (1 ngày) |
|---|---|---|---|---|---|
| 0 / 0.025 % | khuyến mãi, không ngày tháng | 0.052 % | 8.5 % | 4.8 % | khoảng 0.04 |
| 0 / 0.04 % | hướng dẫn ngày 2026-11-04 | 0.082 % | 13 % | 7.5 % | khoảng 0.06 |
| **0.02 / 0.05 %** | bậc chuẩn (mặc định dự án) | 0.102 % | 17 % | 9.4 % | khoảng 0.07 |
| 0.0268 / 0.0568 % | DefiLlama, hợp đồng TQQQ khác | 0.115 % | 19 % | 11 % | khoảng 0.08 |

- "IC hoà vốn" là phép xấp xỉ thô: chi phí ÷ (0.8 σ), giả định phân phối chuẩn. Chỉ để so độ lớn, không phải kết quả
  kiểm định.
- Kết luận: với bất kỳ mức phí nào trong bảng, một tín hiệu giữ lệnh 1–2 ngày cần IC khoảng 0.04–0.08 **chỉ để hoà
  phí**. Mẫu hiện tại chỉ phát hiện được IC ≥ 0.28.

### 1e. Đòn bẩy và thanh lý (MMR 2.5 %, giả định maintenance amount = 0)

| đòn bẩy | giá đi ngược để bị thanh lý (long / short) | bằng bao nhiêu σ 1 ngày (1.81 %) |
|---|---|---|
| 2x | 48.7 % / 46.3 % | 27 σ |
| 3x | 31.6 % / 30.1 % | 17 σ |
| 5x | 18.0 % / 17.1 % | 9.9 σ |
| 10x | 7.7 % / 7.3 % | 4.2 σ |
| 20x | 2.6 % / 2.4 % | 1.4 σ |

- Ở 10x, mức thanh lý chỉ cách khoảng 4 σ.
- Với đuôi dày (VaR 1 % bị vượt khoảng 2 lần trên chính QQQUSDT), một ngày đi ngược 4 σ không hiếm, nhất là qua cuối
  tuần, khi thị trường cơ sở đóng và có gap lúc mở cửa.
- Phí thanh lý 1.5 % mất thêm khi bị thanh lý.

## 2. Momentum (T00338)

- **Thiết kế:** giống BTC: 24 ô, validation = 40 % cuối (2026-09-01 → 2026-12-07, khoảng 98 ngày).
- **Mọi IC đều âm, ở cả discovery và validation:**
  - tín hiệu z: validation −0.04 … −0.16;
  - discovery −0.04 … −0.38.
- **Variance ratio:** 0.64–0.94 (đều < 1), không có ý nghĩa (p ≥ 0.27).
- Hướng chung là **đảo chiều (mean reversion)**, không phải tiếp diễn. (Chỉ để so sánh, không chuyển kết quả: NQ/ES v1.1 cũng nghiêng về đảo chiều ở thang ngày.) Nhưng:
  - Với n ≈ 98, IC nhỏ nhất phát hiện được là **0.28** (h = 1) và **0.39** (h = 2); tính cả Holm trên 24: **0.36** và **0.50**.
  - **p-value bootstrap không hợp lệ** ở cỡ mẫu này. Block dài 130 ≥ n thì bootstrap lặp lại đúng mẫu gốc. Trial
    T00331 đã in p = 0 cho hai ô; đây là lỗi, đã sửa trong T00335 (p = NaN, ghi lý do). Kết luận không đổi, vì các
    IC đều âm nên không ô nào "đạt".
  - Một phần đảo chiều có thể do giờ cuối tuần: QQQUSDT giao dịch 24/7 khi thị trường cơ sở đóng cửa, và 28 % số
    nến là nến cuối tuần. Chưa kiểm chứng.
- **Xung đột 130/65 và nhịp hồi 65−/14+:** chỉ 3–49 quan sát mỗi trạng thái. CI suy biến hoặc rất rộng.
  **Không kết luận được.**

## 3. Volatility (T00332)

| mô hình | QLIKE h1 | QLIKE h2 | DM vs RW30 (Holm) | mean z² | VaR 1 % Normal | phủ dải 98 % h1 |
|---|---|---|---|---|---|---|
| **RW30** | **1.896** | **1.597** | — | 1.35 | 2.3 % | 95.3 % |
| EWMA94 | 1.930 | 1.624 | kém hơn RW30, Holm p 1.0 | 1.37 | 1.9 % | 96.3 % |

- Cùng mẫu 214 ngày (2026-05-08 → 2026-12-07).
- **Không mô hình nào vượt RW30**, nên theo quy tắc khai báo, RW30 được khuyến nghị.
- GJR và HAR: **BLOCKED** (< 365 lợi suất).
- FHS: **BLOCKED** (< 250 residual).
- **σ bị đánh giá thấp:** mean z² khoảng 1.35–1.37, tức σ thấp khoảng 15 %. Đuôi vượt VaR 1 % ở 1.9–2.3 % số ngày.
  Dùng khoảng chuẩn (Normal) sẽ **đánh giá thấp rủi ro**.

## 4. Momentum × Volatility (T00339; bản đầu T00333)

- **Bảng 6 trạng thái: BLOCKED.** Trạng thái mức vol cần σ của 250 ngày trước đó; QQQUSDT chưa có ngày nào đủ điều kiện.
- **4 kiểm định khai báo trước** (chỉ dùng chiều vol tăng/giảm, nên chạy được) — EXPLORATORY, không ô nào có ý nghĩa sau Holm:
  - I-1 h1: IC khi vol tăng trừ khi vol giảm −0.19, p 0.072, Holm 0.22; h2: −0.33, p 0.080, Holm 0.22.
  - I-2 h1: lọc theo chiều vol chọn ở discovery làm tỉ lệ đúng *giảm* 2.0 điểm (p 0.38).
  - I-2 h2: giảm 8.8 điểm, CI [−20.1, −0.5], p thô 0.038, Holm 0.15.
- Kết luận: kết hợp không cải thiện; nếu có gì thì làm xấu đi, nhưng mẫu quá nhỏ để khẳng định.

## 5. Đánh giá ngoài mẫu

Không có. Toàn bộ dữ liệu nằm trong giai đoạn đã mở (sau cutoff). Mọi số trên là mô tả.
Kết luận chính thức đầu tiên khả thi:
- **volatility:** khi có khoảng 500 ngày được chấm điểm, tức khoảng giữa năm 2027;
- **momentum:** cần nhiều năm.

## 6. Monte Carlo

- **A. Đường giá (T00334): BLOCKED.** Theo thiết kế, mỗi gốc cần ≥ 250 residual quá khứ và 20 ngày phía trước. Với 245
  lợi suất thì không có gốc nào hợp lệ.
- **B. Lệnh: STRATEGY_NOT_VALIDATED.** Không có trade record. Không tạo lệnh giả, không giả định win rate hay R:R.

## 7. So sánh mô hình và lựa chọn

| mục đích | dùng | nhãn |
|---|---|---|
| hướng | không | EXPLORATORY (IC âm, chưa đủ mẫu) |
| σ 1–2 ngày | RW30 (EWMA không tốt hơn) | EXPLORATORY |
| khoảng giá | σ RW30 × quantile chuẩn **kèm cảnh báo đuôi bị đánh giá thấp** (trên chính QQQUSDT, VaR 1 % bị vượt 1.9–2.3 % số ngày) | EXPLORATORY |

## 8. Giới hạn và rủi ro

1. 245 ngày, toàn bộ sau cutoff, trong một chế độ thị trường duy nhất (tháng 4 → tháng 12/2026).
2. Phí cá nhân chưa xác minh. Sai lệch phí ảnh hưởng trực tiếp đến mọi chiến lược ngắn hạn (§1d).
3. QQQUSDT là sản phẩm TradFi perpetual mới (listing 2026-04-06):
   - quy tắc funding đã thay đổi trong năm (có sự kiện Special, có khoảng 1 h và 4 h);
   - premium so với ETF khoảng +0.085 %;
   - cuối tuần không có thị trường cơ sở.
4. Spread/độ sâu đo ngoài giờ giao dịch Mỹ (05:23–05:43 UTC) có thể khác trong phiên Mỹ.
5. Không có trade record → không đánh giá được drawdown hay xác suất cháy tài khoản của chiến lược nào.
