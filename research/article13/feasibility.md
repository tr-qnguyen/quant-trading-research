# Bài 13 — Phase 0 (kiểm tra repo) + Phase 1 (dữ liệu có đủ không)

Ngày 2026-12-07. Chưa viết code, chưa chạy backtest, chưa thêm trial, holdout vẫn khóa (mốc 2025-12-03).

## Kết luận ngắn

1. **Chiến lược này chưa thể backtest đầy đủ với dữ liệu miễn phí.** Heatmap / limit order / absorption theo
   sổ lệnh: **UNAVAILABLE** cho NQ/ES (phải trả tiền), **PARTIALLY AVAILABLE** cho BTC.
2. **Phần backtest được ngay:** Momentum + Volatility + Market Structure + Liquidity theo giá trên BTC
   (dữ liệu 15m–1d có sẵn), và bản D1 trên chỉ số NDX/SPX (chỉ là proxy, không phải hợp đồng futures).
3. **Phản biện quan trọng nhất:** phần lõi (momentum 20/60/120, vol sizing, order flow theo nến/aggTrades)
   **đã thử 100 lần và đều không có edge** (bài 5, 6, 9, 12 + bài 7, 11 đã lưu trữ). Chiến lược mới gom
   lại đúng các thành phần đó, cộng thêm hàng nghìn tổ hợp tham số. Thử hết lưới đó trên ~5 năm dữ liệu
   gần như chắc chắn sẽ tìm ra một biến thể "đẹp" do ngẫu nhiên.
4. **Vốn ~5 triệu VND (~$200) không đủ trade NQ/ES/MNQ/MES** ở mọi mức rủi ro 0.25–3% (xem mục 4).

## 1. Phase 0 — những gì đã có trong repo

| Phần | Module | Dùng lại được? | Kết quả cũ |
|---|---|---|---|
| Volatility: RW30, EWMA, GARCH(1,1), HAR-RV, QLIKE, Diebold–Mariano | `lab/signals/volatility.py` | Có (đã test) | Bài 8: EWMA đạt ngưỡng, HAR tốt nhất về điểm số |
| Momentum ROC đa khung + vol targeting | `lab/signals/momentum.py`, `lab/backtest/daily.py` | Có | Bài 9, 12: không có edge trên NQ, ES, BTC |
| Swing, HH/HL, ATR, regime MA/momentum/structure | `lab/signals/structure.py` | Có | Markov trạng thái D1 (Module 2) |
| PDH/PDL, phiên, đánh dấu sweep | `lab/signals/liquidity.py` | Có (thiếu PWH/PWL, equal highs/lows, phiên Asia/London theo DST) | dùng trong ICT, bài 1–4: không có edge |
| Ghép khung lớn chỉ dùng nến đã đóng | `lab/signals/mtf.align_closed` | Có, bắt buộc dùng | test Tầng A #6 |
| Engine theo lệnh: stop theo mark, gap, trượt giá theo ATR, funding thật, thanh lý | `lab/backtest/engine.py` | Có, **chỉ cho Binance perp** | Tầng A pass |
| Stop rủi ro cố định cho D1 | `lab/backtest/stops.py` (chưa commit) | Có | bài 12 |
| Delta, CVD, absorption, volume profile POC/VAH/VAL | `lab/signals/orderflow.py` | Có, nhưng profile chỉ **xấp xỉ** từ nến M15 | bài 5, 6: 0/18 luật có ý nghĩa |
| Kiểm định: bootstrap khối, Holm, t-test, chia thời gian | `lab/validation/` | Có | |
| Lịch sàn Mỹ (DST, ngày lễ) | `lab/data/us_calendar.py` | Có, chỉ 2026–2027 | |
| Tín hiệu live hằng ngày | `lab/live/daily.py` (chưa commit) | Có thể làm nền cho tầng live | |

**Chưa có / chưa đáng tin:**
- Không có engine cho **hợp đồng CME** (tick size, point value, roll, nghỉ 17:00–18:00 ET, số hợp đồng nguyên).
- Không có lịch tin (FOMC, CPI, NFP).
- Không có dữ liệu futures NQ/ES nào; NDX/SPX từ Yahoo là **chỉ số tiền mặt**, không có giờ đêm, không roll, không phải giá khớp được.
- Working tree đang có thay đổi chưa commit (bài 12, `stops.py`, `live/`); tôi không động vào.

## 2. Phase 1 — bảng khả năng dữ liệu

