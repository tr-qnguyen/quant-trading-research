# Bài 13 — Momentum đa khung + cấu trúc + volatility + liquidity (khai báo trước)

Khai báo 2026-12-07, **trước khi tính bất kỳ kết quả nào**. `[~]` = mặc định Claude Code chọn, chờ chủ dự án
duyệt; sửa sau khi đã xem kết quả là vi phạm quy tắc 6/9. Khả năng dữ liệu: `feasibility.md`.

Chủ dự án chốt 2026-12-07: (1) chỉ dùng dữ liệu miễn phí; heatmap/absorption theo sổ lệnh = UNVERIFIED;
(2) chốt tham số mặc định trước, chỉ chạy độ nhạy quanh đó; (3) NQ/ES = nghiên cứu + paper, tiền thật chỉ BTC.

## 1. Thị trường và dữ liệu (holdout ≥ 2025-12-03 bị cắt qua `load()`)
| Mã | Dữ liệu | Khoảng | Train | Validation |
|---|---|---|---|---|
| BTC | BTCUSDT perp: D1/H4/M15 last + mark, funding thật | 2021-01-01 → 2025-12-02 | → 2023-12-31 | 2024-01-01 → |
| NQ | ^NDX D1 (chỉ số tiền mặt, **proxy** cho MNQ) | 2000-06 → 2025-12-02 | → 2017-12-31 | 2018-01-01 → |
| ES | ^GSPC D1 (proxy cho MES) | 2000-06 → 2025-12-02 | → 2017-12-31 | 2018-01-01 → |

Giới hạn proxy: chỉ số tiền mặt không có phiên đêm, không roll, gap lúc mở cửa lớn hơn futures (futures đã chạy
cả đêm). Kết quả NQ/ES chỉ nói về **ý tưởng D1**, không về cửa sổ giao dịch trong ngày.

## 2. Đơn vị thời gian
- Momentum đếm theo **số nến D1 của chính tài sản** `[~]`: BTC ngày UTC (7 ngày/tuần), NQ/ES phiên giao dịch Mỹ.
  60 nến BTC = 60 ngày lịch; 60 nến NQ ≈ 84 ngày lịch. Báo cáo ghi rõ.
- Quyết định ở **đóng nến D1 t**. Vào lệnh ở **giá mở cửa 09:30 America/New_York** của phiên kế tiếp `[~]`
  (đúng cửa sổ 21:20–23:00 giờ VN của chủ dự án vào mùa đông; mùa hè là 20:30 VN):
  - NQ/ES: `open` của nến D1 kế tiếp (= 09:30 NY).
  - BTC: `open` của nến M15 bắt đầu lúc 09:30 NY ngày kế tiếp (13:30 UTC mùa hè / 14:30 UTC mùa đông, tự xử lý
    DST bằng zoneinfo). Không dùng dữ liệu nào sau đóng nến D1 t để quyết định → trễ ~13–14 giờ, không look-ahead.

## 3. Momentum
- `mom(n) = close_t / close_{t−n} − 1` (cách 1, ROC).
- `z(n) = log(close_t / close_{t−n}) / (σ̂_t · √n)`, σ̂_t = EWMA λ 0.94 của return ngày (bài 8: EWMA là mô hình duy
  nhất đạt luật khai báo trên BTC) (cách 2).
- **Lưu ý toán học:** chia cho σ̂ > 0 không đổi dấu → cách A/B dùng dấu nên **cho cùng lệnh với cả hai cách**.
  Cách 2 chỉ khác khi có **ngưỡng** (sideways, Strong/Neutral/Weak). Vì vậy không chạy hai trial trùng nhau.
