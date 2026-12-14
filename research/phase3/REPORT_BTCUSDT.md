# BTCUSDT — báo cáo phase 3 (2026-12-10)

**Trạng thái tổng: PARTIAL.** Volatility + khoảng dự báo FHS dùng được để đo rủi ro; momentum **NOT VALIDATED**
(underpowered); kết hợp Momentum × Volatility **NOT VALIDATED**; chiến lược: **STRATEGY_NOT_VALIDATED**.

- Thiết kế khai báo trước: `research/phase3/design.md` (sha256 ghi trong mọi trial).
- Code: `research/phase3/lib.py`, `run.py`, `mcb.py`, `dashboard.py`. Test: `tests/test_phase3.py`.
- Kết quả: `research/phase3/output/BTC/results.json`, `mcb.json`.
- Trial:
  - T00325 momentum, T00326 volatility, T00327 interaction (bản đầu);
  - T00336 momentum và T00337 interaction: chạy lại sau counter-review (sửa lỗi NaN ở I-2, CI khi n nhỏ, MDE có Holm). Kết luận không đổi; các số dưới đây lấy từ bản chạy lại;
  - T00328 Monte Carlo đường giá (bản đầu) và T00329 (chạy lại để thêm bảng "cùng mẫu"; số liệu giống hệt, giữ cả hai);
  - T00330 Monte Carlo trên lệnh thật.
- **Dữ liệu dùng:** 2021-01-01 → 2025-12-02, tức chỉ dữ liệu trước mốc holdout. Holdout không được dùng.
- **Lớp dữ liệu:** (a)/(b). Đây là dữ liệu đã được khám phá trước đó (T00299–T00324) và dùng lại các split cũ. Vì vậy
  nhãn cao nhất có thể đạt là **PARTIAL**, không bao giờ là VERIFIED.

## 1. Chất lượng dữ liệu

Không audit lại: bằng chứng đầy đủ đã có trong `research/foundation/data_audit_BTC.md` (2026-12-09).

| mục | kết quả (tóm tắt từ audit đã có) |
|---|---|
| OHLCV 1d/1h/15m/5m | 0 trùng, 0 lệch thứ tự, 0 NaN, 0 nến OHLC sai; 0 nến thiếu (mark 15m thiếu 1 nến 2023-11-10 03:45) |
| timestamp | UTC; nến ngày = 00:00→24:00 UTC; loader bỏ nến chưa đóng |
| mark price | basis mark/last: trung vị 0.02 bp, max 157 bp (2023-08-17) |
| funding | 6 489 sự kiện, khoảng cách đều 8 h trong lịch sử; engine dùng `fundingTime` thật, không giả định 8 h |
| đối chiếu nguồn | tương quan lợi suất ngày với Coinbase 0.9978; 2 ngày lệch > 1 % là lỗi của Coinbase (2026-11-13/14) |
| REST và archive | 0 khác biệt giá đóng cửa trên 1 095 ngày |

Mới trong phase 3:
- **Độ tươi dữ liệu:**
  - archive đã xử lý dừng ở nến 2026-12-03;
  - dashboard phase 3 tự lấy nến đóng mới nhất qua REST (2026-12-09) và ghi raw vào
    `data/raw/binance_api/phase3_dashboard_20261210/`.
- **Spread / slippage thực đo:** xem §9 (mẫu sổ lệnh 20 phút).

## 2. Momentum (T00336; bản đầu T00325)

**Thiết kế:**
- 3 tín hiệu × 4 lookback (130/65/14/2 ngày) × 2 horizon (1, 2 ngày) = 24 kiểm định, Holm trên 24.
- Tín hiệu:
  - `logroc`: log-return momentum;
  - `z`: chuẩn hoá theo volatility;
  - `pct`: phân vị so với 365 ngày trước đó.
- ROC thường (`roc`) là hàm đơn điệu của `logroc`, nên mọi chỉ số xếp hạng của hai tín hiệu này giống hệt nhau. Đã kiểm
  bằng số: chênh lệch IC lớn nhất = 0.0.