| Dữ liệu | NQ / ES (CME) | BTCUSDT perp (Binance) |
|---|---|---|
| OHLCV D1 | **PARTIAL** — chỉ số ^NDX/^GSPC Yahoo (đã có, 1999→) là proxy, không phải futures | **VERIFIED** — đã có 2021→ |
| OHLCV trong ngày (1m–1h) | **UNAVAILABLE miễn phí** đủ dài. Yahoo NQ=F chỉ vài ngày (1m) đến ~2 năm (1h), chuỗi nối, không có thông tin roll (chưa xác minh kỹ) | **VERIFIED** — 15m/1h/4h last + mark 2021→ |
| Trades (aggressor) → CVD, footprint | **UNAVAILABLE miễn phí**. Databento có (trả phí) | **VERIFIED** — aggTrades/trades Binance Vision miễn phí từ 2019–2020 (đã tải 1 lần rồi xóa; tải lại được) |
| Market Depth L2 theo từng mức giá (heatmap) | **Có nhưng TRẢ PHÍ**: Databento GLBX.MDP3 MBO (từng lệnh: thêm/hủy/khớp, timestamp ns). Tài khoản mới được **$125 credit**, MBO ES ~50 GB/tháng → credit chỉ đủ vài tuần/tháng, không đủ nhiều năm | **PARTIAL**. Miễn phí: `bookDepth` (2023-01→) chỉ có **tổng khối lượng trong dải ±1…5%** mỗi ~30–60 giây — **không thấy từng bức tường lệnh**, nên không đo được persistence/replenishment theo mức giá. Đầy đủ: Binance T_Depth/S_Depth chỉ cho **VIP 1+**; Tardis.dev trả phí (miễn phí ngày 1 mỗi tháng = 12 ngày/năm, đủ để viết/kiểm code, **không đủ để kết luận thống kê**) |
| Add / cancel / replenish riêng rẽ | Chỉ MBO (Databento, trả phí) | Chỉ diff L2 (Tardis/Binance VIP), suy ra gián tiếp; **không phân biệt chắc chắn hủy với khớp** nếu không ghép với trades |
| Lịch tin có lịch trước | **PARTIAL** — FOMC (federalreserve.gov), CPI/NFP (BLS) có lịch công bố công khai, phải tự gom | như trái |
| Tin bất ngờ (thuế quan, địa chính trị) | **UNAVAILABLE** dạng có timestamp đáng tin; không lọc trước được | như trái |

Thông số hợp đồng đã xác minh từ CME: MNQ = $2 × chỉ số, tick 0.25 = $0.50; Globex CN 18:00 → T6 17:00 ET,
nghỉ hằng ngày 17:00–18:00 ET; tháng H/M/U/Z. NQ = $20/điểm, ES = $50/điểm, MES = $5/điểm: **theo hiểu biết
chung, chưa mở trang CME từng hợp đồng → phải đối chiếu trước khi code.** Phí môi giới CME phụ thuộc broker
(bạn chưa có broker futures) → **chưa xác minh**.

## 3. Những phần backtest được / không được

| Lớp (thứ tự mục 13) | BTC | NQ / ES |
|---|---|---|
| 1. Momentum + Price Structure | Được | Chỉ D1 trên chỉ số (proxy). Cửa sổ NY trong ngày: **không** |
| 2. + Volatility | Được | D1 proxy |
| 3. + Liquidity (PDH/PDL, PWH/PWL, swing, equal H/L, phiên Asia/London) | Được | **Không** (cần dữ liệu trong ngày + giờ đêm) |
| 4. Absorption Rejection | Chỉ bản **không có sổ lệnh** (aggTrades: volume chủ động vs tiến triển giá, CVD) — bài 5/6 đã thử phần này, không có edge | Không |
| 5. Liquidity Breakout | Bản theo giá + executed volume: được. "Thanh khoản bị rút" vs "bị tiêu thụ": **không** | Không |
| 6. Volume Profile | Được (dựng đúng từ trades, không còn xấp xỉ) | Không |
| 7. News filter | Được (chỉ tin có lịch) | Không có dữ liệu trong ngày để đo |
| 8. Kết hợp | Được, nếu ≥ 1 lớp có giá trị | Không |

**Không giả lập heatmap từ OHLCV** — các ô "Không" sẽ ghi là UNVERIFIED trong báo cáo.

## 4. Vốn và kích thước hợp đồng

Với ~$200, rủi ro 0.25%–3% = **$0.50–$6 mỗi lệnh**.
- MNQ ($2/điểm): stop tối đa **0.25–3 điểm** cho 1 hợp đồng, chưa tính phí (~$1+/vòng tùy broker). NQ thường
  chạy vài chục điểm trong vài phút quanh giờ mở cửa → **không đặt được stop hợp lệ**.
- MES ($5/điểm): stop tối đa 0.1–1.2 điểm → **không khả thi**.
- NQ/ES full size: càng không.
- BTC: rủi ro $2–6 với lượng tối thiểu của Binance (cần kiểm tra lại min notional) → stop phải rộng vài
  phần trăm giá; **khả thi với swing H4/D1, khó với setup order flow stop hẹp.** Phí taker ≈ 0.05% × 2 + trượt
  giá là một phần lớn của 1R khi stop hẹp (bài 5: chi phí ≈ 12 bps, mọi tín hiệu order flow < 2 bps).