- Horizon (giữa khoảng chủ dự án đưa ra) `[~]`: L = 130, M = 65, S = 14, VS = 2 nến D1.
- Dấu `s_k = sign(mom(k))`. Hướng chính `d = s_M`.
  - **Cách A (đồng thuận):** `s_M = s_S = s_VS = d ≠ 0`.
  - **Cách B (pullback rồi tiếp diễn):** `s_M = d ≠ 0`, `s_S = −d` **hoặc** `s_S` vừa đổi từ −d sang d trong 3 nến gần
    nhất `[~]`, và `s_VS = d` (rất ngắn hạn quay lại hướng chính).
  - **Lọc dài hạn:** "bắt buộc" = thêm `s_L = d`; "không bắt buộc" = bỏ qua `s_L`.
- **Biến thể chính (primary)** `[~]`: Cách B + lọc dài hạn bắt buộc (đúng ý tưởng pullback của chủ dự án, bảo thủ
  hơn). Ba biến thể còn lại là so sánh.

## 4. Lệnh (lớp 1 — baseline)
- **Stop (cấu trúc):** long = swing low gần nhất **đã xác nhận** dưới giá vào (fractal n = 3 `[~]`; BTC trên H4,
  NQ/ES trên D1) − buffer; short đối xứng. Buffer = 0.5 × ATR(14) cùng khung `[~]`. Không có swing hợp lệ trong
  60 nến → không vào lệnh. Stop xa hơn 3 × ATR(14, D1) → không vào lệnh `[~]` (tránh stop vô nghĩa).
- **TP:** cố định 2R **sau chi phí ước tính** `[~]` (≥ 1.5R chủ dự án yêu cầu). Lớp 3 thay bằng TP theo liquidity.
- **Quản lý:** giữ đến SL hoặc TP, kể cả qua đêm / cuối tuần; không dời SL về hòa vốn, không chốt một phần.
- **Số lệnh:** tối đa 1 vị thế mở mỗi tài sản; không vào lệnh mới khi đang có lệnh. Với một thời điểm vào/ngày,
  giới hạn "2 lệnh/ngày" **không thể xảy ra** trong thiết kế này → để lại cho lớp vào lệnh trong ngày (chưa làm).
- **Kích thước:** kết quả tính theo **R** (không phụ thuộc vốn). Rủi ro 0.25/0.5/1/1.5/2/2.5/3% được đánh giá từ
  **cùng chuỗi R** bằng block bootstrap đường vốn (mục 8), không chạy thêm trial.

## 5. Thực thi và chi phí
- **BTC:** `lab/backtest/engine.py` 0.2.0 nguyên trạng: taker 0.05%, maker 0.02% (TP), trượt giá vào 0.01%,
  stop theo **mark**, trượt giá stop max(0.02%, 0.1 × ATR M15), gap → khớp ở open, funding thật, thanh lý tier 1.
- **NQ/ES (ƯỚC LƯỢNG, chưa có broker):** MNQ $2/điểm, MES $5/điểm, tick 0.25 điểm; phí $0.62/hợp đồng/chiều
  `[~]` (CHƯA XÁC MINH, mức thường thấy ở broker giá rẻ) = 0.31 điểm MNQ, 0.124 điểm MES; trượt giá vào 1 tick;
  stop: kích hoạt bằng low/high D1, khớp tại stop − 1 tick − 0.1 × ATR(14, D1), hoặc tại `open` nếu mở gap qua
  stop; TP là lệnh limit, khớp **chỉ khi giá đi qua TP ít nhất 1 tick** (không khớp khi chỉ chạm). Cùng nến chạm cả
  SL và TP → SL trước (bất lợi nhất) và đếm % lệnh mơ hồ. Không carry (futures đã gồm lãi suất trong basis; roll
  không mô phỏng được trên chỉ số tiền mặt → ghi là giới hạn).
- Engine D1 cho SL/TP chưa có: viết thêm một hàm nhỏ trong `lab/backtest/` dùng chung quy tắc trên, có test.