- Mẫu: discovery 2021-01 → 2023-12-14, validation 2023-12-15 → 2025-12-02 (719 ngày).

**Kết quả (validation):**
- Không có ô nào đạt quy tắc. Mọi Holm p = 1.00.
- IC nằm trong khoảng −0.044 … +0.019. Không ô nào có IC validation > 0 và IC discovery > 0 cùng lúc với p nhỏ.
- **Độ chính xác hướng:** từ 0.480 đến 0.519, **không ô nào vượt tỉ lệ "luôn đoán tăng"** (0.519 ở h = 1; 0.522 ở
  h = 2).
  - Balanced accuracy: 0.48–0.52.
  - Precision của "tăng": 0.50–0.54, xấp xỉ tỉ lệ ngày tăng.
- **Lợi suất kỳ hạn:** chênh lệch "sau tín hiệu dương" trừ "sau tín hiệu âm" là −28 … +42 bp. Mọi khoảng tin cậy 95 %
  đều chứa 0.
- **Ổn định theo năm:** IC dương ở 0–3 trên 5 năm, tuỳ ô. Không có dấu hiệu bền vững.
- **Điều chỉnh theo volatility (z so với logroc):** IC đổi tối đa 0.02; dấu chỉ đổi ở 1/8 cặp (n = 2, h = 1, cả hai IC ≈ 0). Momentum **không có giá trị cả
  trước lẫn sau** khi điều chỉnh volatility.
- **Persistence (variance ratio Lo–MacKinlay):**
  - validation VR(2) = 0.93, VR(5) = 0.93, VR(10) = 0.90, VR(20) = 0.96, mọi Holm p ≥ 0.62;
  - discovery ≈ 1.0.
  - Kết luận: không có tiếp diễn xu hướng và không có đảo chiều nào có ý nghĩa thống kê ở thang ngày.
- **Sức mạnh kiểm định:** IC nhỏ nhất phát hiện được ở mức 80 % power là 0.10 (h = 1) và 0.15 (h = 2) với α = 0.05; **0.14 và 0.19** nếu tính đúng Holm trên 24 kiểm định. Hiệu ứng nhỏ hơn
  mức này **không thể khẳng định cũng không thể bác bỏ** → nhãn "NOT VALIDATED, underpowered".

**Trạng thái và xung đột** (mô tả, EXPLORATORY; ngưỡng z = 0.5 khai báo trước):

| câu hỏi | discovery | validation | đọc |
|---|---|---|---|
| 130 dương, 65 âm (dài hạn tăng, trung hạn giảm) | y1 −38 bp, y5 −79 bp (n 102) | y1 −9 bp, y5 −99 bp, y20 −364 bp [−681, −65] (n 133) | cùng dấu âm ở cả hai đoạn, nhưng chỉ y20 validation có CI không chứa 0; là một trong rất nhiều so sánh → giả thuyết cần kiểm định mới, không phải tín hiệu |
| 130 âm, 65 dương | y1 −13 bp (n 114) | y1 +42 bp, y5 +287 bp (n 36) | ngược dấu giữa hai đoạn → không ổn định |
| **65 âm, 14 dương: nhịp hồi hay đảo chiều?** (REBOUND_DOWN) | n 136: y1 +25 bp, y5 −53 bp, y20 −185 bp; sau 20 ngày, z65 chuyển dương chỉ 23 % | n 17 (quá ít) | thường là **nhịp hồi trong xu hướng giảm**: 75–77 % trường hợp momentum trung hạn vẫn âm sau 20 ngày (cả mẫu: 25 %, so với 17 % của DOWN_TREND). Lợi suất kỳ hạn không khác 0 có ý nghĩa |
| 65 dương, 14 âm (PULLBACK_UP) | y5 +52 bp (n 134) | y5 +74 bp (n 103) | z65 vẫn dương sau 20 ngày trong 72–86 % trường hợp; lợi suất kỳ hạn không khác 0 |
| SIDEWAYS (\|z65\| ≤ 0.5) | y5 −76 bp | y5 −32 bp | CI chứa 0 |