→ NQ/ES ở vốn hiện tại chỉ có thể là **nghiên cứu + paper trading**, không phải trade thật.

## 5. Rủi ro làm sai (phải chốt trước khi code)

1. **Bùng nổ số lần thử.** 4 horizon × khoảng tham số × 2 cách chuẩn hóa × cách A/B × lọc dài hạn có/không ×
   4 định nghĩa sideways (+ tổ hợp) × 7 mức rủi ro × 1 hay 2 lệnh × 6 loại liquidity × 3 cửa sổ tin = hàng
   nghìn biến thể, trong khi đã có 100 trial. Đề xuất:
   - Chốt **trước** một giá trị mặc định cho mỗi tham số (giữa khoảng: 130 / 60 / 14 / 2 ngày), chỉ chạy
     độ nhạy quanh nó, không chọn theo kết quả.
   - **Mức rủi ro không đổi expectancy tính theo R** — nó chỉ co giãn đường vốn. Tôi tính drawdown, chuỗi thua,
     risk of ruin cho 7 mức **từ cùng một chuỗi R** (một trial, không phải 7).
2. **Giờ NY theo mùa.** Mở cửa 9:30 New York = **20:30 giờ VN mùa hè (EDT), 21:30 mùa đông (EST)**. Cửa sổ
   21:20–23:00 của bạn đúng mở cửa vào mùa đông, nhưng mùa hè bắt đầu muộn 50 phút. London 08:00 = 15:00 VN
   mùa đông, 14:00 VN mùa hè. Code sẽ định nghĩa theo giờ New York/London, đổi sang giờ VN chỉ để hiển thị.
3. **"Ngày" của BTC ≠ phiên CME.** Momentum BTC tính theo ngày UTC (365 ngày/năm), NQ/ES theo phiên giao dịch
   (~252/năm): 60 ngày BTC ≈ 60 phiên NQ về số nến nhưng ≈ 84 ngày lịch. Mặc định đề xuất: đếm theo **số nến
   D1 của chính tài sản**, ghi rõ.
4. **Holdout.** BTC + NDX/SPX dùng chung mốc 2025-12-03. Chia trong mẫu: train 2021–2023, validation 2024 →
   2025-12-02 (BTC); NDX/SPX dài hơn nên train 2000–2017, validation 2018 → 2025-12-02.
5. **Tiêu chí đạt khai báo trước** (giống các bài trước): EV NET > 0 có Holm p < 0.05 tính trên số test của
   bài, ≥ 300 lệnh, dương ở cả train và validation, còn dương khi trượt giá ×2.

## 6. Giới hạn không giải quyết được bằng dữ liệu hiện có

- Setup A (limit order tồn tại / được bổ sung / bị rút) và heatmap: không kiểm chứng được trên NQ/ES; trên BTC
  chỉ ở mức dải ±1–5%, không ở mức từng bức tường.
- Không đo được latency, partial fill, queue position thật → mọi con số execution là **giả định mô phỏng**.
- Tin bất ngờ không lọc được.

## 7. Kế hoạch nếu bạn duyệt (mỗi bước dừng lại báo cáo)

- **Phase 2:** `research/article13/design.md`: luật lập trình được cho lớp 1–3 + 6–7 trên BTC và D1 NDX/SPX,
  tham số mặc định chốt trước, danh sách research question, ngưỡng đạt, số test.
- **Phase 3:** baseline lớp 1 (momentum ROC và ROC/σ EWMA, cách A vs B) — dùng lại `momentum.py`,
  `volatility.py`, `structure.py`, `engine.py`; test no-lookahead trước khi chạy.
- **Phase 4:** thêm từng lớp, ablation, multiple testing gộp với 100 trial cũ.
- **Phase 5–6:** độ nhạy phí/trượt giá/latency; tóm tắt live 10 mục (mở rộng `lab/live/daily.py`), số liệu
  backtest / forward / live tách riêng.
- NQ/ES trong ngày và L2: chỉ làm khi bạn duyệt nguồn dữ liệu (mục câu hỏi).

## Nguồn
- CME MNQ: https://www.cmegroup.com/markets/equities/nasdaq/micro-e-mini-nasdaq-100.html
- Databento CME MBO: https://databento.com/docs/datasets/glbx-mdp3 , credit: https://databento.com/docs/quickstart/set-up
- Binance order book lịch sử (VIP 1+): https://www.binance.com/en-BH/support/faq/how-to-download-historical-market-data-on-binance-5810ae42176b4770b880ce1f14932262
- Binance Vision `bookDepth` (đã tải thử file 2025-06-02: 27 430 dòng, dải ±1…5%): https://data.binance.vision/
- Tardis.dev Binance futures L2: https://docs.tardis.dev/historical-data-details/binance-futures