## 6. Các lớp (ablation, mỗi lớp so với lớp trước, cùng khoảng dữ liệu)
| Lớp | Thay đổi | Tài sản |
|---|---|---|
| 1 | 4 biến thể A/B × lọc dài hạn có/không | BTC, NQ, ES |
| 2a | Sideways S1: bỏ lệnh khi \|z(M)\| < 0.5 `[~]` | BTC, NQ, ES |
| 2b | Sideways S2: bỏ lệnh khi `structure_trend(D1, n=3)` = 0 (không HH+HL / LH+LL) | BTC, NQ, ES |
| 2c | Sideways S3: bỏ lệnh khi ADX(14, D1) < 20 `[~]` | BTC, NQ, ES |
| 2d | Vol filter: bỏ lệnh khi σ̂ EWMA ở trên phân vị 90 của **chính tài sản**, phân vị tính mở rộng chỉ từ quá khứ (≥ 250 ngày) `[~]` | BTC, NQ, ES |
| 2e | SL buffer = 1.0 × σ̂ EWMA × giá thay cho 0.5 × ATR `[~]` | BTC, NQ, ES |
| 3 | TP = mức liquidity đối diện gần nhất **chưa bị quét** cho ≥ 1.5R sau chi phí; không có → không vào lệnh. Mức: PDH/PDL, PWH/PWL, swing H4 (n = 3), equal highs/lows (2 swing H4 cách nhau ≤ 0.1 × ATR H4, cách ≥ 5 nến), high/low phiên Asia (20:00–00:00 NY) và London (02:00–05:00 NY); mỗi mức chỉ hợp lệ sau `known_from`, tuổi ≤ 20 ngày `[~]` | chỉ BTC (NQ/ES không có dữ liệu trong ngày) |
| 7 | News: không mở lệnh khi FOMC (14:00 NY), CPI, NFP (08:30 NY) rơi trong ±60 phút quanh giờ vào `[~]` | BTC, NQ, ES |

Báo cáo thêm (mô tả, không kiểm định): EV theo chế độ vol Low/Normal/High (phân vị < 20 / 20–80 / > 80 của σ̂);
xác suất tiếp diễn vs đảo chiều 1/5/20 ngày theo chế độ vol.

Lưu ý trước khi chạy:
- Vào lệnh lúc 09:30 NY → cửa sổ tin 15 và 30 phút **không bao giờ** trùng giờ vào (CPI/NFP 08:30, FOMC 14:00);
  chỉ cửa sổ 60 phút chạm đúng mốc 09:30. Vì vậy chỉ test 60 phút; 15/30 chỉ có ý nghĩa khi có lớp vào lệnh trong
  ngày. Lịch FOMC/CPI/NFP tự gom từ federalreserve.gov và bls.gov (công khai), lưu `data/raw/`, có test.
- **Lớp 4–6 (absorption, breakout, volume profile) KHÔNG khai báo ở đây.** Chúng cần lớp vào lệnh trong ngày
  trên M15 + aggTrades; bài 5/6/7 đã thử phiên bản theo nến/aggTrades và không thấy edge. Chỉ khai báo (bản sửa
  đổi riêng, trước khi chạy) **nếu lớp 1–3 có ít nhất một kết quả đạt mục 7**. Heatmap/limit order: UNVERIFIED.

## 7. Kiểm định và luật quyết định
- Đơn vị: R NET mỗi lệnh. Block bootstrap trên R (khối 5, 10, 20 lệnh; 10 000 lần; seed 0), H0: EV ≤ 0 một phía.
- **Họ 1 (lớp 1):** 4 biến thể × 3 tài sản = **12 test**, Holm trên 12.
- **Họ 2 (lớp 2, 3, 7):** chênh lệch EV (cặp lệnh cùng thời điểm) so với biến thể primary: 5 × 3 + 1 + 3 = **19 test**,
  Holm trên 19.
- **Một thành phần "có giá trị"** khi: Holm p < 0.05, EV dương ở **cả** train và validation, còn dương khi trượt giá
  và phí ×2, và ≥ 100 lệnh. Biến thể "đáng nghiên cứu tiếp" khi EV NET > 0 theo cùng tiêu chí.