- **Khả năng phân biệt trend / pullback / sideways:**
  - Các nhãn trạng thái mô tả *quá khứ* đúng như định nghĩa: trend giữ dấu 20 ngày sau trong 82–95 % trường hợp,
    sideways chỉ 56–59 %.
  - Nhưng chúng **không tách được lợi suất tương lai**: thứ tự trung bình giữa các trạng thái đổi giữa discovery và
    validation (ví dụ DOWN_TREND y5 +32 bp ở discovery và +164 bp ở validation).

## 3. Volatility (T00326)

- **Mẫu:** 4 mô hình, cùng mẫu 1 400 ngày (2022-02-01 → 2025-12-01), cùng target, cùng horizon.
- **Target:**
  - h = 1: r²;
  - h = 2: bình phương lợi suất 2 ngày, với dự báo = 2 × dự báo 1 ngày cho mọi mô hình. Đây là shortcut chung, đã khai
    báo.

| mô hình | QLIKE h1 | QLIKE h2 | Holm p vs RW30 (h1 / h2) | năm thắng RW30 | mean z² | VaR 1 % Normal | VaR 1 % FHS | ES ratio Normal / FHS | QLIKE với RV 15m |
|---|---|---|---|---|---|---|---|---|---|
| RW30 (benchmark) | 2.014 | 2.028 | — | — | 1.26 | 2.43 % | 1.00 % | 1.26 / 1.03 | 0.589 |
| **EWMA94** | 1.936 | 1.930 | **0.007 / 0.032** | 4/4 | 1.15 | 2.36 % (Kupiec p 1e-5) | **0.79 % (p 0.40)** | 1.19 / 1.05 | 0.492 |
| GJR-N | 1.910 | 1.845 | 0.067 / 0.067 | 4/4 | 0.80 | 1.14 % | 0.78 % | 1.13 / 0.92 | 0.465 |
| HAR-RV (15m) | **1.862** | **1.826** | 0.027 / 0.049 | 4/4 | 0.83 | 1.14 % | 0.43 % | 1.13 / 0.93 | **0.408** |

- **Mô hình được chọn theo quy tắc khai báo: EWMA94.**
  - HAR-RV có QLIKE thấp nhất ở cả h = 1 và h = 2, nhưng không tốt hơn EWMA một cách có ý nghĩa (DM hai phía p = 0.051
    và 0.071).
  - GJR không vượt RW30 sau Holm.
  - HAR-RV là ứng viên số 1 để kiểm định tiếp trên dữ liệu forward.
- **Sát thực tế không?**
  - Mọi mô hình thắng RW30 ở cả 4 năm 2022–2025.
  - EWMA đánh giá σ **thấp hơn** thực tế khoảng 7 % (mean z² 1.15). Sai lệch phụ thuộc chế độ:
    - sau giai đoạn yên tĩnh σ thấp khoảng 16 % (LOW: z² 1.35);
    - sau giai đoạn biến động σ cao hơn thực tế (HIGH: 0.79).
  - GJR và HAR lại cho σ **cao hơn** thực tế (0.80 / 0.83).
  - Hệ số Mincer–Zarnowitz b là 0.40–0.71 (< 1). Một phần là do proxy r² rất nhiễu.
- **Tail risk:**
  - Mọi mô hình dùng giả định **phân phối chuẩn đánh giá thấp đuôi**: dải 98 % chỉ phủ 94.2–97.1 %, VaR 1 % bị
    vượt 1.1–2.4 %.
  - Thay phân phối chuẩn bằng **phân phối thực nghiệm của residual quá khứ (FHS)** thì VaR 1 % của EWMA về 0.79 %
    (Kupiec p 0.40), dải 98 % phủ 97.9 % và ES ratio 1.05.
  - Đây là đầu ra nên dùng cho cắt lỗ và khoảng giá.
- **Phản ứng khi volatility tăng đột biến** (17 sự kiện, đo bằng số ngày đến khi σ dự báo đi được nửa đường tới mức
  sốc):
  - HAR-RV: trung vị **1 ngày**, nhờ dữ liệu 15 phút;
  - RW30, EWMA và GJR: trung vị bị chặn ở 30 ngày, vì trong 53–71 % sự kiện chúng **không bao giờ** đạt nửa mức sốc.
  - Lý do: các cú sốc ngắn và EWMA chỉ đưa 6 % thông tin mới vào mỗi ngày.
  - Hệ quả thực tế: ngay sau một ngày biến động mạnh, σ của EWMA **thấp hơn** rủi ro thật trong vài ngày.
- **Độ bất định của dự báo:** 80 % số ngày có |r|/σ nằm trong [0.08, 1.74] (EWMA). Một ngày "1σ" có thể là gần như đứng
  yên, hoặc là gần 2σ.

## 4. Momentum × Volatility (T00337; bản đầu T00327)

- **Trạng thái mới nhất** (2025-12-02, ngày cuối trước cutoff): NEG-RISING.
- **4 kiểm định khai báo trước, tất cả Holm p = 1.00:**
  - I-1, IC của z65 khi vol tăng trừ khi vol giảm: h1 −0.047 [−0.20, +0.08]; h2 −0.074.
  - I-2, chọn chiều vol trong discovery rồi kiểm trên validation: tỉ lệ đúng *giảm* 1.6 điểm (h1) và 0.6 điểm (h2). Bản đầu T00327 đếm sai các ngày khởi động (z65 = NaN) là đoán sai; đã sửa, chiều được chọn không đổi.
- **6 trạng thái:**
  - Trung bình đổi dấu giữa hai đoạn. Ví dụ NEG-RISING: y5 −158 bp ở discovery và +281 bp ở validation.
  - Tỉ lệ đúng hướng của momentum trong mọi trạng thái là 0.35–0.57, xoay quanh 0.5.
- **Kết luận: kết hợp volatility KHÔNG cải thiện khả năng dự báo hướng ngoài mẫu.**
  - Volatility vẫn hữu ích cho *quy mô rủi ro*: độ lệch chuẩn lợi suất 5 ngày khác nhau giữa các trạng thái (4.8–7.4 %).
  - Nhưng nó không hữu ích cho *hướng*.

## 5. Đánh giá ngoài mẫu (tóm tắt)

| thành phần | ngoài mẫu (walk-forward) | ổn định | nhãn |
|---|---|---|---|
| momentum (24 ô) | không | IC dương 0–3/5 năm | NOT VALIDATED, underpowered (MDE 0.14 sau Holm) |
| σ EWMA vs RW30 | có (Holm 0.007 / 0.032) | 4/4 năm | **PARTIAL** (dữ liệu dùng lại) |
| đuôi FHS-EWMA | VaR 1 % 0.79 %, Kupiec p 0.40 | — | **PARTIAL** |
| kết hợp M × V | không | đổi dấu | NOT VALIDATED |

Mọi dự báo σ được fit lại hàng tháng chỉ với dữ liệu trước đó (expanding window). Pool residual của FHS cũng chỉ dùng dữ
liệu trước ngày dự báo; có test kiểm tra điều này.

## 6. Monte Carlo

**A. Đường giá (T00329)**
- 1 412 gốc dự báo walk-forward trong 2022-01 → 2025-11, 2 000 đường mỗi gốc, seed 20261210 + chỉ số gốc.
- Bảng dưới tính trên **cùng mẫu** 1 132 gốc (từ 2022-10-08, khi FHS-GJR có đủ 250 residual):