- **Độ mạnh kiểm định (nói trước):** độ lệch chuẩn R ≈ 1.5–2 → với ~150–300 lệnh BTC chỉ phát hiện được EV
  khoảng ≥ 0.25–0.3R. EV thật nhỏ hơn sẽ trông như "không có edge".
- Tổng trial sau bài: 100 + 12 + 19 = 131 (+ độ nhạy). Báo cáo t-stat so với mốc t ≈ 3 (SPEC Tầng B).
- **Nếu không có gì đạt: kết luận không có edge**, không chỉnh tham số, không mở holdout.

## 8. Độ nhạy và khoảng cách với giao dịch thật (Phase 5, ghi trial, không dùng để chọn)
- Horizon ±20% (L 104/156, M 52/78, S 11/17, VS 1/3), buffer 0.25/1.0 ATR, fractal n = 2/5.
- Chi phí ×0.5/×2/×3; độ trễ vào lệnh +1 / +4 nến M15 (BTC); TP cần vượt 0/1/2 tick (NQ/ES).
- Rủi ro mỗi lệnh 0.25 → 3%: block bootstrap đường vốn 1 000 lệnh → trung vị và phân vị 95% max drawdown, chuỗi
  thua dài nhất, P(vốn < 50%) (risk of ruin), từ cùng chuỗi R. Tối thiểu vốn để 1 MNQ/MES vừa rủi ro 1%.
- NQ + ES cùng lúc: tương quan return ngày, % ngày cả hai cùng có lệnh cùng chiều, rủi ro gộp
  `√(r₁² + r₂² + 2ρ r₁ r₂)` với ρ ước tính (không coi hai lệnh 2% là độc lập).
- Mọi con số latency/fill là **giả định mô phỏng**, chưa đo trên lệnh thật.

## 9. Truy vết
Mỗi trial ghi vào `research/trials.csv`: thời gian UTC, trial_id, `strategy = mtf_momentum`, version 0.1.0, toàn bộ
tham số, khung, khoảng dữ liệu, hash dữ liệu, cấu hình phí/trượt giá/funding, GROSS và NET, trạng thái (kể cả lỗi).
Trade log: `research/trades/<trial_id>.parquet`.

## 10. Chi tiết thực thi lớp 1 (ghi 2026-12-07, sau khi chủ dự án duyệt, TRƯỚC khi chạy)
- "Swing gần nhất" = swing **xác nhận gần nhất theo thời gian** nằm dưới (long) / trên (short) giá đóng D1 t; swing
  chỉ hợp lệ khi nến xác nhận đã đóng trước thời điểm quyết định. Buffer dùng ATR(14) của nến khung swing đã đóng
  gần nhất. Điều kiện stop ≤ 3 × ATR(14, D1) so với giá đóng D1 t.
- Cách B: "s_S ngược hướng bây giờ hoặc trong 3 nến trước" (cửa sổ 4 nến tính cả nến t).
- TP 2R tính từ **giá khớp thật**: TP = fill + d·(2·(risk + c) + c). BTC: c = (2 × taker + trượt giá vào + trượt giá
  stop tối thiểu) × fill. NQ/ES: c = 2 × phí + trượt giá vào + 1 tick; TP và stop làm tròn ra xa theo tick.
- BTC: lệnh đặt ở nến M15 mở lúc 09:30 NY đầu tiên sau đóng nến D1 (cả cuối tuần, BTC chạy 24/7). Engine 0.3.0
  (chỉ thêm TP tính từ giá khớp; mọi hành vi cũ giữ nguyên, test cũ pass).
- p dùng cho Holm = **p lớn nhất** trong ba độ dài khối 5/10/20 (bảo thủ).
- Rủi ro mỗi lệnh trong engine BTC để mặc định 2% chỉ để tính đòn bẩy/thanh lý; kết quả đọc theo R.