| phương pháp | pinball H1 / H2 / H5 (×1e-4) | phủ dải 98 % H1 / H2 / H5 / H20 | vượt VaR 1 % H1 / H2 / H5 |
|---|---|---|---|
| N-EWMA (chuẩn) | 36.6 / 51.5 / 85.0 | 94.5 / 95.6 / 94.3 / 91.8 % | 2.1 / 1.8 / 1.7 % |
| T-EWMA (Student-t) | 36.2 / 51.3 / 85.0 | 96.1 / 96.6 / 94.6 / 91.6 % | 1.4 / 1.2 / 1.8 % |
| **FHS-EWMA** | 36.3 / 51.4 / 84.9 | **97.8 / 97.3 / 96.0** / 94.1 % | **0.8 / 0.9** / 1.5 % |
| FHS-GJR | **36.2 / 50.9 / 83.1** | **97.9 / 97.4 / 96.7** / 94.3 % | **1.0 / 1.0 / 1.1** % |
| SBB (bootstrap khối) | 38.0 / 53.2 / 85.3 | 99.6 / 99.6 / 99.6 / 99.9 % | 0.1 / 0.1 / 0.1 % (quá rộng) |

- **Thứ hạng:**
  - Các phương pháp giữ volatility clustering và đuôi dày (FHS) hiệu chỉnh đuôi tốt nhất ở 1–5 ngày.
  - Phân phối chuẩn đánh giá thấp đuôi.
  - Bootstrap không điều kiện theo σ hiện tại (SBB) thì quá thận trọng ở ngắn hạn.
- **Kiểm định pinball (DM so với N-EWMA, Holm trên 12):**
  - chỉ T-EWMA ở H1 có ý nghĩa (Holm p 5e-5);
  - FHS-EWMA H1 có p thô 0.011 nhưng Holm 0.12;
  - FHS-GJR có Holm 0.29–0.38.
  - Nói cách khác, khác biệt về *độ chính xác trung tâm* nhỏ; khác biệt nằm ở *đuôi*.
- **20 ngày:** mọi phương pháp dựa trên σ hiện tại đều phủ thiếu, dải 98 % chỉ phủ 91.6–94.3 %. Ở horizon dài, chế độ
  biến động thay đổi mà mô hình không biết trước.
- **Max drawdown 20 ngày:**
  - P(MDD ≥ 10 %) dự báo là 0.42 (FHS-EWMA) và 0.47 (chuẩn); thực tế là 0.385.
  - Như vậy FHS hơi bi quan, còn phân phối chuẩn bi quan hơn ở ngưỡng này.
  - Trung bình của p95 MDD dự báo ở từng gốc là 23 %; p95 của MDD thực tế qua các gốc là 21 % (hai thống kê khác nhau, chỉ để tham khảo).
- **Xác suất chạm** (giá đóng cửa ≤ −2σ√H):
  - FHS-EWMA dự báo 3.0–5.4 %, thực tế 2.8–6.7 %;
  - phân phối chuẩn dự báo 2.3–3.4 %, thấp hơn thực tế ở H 5–20.
  - Đây là cận dưới của việc chạm *trong ngày*, vì chỉ dùng giá đóng cửa.

**B. Lệnh thật (T00330, lệnh T00101–T00104, mtf_momentum lớp 1)**
- Mean R net nằm trong [−0.05, +0.11]; CI 95 % (block 5) chứa 0 ở cả 4 biến thể.
- Profit factor 0.93–1.16; win rate 32–38 %.
- **Phụ thuộc giữa các lệnh:** 2 trên 8 kiểm định có p thô < 0.05 (T00103 runs p 0.047; T00104 Ljung–Box p 0.035), nhưng không còn ý nghĩa sau Holm. Không có bằng chứng phụ thuộc rõ; vẫn dùng block bootstrap để thận trọng.
- **Chuỗi thua dài nhất (block 5):** trung vị 6–10 lệnh, p95 11–17, p99 14–22.
- **Rủi ro 1 %/lệnh:**
  - P(drawdown ≥ 20 %) 1.5–26 %;
  - P(drawdown ≥ 30 %) 0.01–2.8 %;
  - P(lỗ cuối kỳ) 0.30–0.63.
- **Rủi ro 0.5 %/lệnh:** P(DD ≥ 20 %) ≤ 0.3 %.
- **Trạng thái: STRATEGY_NOT_VALIDATED.** Monte Carlo không biến chiến lược chưa có edge thành có edge.

## 7. So sánh mô hình và lựa chọn cho BTCUSDT

| mục đích | dùng | lý do | nhãn |
|---|---|---|---|
| hướng giá | **không dùng mô hình nào** | 24/24 ô thất bại; momentum chỉ để mô tả trạng thái | NOT VALIDATED |
| mô tả xu hướng trên dashboard | z (chuẩn hoá theo vol) ở 130/65/14/2 | dễ so sánh giữa các horizon; không có giá trị dự báo | mô tả |
| σ 1–2 ngày | **EWMA94** | thắng RW30 sau Holm, 4/4 năm, đơn giản nhất | PARTIAL |
| khoảng giá / VaR / stop buffer | **EWMA σ × quantile residual quá khứ (FHS)** | VaR 1 % 0.79 %, dải 98 % phủ 97.9 % | PARTIAL |
| ứng viên tiếp theo | HAR-RV (15m) | QLIKE tốt nhất, phản ứng sốc nhanh nhất; chưa hơn EWMA có ý nghĩa | EXPLORATORY |

## 8. Giới hạn và rủi ro còn lại

1. **Không có dữ liệu ngoài mẫu sạch.** Mọi đoạn trước cutoff đã từng được khám phá, và holdout đã bị mở một lần
   (2026-12-07). Kết quả là *xác nhận trên dữ liệu dùng lại*. Dữ liệu sạch đầu tiên là dữ liệu forward từ 2026-12-09.
2. **Multiple testing tích luỹ.**
   - Phase 3 thêm 24 + 4 + 6 + 4 + 12 kiểm định cho BTC.
   - Trước đó đã có hàng trăm lần nhìn (T00299–T00324).
   - Các mẫu hình "thú vị" (ví dụ 130+/65− âm) chỉ là giả thuyết.
3. **Momentum underpowered:** không loại trừ được IC < 0.14 (sau Holm).
4. **Cú sốc:** σ EWMA phản ứng chậm. Ngay sau ngày sốc, rủi ro thật cao hơn σ hiển thị.
5. **Horizon 10–20 ngày:** dải dự báo phủ thiếu. Không dùng dải 1–2 ngày để suy ra rủi ro tuần/tháng.
6. **Chi phí:**
   - backtest dùng taker 0.05 % + trượt giá 0.01 %/chiều và funding thật;
   - phí cá nhân chưa được xác minh qua API key;
   - trượt giá thực khi biến động cực đoan lớn hơn mẫu sổ lệnh lúc bình thường.
7. **Đòn bẩy:** khoảng FHS dựa trên giá đóng cửa ngày. Giá trong ngày có thể chạm mức thanh lý dù giá đóng cửa không
   chạm.

## 9. Spread và độ sâu sổ lệnh (mẫu 2026-12-10, 05:23–05:43 UTC, 40 lần chụp)

- Spread trung vị 0.02 bp (max 0.06). Độ sâu trong ±10 bp khoảng 0.85 triệu USDT.
- Chi phí lệnh market so với giá giữa:
  - 200 USDT: 0.01 bp;
  - 20 000 USDT: p90 0.03 bp, max 0.84 bp.
- Giả định 1 bp/chiều trong backtest là thận trọng **lúc sổ lệnh bình thường**. Lúc biến động mạnh (§3, chế độ HIGH
  hiện nay) trượt giá có thể lớn hơn nhiều; mẫu này không đo được điều đó.
- Raw: `data/raw/binance_api/book_sample_20261210/`. Tóm tắt: `research/phase3/output/QQQ/qqq_checks.json` →
  `book_sample.BTCUSDT`.
