# SPEC — Quant trading

> Mục tiêu hệ thống: **chứng minh một chiến lược CÓ hoặc KHÔNG có edge** bằng dữ liệu và kiểm định đáng tin cậy — không phải tạo ra backtest đẹp. Kết quả âm tính là kết quả hợp lệ.
>
> Ký hiệu: **[BẮT BUỘC]** = phải có để module "xong". **[MỞ RỘNG]** = làm sau, không chặn tiến độ. **[CHƯA XÁC MINH]** = phải kiểm tra thực tế trước khi dựa vào.

## 1. Phạm vi
- **Trade chính:** Binance USDⓈ-M perpetual **BTCUSDT**.
- **Chỉ nghiên cứu, chưa trade:** Nasdaq-100.
  - **QQQ ETF**: dữ liệu ngày, nguồn chính để nghiên cứu ý tưởng Nasdaq. Chỉ hỗ trợ chiến lược khung ngày.
  - **QQQUSDT** (Binance perp, niêm yết 2026-04-06): chỉ để so sánh với QQQ ETF. Không trade.
- **Dữ liệu Binance:** nến last price (15m, 1h, 4h, 1d), **nến mark price**, lịch sử funding (`fundingRate`, `fundingTime`, `markPrice`), thông tin chu kỳ funding (`fundingInfo` → `fundingIntervalHours`). Sau này: aggTrades.
- **Nguồn:** data.binance.vision + API công khai Binance. QQQ ETF: **Yahoo chart API** (từ 1999-03-10, ngày QQQ bắt đầu giao dịch), đối chiếu với chỉ số Nasdaq-100 `^NDX`. Stooq đã bị thay (2026-12-03): Stooq chặn tải tự động; Nasdaq.com (403) và FRED (không phản hồi) cũng không dùng được. Đổi nguồn tiếp → hỏi trước.
- **Phong cách trade:** theo xu hướng khung lớn. D1/H4 xác định trạng thái thị trường (tăng / giảm / nhịp hồi / đi ngang); H1/M15 tìm điểm vào (FVG, sweep...) cùng chiều. Đi ngang → không trade.
- **KHÔNG làm** (cho đến khi được yêu cầu): HFT, options, ML, web dashboard. Order book/heatmap: chủ dự án yêu cầu nghiên cứu từ 2026-12-07 (mục 11), chỉ trên dữ liệu đã xác minh. Không thêm công nghệ/mô hình chỉ để dự án phức tạp hơn.

## 2. Cấu trúc thư mục
```
Quant trading/
├── CLAUDE.md
├── SPEC.md
├── lab/
│   ├── data/        # tải, kiểm tra, lưu Parquet
│   ├── signals/     # mỗi tín hiệu 1 hàm: df -> Series {-1, 0, 1} hoặc forecast số thực
│   ├── backtest/    # engine, execution, chi phí, metrics
│   ├── validation/  # train/test, walk-forward, bootstrap, thống kê, multiple testing
│   ├── risk/        # sizing, liquidation, VaR/CVaR, stress test
│   └── live/        # bot (module 8)
├── data/raw/        # bất biến, không commit lên git
├── data/processed/
├── research/        # notebook + báo cáo .md + trials.csv
└── tests/
```

## 3. Hợp đồng dữ liệu (data contract)
- **Nến (last price và mark price, lưu riêng):** index `open_time` (UTC), cột `open, high, low, close, volume` (mark price không có volume), float64. Tăng dần, không trùng.
- **Funding:** index `funding_time` (UTC), cột `rate`, `mark_price`. Chu kỳ lấy từ dữ liệu thực tế / `fundingInfo`, **không giả định 8 giờ**.
- **Open interest (Binance Vision `metrics`, 5 phút):** index `create_time` (UTC, thời điểm chụp, không phải nến), cột `open_interest`; giá trị ≤ 0 là lỗi nguồn, coi như thiếu.
- **QQQ ETF:** index `close_time` = 16:00 America/New_York → UTC (giá đóng cửa chỉ biết từ lúc đó). Cột `open, high, low, close, volume` = **chỉ điều chỉnh split**; `close_raw` = giá giao dịch thật; `close_adj` = **split + cổ tức** (đã xác minh: tự tính lại từ 90 lần cổ tức theo phương pháp CRSP khớp Yahoo ≤ 0.1%).
- **QQQUSDT:** cột `us_session` (sàn Mỹ mở 9:30–16:00 New York, tính DST và ngày lễ). Lịch ngày lễ cần thư viện → hỏi trước.
- **Holdout [BẮT BUỘC]:** 12 tháng dữ liệu gần nhất (tính tại thời điểm tải lần đầu) bị **khóa** — ghi mốc ngày vào `research/holdout.md`. Mọi hàm đọc dữ liệu mặc định cắt bỏ khoảng này; muốn đọc phải gọi rõ `include_holdout=True`. Không vẽ, không thống kê, không backtest trên holdout cho đến khi chiến lược đã chốt; mở **một lần duy nhất**, ghi vào `trials.csv`, không chỉnh chiến lược sau khi mở.
- **Kiểm tra chất lượng [BẮT BUỘC]** — ghi vào báo cáo chất lượng, không tự "sửa":
  gap (nến thiếu), trùng timestamp, sai/lệch múi giờ, OHLC bất hợp lệ (high < max(open, close), low > min(open, close), giá ≤ 0), giá trị ngoại lai bất thường, và **nhất quán giữa nguồn** (data.binance.vision vs API trên cùng khoảng; last vs mark lệch bất thường).

## 4. Quy ước backtest
**Thời điểm**
- Tín hiệu tính đến hết nến t → vào lệnh ở `open[t+1]`.
- **Nhiều khung thời gian [BẮT BUỘC]:** tại thời điểm t của khung nhỏ, chỉ được dùng **nến khung lớn đã đóng gần nhất** (10h ngày 5 chỉ thấy nến D1 ngày 4, nến H4 đóng lúc 8h). Có một hàm duy nhất để ghép khung lớn vào khung nhỏ; mọi chỗ khác phải dùng hàm này.

**Loại giá [BẮT BUỘC]**
- Vào/ra lệnh thường, take profit: last price.
- Stop loss: theo cấu hình `stop_trigger` = `last` hoặc `mark` (Binance cho chọn), mặc định `mark`.
- Thanh lý: **luôn theo mark price**.

**Thứ tự sự kiện trong một nến (intrabar) [BẮT BUỘC]**
- OHLC không cho biết sự kiện nào xảy ra trước. Khi nhiều sự kiện có thể xảy ra trong cùng nến, giả định thứ tự **bất lợi nhất**: thanh lý → stop loss → take profit.
  - [~] (2026-12-04, engine 0.2.0) Thanh lý vs stop: giá thanh lý nằm xa hơn stop nên đường giá liên tục chạm stop trước → chỉ tính thanh lý khi nến mark MỞ CỬA vượt giá thanh lý (gap) hoặc stop không kích hoạt. Thấy qua 2 lệnh ở T00001 (nến CPI 14/02/2023).
- Giả định bất lợi nhất có thể **giết nhầm edge thật**. Vì vậy engine phải **đếm tỷ lệ lệnh rơi vào nến mơ hồ** và in trong metrics. Nếu tỷ lệ > 5% → **[BẮT BUỘC]** dùng nến 1m để xác định thứ tự thật và báo cáo cả hai kết quả (bảo thủ vs 1m). Nếu ≤ 5% → giữ giả định bảo thủ.

**Khớp lệnh stop [BẮT BUỘC]**
- Giá kích hoạt ≠ giá khớp. Giá khớp stop = giá kích hoạt + trượt giá bất lợi.
- Nếu nến mở cửa **vượt qua** stop (gap) → khớp tại `open` của nến đó, không phải tại giá stop.
- Trượt giá stop **không cố định**: tăng theo biến động (ví dụ tỷ lệ với ATR hoặc biên độ nến). Tham số cụ thể là giả định → phải chạy kiểm tra độ nhạy.

**Thanh lý [BẮT BUỘC khi dùng đòn bẩy]**
- Vốn nhỏ → chỉ ở tier thấp nhất: tính giá thanh lý gần đúng từ đòn bẩy và maintenance margin rate của tier 1 (isolated margin).
- **Luật an toàn:** mỗi lệnh phải có giá thanh lý nằm xa hơn stop loss ít nhất `liq_buffer` (tham số, ví dụ 1 ATR). Lệnh vi phạm → engine báo lỗi, không cho chạy. Nếu thanh lý vẫn xảy ra (gap) → mất ký quỹ của vị thế, ghi `liquidation` trong trade log.
- [MỞ RỘNG] Mô hình đầy đủ nhiều tier, cross margin.

**Chi phí [BẮT BUỘC]**
- Phí taker/maker theo biểu phí hiện hành (tham số). Chủ dự án chọn biểu phí tiêu chuẩn (2026-12-04): taker 0.05%, maker 0.02%.
- Trượt giá vào lệnh thường: tham số, có kiểm tra độ nhạy.
- Funding: tại đúng `fundingTime` thực tế, theo `rate × giá trị vị thế (mark price)`, chỉ khi đang giữ vị thế tại thời điểm đó.

**Output mỗi lần chạy:** trade log (có cột lý do thoát: tp / sl / liquidation / signal / end), đường vốn, metrics GROSS và NET.

## 5. Metrics bắt buộc
Số lệnh, tỷ lệ thắng, R trung bình, EV/lệnh (net), profit factor, Sharpe (năm hóa), max drawdown, chuỗi thua dài nhất, số lệnh bị thanh lý, % lệnh rơi vào nến mơ hồ, phân bổ lệnh theo trạng thái thị trường, EV và khoảng tin cậy 95% (bootstrap), t-stat kèm ghi chú giả định. In cả GROSS và NET.

## 6. Ba tầng kiểm chứng
Một chiến lược chỉ được coi là **ứng viên có edge** khi qua cả ba tầng. Không tầng nào đảm bảo lợi nhuận tương lai.

**Tầng A — Backtest validity** (kết quả có được tính đúng không?) — Module 4
1. Buy & hold: khớp thay đổi giá (trừ phí vào/ra) với sai số < 0.01%.
2. Tín hiệu ngẫu nhiên (1000 lần): EV trung bình ≈ −chi phí.
3. Tín hiệu "nhìn trộm" dùng `close[t+1]`: bị phát hiện/chặn.
4. Chuỗi giá tự tạo, kết quả tính tay (5–10 lệnh): khớp từng lệnh.
5. Test execution: stop bị gap → khớp ở open; stop và TP cùng nến → stop trước; lệnh vi phạm `liq_buffer` bị chặn; funding tính đúng khi chu kỳ đổi (8h → 4h).
6. Test nhiều khung thời gian: cố tình dùng nến D1/H4 **chưa đóng** → test phải phát hiện; hàm ghép khung chỉ trả về nến đã đóng.
7. Test holdout: hàm đọc dữ liệu mặc định không trả về khoảng holdout.

**Tầng B — Statistical validity** (kết quả có ý nghĩa thống kê không?) — Module 5
- Phân phối lợi nhuận lệnh, autocorrelation của kết quả lệnh.
- Khoảng tin cậy bằng bootstrap; **block bootstrap thử nhiều độ dài khối** và báo cáo độ nhạy (không chọn một độ dài cố định).
- t-stat: **mốc tham chiếu mặc định t ≈ 3** (Harvey, Liu & Zhu 2016 — do nhiều lần thử), luôn **kèm** đánh giá: các lệnh có độc lập không, đuôi dày, số lần thử. Mốc tham chiếu, không phải quy tắc tự động pass/fail.
- **Multiple testing [BẮT BUỘC]:** `research/trials.csv` được **dùng trong đánh giá** — báo cáo số lần thử liên quan và điều chỉnh kết quả theo số lần thử (ví dụ Deflated Sharpe Ratio [MỞ RỘNG]).

**Tầng C — Out-of-sample validity** (có tồn tại trên dữ liệu chưa dùng để thiết kế?) — Module 5, 8
- Train/test chia theo thời gian, walk-forward, các giai đoạn chưa thấy — **chỉ trên dữ liệu ngoài holdout**.
- Holdout (mục 3): kiểm tra cuối cùng, mở một lần duy nhất.
- Paper trading (Module 8) chỉ kiểm tra **vận hành**, không phải bằng chứng thống kê của edge.

## 7. Roadmap module
| # | Module | Yêu cầu chính | Xong khi |
|---|---|---|---|
| 1 | Data | BTCUSDT last + mark price (15m, 1h, 4h, 1d), funding + fundingInfo (≥ 3 năm); QQQ ETF; QQQUSDT 1h; kiểm tra chất lượng mục 3; **khóa holdout 12 tháng** | Có dữ liệu + báo cáo chất lượng + `research/holdout.md`; test data contract và test holdout pass; mục [CHƯA XÁC MINH] về QQQ đã xác minh hoặc ghi rõ giới hạn |
| 2 | Khám phá thống kê (ngoài holdout) | Phân phối return, fat tails, autocorrelation, volatility clustering; **% thời gian BTC ở mỗi trạng thái** (tăng / giảm / hồi / đi ngang); **Markov chain trạng thái D1**: ma trận xác suất chuyển P(trạng thái ngày mai \| hôm nay) = đếm số lần chuyển / tổng số ngày ở trạng thái gốc, kèm số mẫu mỗi ô, thời gian ở lại trung bình mỗi trạng thái (= 1/(1−P(ở lại))), và kiểm tra tính Markov (so P bậc 1 với bậc 2: trạng thái 2 ngày trước có đổi xác suất không) | Có báo cáo trước khi xây chiến lược; Markov tính trên nhãn TẠM, **tính lại khi Module 3 chốt định nghĩa regime** |
| 3 | Signals | **`regime` khung lớn** (D1/H4): chốt trước 2–3 định nghĩa — giá vs MA + độ dốc MA, lợi nhuận N ngày, cấu trúc đỉnh/đáy — và định nghĩa nhịp hồi; tín hiệu vào lệnh FVG, liquidity sweep (tín hiệu funding đã bỏ 2026-12-04, funding chỉ là chi phí). Mỗi tín hiệu có định nghĩa toán học, input/output rõ, không yếu tố cảm tính | Test trên dữ liệu tự tạo pass; **kiểm tra bằng mắt** (chủ dự án duyệt 2026-12-04, thay đối chiếu nhật ký vì nhật ký không có lệnh BTC kèm giá): 10 chart setup BTC ngẫu nhiên ngoài holdout, chart dừng ở nến tín hiệu (không lộ kết quả); ≥ 8/10 chủ dự án chấm "đúng setup" → xong, chart sai thì sửa luật trước khi backtest. Luật setup ICT của chủ dự án: **`research/ICT_RULES.md`** — đọc trước khi làm Module 3; ô `[ ]` chưa chốt thì hỏi, không tự chọn |
| 4 | Backtest engine | Mục 4 đầy đủ | Pass toàn bộ Tầng A (7 nhóm test) |
| 5 | Validation | Tầng B + Tầng C | Có báo cáo OOS + đánh giá multiple testing, không chỉ kết quả train |
| 6 | Research (3–5 bài). **Bài 1:** setup ICT có lọc xu hướng khung lớn vs không lọc — EV out-of-sample có cao hơn không? | Giả thuyết → phương pháp → thí nghiệm → kết quả → kết luận; lưu cả kết quả âm | Báo cáo tái lập được (chạy lại ra cùng kết quả) |
| 7 | Risk | **[BẮT BUỘC]** sizing theo ATR/biến động; block bootstrap Monte Carlo drawdown; stress test (lịch sử: 3/2020, 5/2022, 11/2022 + kịch bản giả định như gap qua stop); **edge decay: chạy lại với EV giảm 0–100%**. **[MỞ RỘNG]** risk of ruin, VaR & CVaR, tương quan BTC–QQQ, Kelly, GARCH, Monte Carlo đuôi dày | Báo cáo phân phối rủi ro, drawdown, kịch bản bất lợi và mức suy giảm edge mà chiến lược còn chịu được |
| 8 | Paper trading / live readiness | Testnet ≥ 4 tuần, dùng chung hàm signal; so sánh giá vào/ra, phí, funding dự kiến vs thực tế; ghi lỗi và độ lệch | Xác nhận hệ thống vận hành đúng. **Không** dùng làm bằng chứng edge |

## 8. Giới hạn đã biết
- BTC perp chỉ có vài năm dữ liệu, ít chu kỳ thị trường → kết luận walk-forward yếu hơn thị trường cổ phiếu lâu đời.
- Block bootstrap giữ được một phần cấu trúc phụ thuộc thời gian, nhưng không giải quyết thay đổi chế độ thị trường hay overfitting.
- Stress test không bao phủ được mọi rủi ro.
- Kết quả trên QQQ ETF (giờ sàn Mỹ) không áp dụng thẳng cho QQQUSDT (24/7).

## 9. Quyết định còn chờ xác minh
- [x] Nguồn QQQ: Yahoo, đủ từ 1999-03-10; có giá thật, giá điều chỉnh split và giá điều chỉnh split + cổ tức (xem mục 3). Giới hạn: chưa có nhà cung cấp giá QQQ thứ hai độc lập. Đối chiếu bằng ^NDX: lịch giao dịch khớp 100%, lợi nhuận ngày lệch trung vị 0.03% từ 2010; 145 ngày lệch > 1%, phần lớn ở 1999–2003, ghi trong `research/data_quality/data_quality.md`, không sửa.
- [x] Lịch ngày lễ sàn Mỹ: tự viết danh sách NYSE 2026–2027 trong `lab/data/us_calendar.py` (đối chiếu nyse.com 2026-12-03), không thêm thư viện. Hết 2027 phải bổ sung.
- [x] Biểu phí: tiêu chuẩn, taker 0.05% / maker 0.02% (chủ dự án 2026-12-04).
- [x] Maintenance margin rate tier 1 của BTCUSDT: dùng 0.4% (bảng công khai Binance, chủ dự án duyệt 2026-12-04), vẫn chưa đối chiếu trên tài khoản.
- [x] Mặc định Module 4 (chủ dự án duyệt 2026-12-04): `liq_buffer` = 1 × ATR(14) M15; ký quỹ = 5 × tiền rủi ro; đòn bẩy tối đa 125x; trượt giá vào 0.01%, trượt giá stop = max(0.02%, 0.1 × ATR); funding thiếu mark price → giá mở nến mark M15 tại giờ funding; nến thiếu mark → kích hoạt stop/thanh lý theo last price (đếm trong `mark_missing_bars`).
- [x] `stop_trigger` = `mark` — khớp cách chủ dự án đặt stop khi trade thật (xác nhận 2026-12-03, nhắc lại 2026-12-04).
- [x] Giờ phiên cho setup ICT = killzone kiểu ICT theo giờ New York (Asia 20:00–00:00, London 02:00–05:00, NY 07:00–10:00), chi tiết ở `research/ICT_RULES.md` (xác nhận 2026-12-04).

## 10. Trạng thái
- 2026-12-09 (scope revision 2): active BTCUSDT + QQQUSDT; GOLD (Dukascopy XAUUSD) research-only, recovery PARTIAL; ES paused. Monte Carlo G1/G2 ENGINE_READY — STRATEGY_NOT_VALIDATED (T00323). QQQUSDT L1 READY, L2/L3 BLOCKED (245 days, T00324). See research/foundation/READINESS_MATRIX.md.
- 2026-12-10 (recovery after shutdown): Dukascopy downloader made crash-safe (lock, fsync, orphan check, inventory; tests); XAUUSD download resumed, still PARTIAL (research/gold/XAUUSD_RECOVERY.md). Dashboard shows BTC/QQQ/GOLD, NQ/ES archived. QQQUSDT fee still UNVERIFIED (no API key), funding Special events checked. XAUUSD trial design DRAFT v2, not run, awaiting data gate + owner approval. No trial logged.
- 2026-12-10 (phase 3, `research/phase3/SUMMARY.md`): scope BTCUSDT, QQQUSDT, XAUUSD. BTC: momentum NOT VALIDATED (24 tests, Holm 1.0, underpowered), volatility PARTIAL (EWMA94 beats RW30; HAR-RV best but not significant vs EWMA), FHS intervals calibrate 1–2 day tails, momentum × vol does not help, trade MC STRATEGY_NOT_VALIDATED. QQQUSDT EXPLORATORY (245 days; fees unverified; costs, funding, spread and liquidation measured). XAUUSD: download and G1–G7 gate in progress; Family R trial awaits owner sign-off. Trials T00325–T00339; counter-review done, fixes applied.
- [x] Module 1 — xong 2026-12-03. BTCUSDT last + mark (1h, 4h, 1d) và funding 2021-01 → 2026-12, QQQUSDT 1h + `us_session`, QQQ ETF 1999-03 → 2026-12, `research/data_quality/data_quality.md`, `research/holdout.md` (mốc 2025-12-03), 50 test pass (gồm test data contract trên file Parquet thật).
  - Ghi chú dữ liệu: mark price trên vision thủng 9 ngày → đã bù từ API (ghi trong báo cáo). `mark_price` của funding trống trước 2023-10-31 (API không có) → để NaN.
- [x] Module 2 — xong 2026-12-03. `lab/validation/stats.py` (+ `tests/test_stats.py`, 62 test pass), `python -m research.explore` → `research/module2_report.md` + `research/fig/`. Thêm thư viện: matplotlib (đã duyệt).
  - Kết luận chính (ngoài holdout): return BTC đuôi rất dày (biến động > 5σ ở 1h: 179 lần thực tế, phân phối chuẩn dự đoán 0.02 lần; α Hill ≈ 2.6–3.4); **không** thấy tự tương quan của return khi dùng dải robust (số lag vượt dải ≈ mức ngẫu nhiên); volatility clustering mạnh (ACF |r| lag 1 ≈ 0.15–0.28, vẫn dương ở lag 48).
  - Trạng thái D1 (định nghĩa TẠM): MA200 → tăng 33%, hồi trong xu hướng tăng 17%, giảm 14%, hồi trong xu hướng giảm 4%, đi ngang 32%; momentum 60 ngày → tăng 41%, đi ngang 31%, giảm 28%. Hai định nghĩa bất đồng nhiều (chỉ ~43% số ngày cùng nhãn tăng/giảm/ngang) → Module 3 phải chốt định nghĩa trước khi xem kết quả chiến lược.
  - [x] Bổ sung 2026-12-04: Markov chain trạng thái D1 — `markov_counts`, `transition_probs`, `dwell_time`, `chi2_sf`, `markov_order_test` trong `stats.py`, mục 4 của `module2_report.md`. Nhãn TẠM, tính lại khi Module 3 chốt regime.
    - Trạng thái rất "dính": P(ở lại) 0.87–0.95, tức trung bình mỗi đợt kéo dài khoảng 7–22 ngày. Không có bước nhảy thẳng giữa up và down (ô = 0).
    - Kiểm định G² **bác bỏ bậc 1** ở cả hai định nghĩa: MA p = 0.003 (df 26), Momentum p ≈ 8e-12 (df 6). Trạng thái hôm kia có thêm thông tin → Markov bậc 1 chỉ là xấp xỉ. Lưu ý: nhiều ô có ít mẫu (pullback_down 70 ngày) nên xấp xỉ χ² của MA kém tin cậy.
    - Thời gian ở lại 1/(1−P) khớp độ dài đợt thực tế theo cấu tạo, không phải bằng chứng.
  - 2026-12-04: bổ sung regime Structure (HH/HL, `lab/signals/structure.py`) vào báo cáo; Markov tính lại trên cả 3 định nghĩa. Structure: P(ở lại) thấp hơn (mỗi đợt ~4–6 ngày), đi ngang 39% số ngày; G² vẫn bác bỏ bậc 1 (p ≈ 2e-5, df 36). Ba định nghĩa chỉ trùng nhãn 36–49% số ngày.
- [x] Module 1 bổ sung 2026-12-04: nến 15m last + mark (2021-01 → 2026-12), 207 648 nến; mark 15m thiếu 1 nến (ghi trong báo cáo, không sửa). Code đổi toàn bộ comment/nhãn sang tiếng Anh (CLAUDE.md).
- [x] Module 3 — xong 2026-12-04 (tạm). Chủ dự án xem 10 chart (`research/setup_charts/`): "chưa ưng 1 vài tấm nhưng tạm ổn". Giữ mặc định: FVG tối thiểu 0.1 × ATR, SL = swing M15 chưa bị quét ± 0.2 ATR. 103 test pass.
- [x] Module 4 — xong 2026-12-04: `lab/backtest/` (engine, metrics, trials), `lab/validation/lookahead.py`, `research/run_backtest.py`. Tầng A: 7 nhóm test pass (117 test toàn bộ). Chạy thật lần đầu: trial T00001–T00004 (lớp 0, TP first, rủi ro 2%/3%, tối đa 1/3 lệnh), dữ liệu 2021-01-01 → 2025-12-02. Chưa có: thứ tự 1m cho nến mơ hồ (chỉ tải khi > 5%).
- [x] Module 5 — xong 2026-12-04: `lab/validation/evaluate.py` (t-test, block bootstrap nhiều độ dài khối, Holm, phụ thuộc lệnh lớn nhất, chia thời gian), `research/validate.py` → `research/module5_report.md`. Dữ liệu 2021-01-01 → 2025-12-02. 124 test pass.
  - 64 trial (T00001–T00064; T00005–T00064 = lưới 60 biến thể khai báo trước, engine 0.2.0). Engine 0.2.0: chỉ thanh lý khi nến mark mở cửa vượt giá thanh lý (xem mục 4).
  - **Kết luận: không có ứng viên có edge.** Không biến thể nào có p Holm < 1 trên 64 trial; không biến thể nào đạt t ≈ 3.
    - TP "first" và "fixed": R trung bình NET −0.02 → −0.32 (GROSS ≈ 0); CI bootstrap 95% hầu hết nằm hẳn dưới 0. Chi phí ≈ 0.2R/lệnh vì SL sát (đòn bẩy TB ~30x).
    - TP "farthest": R trung bình dương nhờ 1–3 lệnh (một lệnh +490R, long 01/2023 → TP đỉnh lịch sử, giữ 14 tháng); bỏ 3 lệnh lớn nhất → âm. Ngoài mẫu (từ 2024-01-01) âm ở cả 10 biến thể.
    - Chọn biến thể tốt nhất trong mẫu (L4 farthest) → ngoài mẫu −0.67R/lệnh.
    - Lớp 4 (xác nhận M15) tốt nhất trong nhóm first/fixed (≈ −0.02 đến −0.10R) nhưng chỉ ~110 lệnh, CI rộng chứa 0.
- [x] Module 6 — xong 2026-12-04 (3 bài). Bài 1: lọc xu hướng D1+H4 vs không lọc (`research/article1/design.md` khai báo trước, `research/article1/run.py` → `research/article1/report.md`, tái lập được: 4 trial mới T00065–T00068 tính lại khớp từng lệnh).
  - Kết quả: **không có bằng chứng bộ lọc xu hướng giúp tăng EV ngoài mẫu** (Holm p ≥ 0.65 cả 4 so sánh). Ở lớp 0, bản không lọc có R NET +0.08 → +0.11 nhưng không có ý nghĩa (t ≈ 1.4, CI chứa 0, năm 2025 ≈ 0) → giả thuyết mới, cần dữ liệu mới để kiểm.
- Bài 2 xong 2026-12-04: SL rộng (xa hơn giữa swing chưa quét và mép xa của vùng) + bỏ lọc xu hướng (`research/article2/design.md`, `research/article2/run.py` → `research/article2/report.md`, trial T00069–T00072, tái lập khớp).
  - Kết quả: **không cấu hình nào có EV ngoài mẫu dương có ý nghĩa** (Holm p ≥ 0.66). Lớp 0: R NET ngoài mẫu +0.08 → +0.11 nhưng CI chứa 0; SL rộng chỉ giảm chi phí ~0.01R ở lớp 0 (SL swing thường đã nằm ngoài vùng), ~0.05R ở lớp 4; không tốt hơn SL swing có ý nghĩa.
  - Độ mạnh kiểm định: độ lệch chuẩn R ≈ 2.0 → cần ~1600 lệnh để phát hiện EV 0.1R ở t = 2; dữ liệu ngoài holdout chỉ có ~300–400 lệnh ngoài mẫu.
- Bài 3 xong 2026-12-04: chốt cứng ứng viên tốt nhất BTC (lớp 0, không lọc xu hướng, SL rộng, TP cố định 2R ròng = T00070) rồi chạy trên ETHUSDT + SOLUSDT chưa từng xem (`research/article3/design.md` khai báo trước, `research/article3/run.py` → `research/article3/report.md`, trial T00073–T00074, tái lập khớp). Dữ liệu ETH/SOL 2021-01 → 2025-12-02 (tải 2026-12-04, báo cáo `research/data_quality/data_quality_ETHUSDT.md`, `..._SOLUSDT.md`; holdout cắt chung mốc 2025-12-03).
  - Kết quả: **2,335 lệnh, R NET trung bình −0.005 (CI 95% −0.07 → +0.05), p = 0.59 → ứng viên BỊ LOẠI** theo luật khai báo trước. ETH ≈ 0, SOL hơi âm. Kết quả dương nhỏ trên BTC (+0.08R, t 1.44) không lặp lại → nhiều khả năng do ngẫu nhiên / chọn sau nhiều lần thử.
  - Tổng trial: 74. Module 6 đủ 3 bài. Holdout BTC **chưa mở** (không có ứng viên đủ điều kiện).
- Bài 4 (test ICT cuối cùng, yêu cầu chủ dự án) xong 2026-12-04: chỉ vào lệnh khi giá đã bật khỏi FVG ≥ 1 × ATR(14, M15) tính từ đáy/đỉnh kể từ lúc chạm, trong tối đa 8 nến M15 (`confirm_reaction`). Mọi thứ khác giữ như ứng viên bài 3. Chạy BTC + ETH + SOL (`research/article4/design.md` khai báo trước, `research/article4/run.py` → `research/article4/report.md`, trial T00075–T00077, tái lập khớp).
  - Kết quả: **3,231 lệnh, R NET trung bình −0.027 (CI 95% −0.08 → +0.03), p = 0.84 → KHÔNG được ủng hộ.** BTC +0.016, ETH −0.055, SOL −0.035. Kém hơn vào ngay khi chạm (−0.044R, không có ý nghĩa). Theo luật khai báo trước: **đóng hướng nghiên cứu ICT FVG.** Tổng trial: 77. Holdout BTC vẫn chưa mở.
- Bài 5 (order flow + volume profile, test dự đoán, chưa phải chiến lược) xong 2026-12-04: `research/article5/design.md` khai báo trước, `lab/data/flow.py` lấy taker buy volume từ file thô có sẵn (volume khớp đúng nến backtest) → `data/processed/{SYM}_flow_15m`, `lab/signals/orderflow.py` (delta, CVD, imbalance, volume profile ngày POC/VAL/VAH, 4 luật), `research/article5/run.py` → `research/article5/report.md`, `tests/test_orderflow.py`.
  - Kết quả (BTC+ETH+SOL gộp, GROSS): **không luật nào có ý nghĩa sau Holm (8 test)**. Tốt nhất: hấp thụ (absorption) h=1h +1.3 bps (p thô 0.012, Holm 0.09), quá nhỏ so với chi phí ≈ 12 bps. Luật 80% value area cho kết quả **ngược chiều** (−8 đến −11 bps); đây là quan sát sau khi xem dữ liệu, không phải edge, và đảo chiều vẫn dưới mức chi phí. Không thêm trial backtest; 8 test này được tính vào số lần thử.
  - Giới hạn: chỉ dùng dữ liệu theo nến (không có sổ lệnh, không có footprint từng giao dịch); volume profile xấp xỉ bằng cách chia đều volume trong [low, high] của nến M15.
- Bài 6 (footprint, bong bóng lệnh lớn, nến phân kỳ delta từ aggTrades) xong 2026-12-05: `research/article6/design.md` khai báo trước, **chỉ BTC** (chủ dự án chọn để tiết kiệm ổ đĩa, ≈ 34 GB dữ liệu thô giữ lại; ETH/SOL dở dang đã xóa), `lab/data/aggtrades.py` → `data/processed/aggflow/`, `research/article6/run.py`. ICT dừng tại bài 4; ICT trên Nasdaq không làm (quyết định chủ dự án 2026-12-04).
  - Kết quả (BTC, GROSS, `research/article6/report.md`): **không luật nào có ý nghĩa (Holm 10 test; gộp với bài 5 là 18 test: 0 có ý nghĩa)**. D1 nến phân kỳ delta ≈ +0.1/+1.0 bps; F1 stacked imbalance −5/−12.5 bps (436 lần); F2 retest ≈ −3 bps; B1 bong bóng theo dòng lệnh lớn +0.4/+1.0 bps; B2 bong bóng ở cực trị ≈ −1/−0.2 bps. Tất cả cách xa mức chi phí 12 bps.
  - Chất lượng dữ liệu: file aggTrades của Binance thiếu 8 ngày (cuối 2022) và 2022-09 có nến lệch tới 2× volume; tổng volume khớp 99.5%. Loại bỏ 2022-08 → 2022-11 không đổi kết luận.
  - Theo lộ trình đã chốt: **bước 1 không đạt → không mua dữ liệu NQ, không mở holdout.**
- Bài 7 "Creamer-lite" (phá vỡ thất bại ở value area + cấu trúc 1H/4H + xác nhận order flow) xong 2026-12-05, chỉ BTC: spec `research/creamer_spec.md` (luật code được / cần phán đoán / chưa test được, 8 câu hỏi Q1–Q8 còn mở), khai báo `research/archive/research/article7_design.md`, `lab/signals/creamer.py`, `lab/data/aggtrades.py --imbalance 4` → `data/processed/aggimb_400/`, `research/archive/research/article7.py` → `research/archive/research/article7_report.md`, `tests/test_creamer.py`. Trial T00078–T00081.
  - Kết quả: **S1 (397 lệnh) R NET −0.27, GROSS −0.02 → không có edge, kể cả trước phí.** S2 (+ cấu trúc) chỉ còn 25 lệnh, S3a (+ hấp thụ) 19, S3b (+ imbalance 400%) 5 → **không đủ dữ liệu để kết luận** (< 300 lệnh). Không tầng nào giúp có ý nghĩa (Holm).
  - Mọi ngưỡng trừ 400% là của chúng ta, không phải của Creamer; BTC không phải thị trường gốc của phương pháp (không có phiên, order flow chia nhiều sàn, phí gấp ~10 lần NQ). Gamma không test. Tổng trial: 81.
- Bài 8–10 (kế hoạch chủ dự án duyệt 2026-12-05: dự báo biến động → momentum theo biến động → order flow cho khớp lệnh → dashboard), dữ liệu 2021-01 → 2025-12-02, holdout chưa mở. Code: `lab/signals/volatility.py` (RW30, EWMA, GARCH(1,1) tự viết bằng numpy, HAR-RV, QLIKE, Diebold–Mariano), `lab/signals/momentum.py`, `lab/backtest/daily.py` (backtest theo tỷ trọng ngày, phí + funding thật + kiểm tra thanh lý), `research/article8/run.py`–`article10.py`, test `tests/test_volatility.py`, `tests/test_momentum.py`.
  - Bài 8 (dự báo biến động, đo bằng RV từ nến M15, 2022–2025): mọi mô hình tốt hơn trung bình 30 ngày về QLIKE (BTC: RW30 0.589, EWMA 0.492, GARCH 0.466, HAR 0.407). Theo luật khai báo chỉ **EWMA** đạt (Holm p 0.025 trên BTC và tốt hơn trên ETH, SOL); HAR tốt nhất về điểm số nhưng BTC Holm p 0.08. GARCH hiệu chỉnh tốt nhất: |r| > 2σ̂ 4.6% số ngày (lý thuyết 4.6%).
  - Bài 9 (momentum 20/60/120 ngày, long/short, khối lượng theo GARCH, mục tiêu 40%/năm; trial T00082–T00085): BTC Sharpe 0.43, CAGR 8.5%, max DD −34% so với mua và giữ Sharpe 0.55, CAGR 16.4%, DD −68%. **Không đạt** (p 0.37 và 0.53). Quan sát (không phải test khai báo): long-only theo biến động có Sharpe 0.63 và DD −46% trên BTC; giảm drawdown rõ trên cả 3 coin.
  - Bài 10 (order flow cho khớp lệnh, 292 lần đổi vị thế BTC): chờ order flow tệ hơn vào ngay −9.6 bps, không tốt hơn chờ cố định 4 giờ (Holm p 0.71) → **không dùng; vào lệnh ngay ở giá mở cửa.** Chờ 4 giờ tốn −12 bps (xu hướng tiếp diễn).
  - Dashboard (kế hoạch mục 4): artifact "Nghiên cứu BTC: dự báo biến động và momentum" (https://claude.ai/artifact/SBxug2UZ6DUyK469WZabg8, riêng tư), dữ liệu từ `research/dashboard_data.py` → `research/dashboard/*.json`, trang `research/dashboard/index.html`. Chỉ dữ liệu đến 2025-12-02; muốn hiển thị dữ liệu hằng ngày phải đợi sau khi holdout được dùng cho đánh giá cuối.
  - Bài 11 (2026-12-05): luật chu kỳ xu hướng H4 của chủ dự án + thoát kiểu "sweep" (`research/article11_design.md`, `lab/signals/trendcycle.py`, `lab/backtest/bars.py`). Thị trường chính NQ/ES = CFD US100Cash/US500Cash của XM qua MT5 (`lab/data/mt5.py`, thư viện MetaTrader5 được duyệt); BTC chỉ kiểm tra phụ. BTC (T00086–T00089): không biến thể nào có ý nghĩa (p 0.18–0.52), sweep không khác base. MT5 không đăng nhập được → chủ dự án chọn phương án B (sửa đổi ghi trong bản khai báo trước khi chạy): NQ/ES = chỉ số ^NDX/^GSPC từ Yahoo, khung D1, 1999 → 2025-12-02, chi phí CFD ƯỚC LƯỢNG (`lab/data/indices.py`). Kết quả (T00090–T00097): KHÔNG ĐẠT — 0/8 biến thể có lời có ý nghĩa (Holm p = 1.0 cả 8), sweep không giúp (Holm p = 1.0 cả 6); Sharpe −0.40 → +0.07. Quan sát sau (không kiểm định): chiều short âm trên cả NQ và ES. Tổng 97 trial. H4 trên XM vẫn có thể chạy sau bằng `lab/data/mt5.py` nếu đăng nhập được.
- **Lộ trình order flow, chủ dự án chốt 2026-12-05:**
  1. Test BTC trước (bài 6, dữ liệu đến 2025-12-02, holdout không đụng).
  2. **Chỉ khi** một luật đạt ngưỡng khai báo (Holm p < 0.05, ≥ 12 bps, OOS > 0): khai báo chiến lược + backtest bằng engine trên BTC, rồi kiểm chứng trên **NQ futures (CME, Databento, trả phí, tài khoản và API key do chủ dự án tạo, key để trong `.env`)** cùng khoảng 2021-01 → 2025-12-02. Kiểm tra giá dữ liệu trước khi tải.
  3. Nếu vẫn đạt: dùng **holdout một lần duy nhất cho cả BTC (Binance) và NQ**, cùng mốc cắt 2025-12-03, luật và tham số đóng băng trước khi mở. Dữ liệu NQ từ 2025-12-03 cũng là holdout, không được xem trước.
  4. Nếu bước 1 hoặc 2 không đạt: không mua dữ liệu NQ, không mở holdout; ghi kết quả âm.
  - `lab/signals/`: `mtf.align_closed` (hàm DUY NHẤT ghép khung lớn, chỉ nến đã đóng), `structure` (ATR, swing fractal, xu hướng HH/HL, 3 định nghĩa regime: MA, momentum, structure), `fvg` (FVG/IFVG có vòng đời), `liquidity` (đỉnh/đáy ngày trước, swing D1, phiên killzone, đánh dấu bị quét, tín hiệu sweep), `ict` (setup theo `research/ICT_RULES.md`, lớp 0/1/3/4 qua config).
  - `tests/test_signals.py`: 24 test trên dữ liệu tự tạo, gồm test nến khung lớn chưa đóng (Tầng A #6) và test không look-ahead cho toàn bộ setup (cắt dữ liệu giữa chừng → setup trước điểm cắt không đổi). Test này đã bắt một lỗi thật (so thời gian micro giây với nano giây → TP dùng mức giá tương lai), đã sửa. Toàn bộ: 99 test pass.
  - Số setup ngoài holdout (2021-01 → 2025-12, TP "first"): lớp 0: 623, lớp 1: 946, lớp 2: 404, lớp 3: 408, lớp 4: 109 (sau khi sửa SL = swing chưa bị quét) (lớp 2–4 cộng dồn premium/discount). Chỉ đếm, chưa tính lãi lỗ.
  - `python -m research.ict_setups` → `research/ict_setups.csv` để chủ dự án đối chiếu với nhật ký thật.
  - Chi tiết thực thi Claude Code tự chọn: `research/ICT_RULES.md` mục 10 (`[~]`, chờ duyệt). Lớp 2 premium/discount đã code (2026-12-04); tín hiệu funding đã bỏ.

- 2026-12-05, quyết định chủ dự án: bài 7 (Creamer-lite), bài 10 (khớp lệnh bằng order flow) và bài 11 (luật chu kỳ xu hướng) KHÔNG công bố. Code, báo cáo và trade log đã chuyển vào `research/archive/` (không đưa vào git, vẫn giữ trên máy). Các trial T00078–T00081 và T00086–T00097 VẪN nằm trong `research/trials.csv` và vẫn được tính vào tổng 97 lần thử (quy tắc 6).
- 2026-12-05, dọn dẹp theo yêu cầu chủ dự án: (1) đã XÓA aggTrades thô BTC (~34 GB, `data/raw/binance_vision/futures/um/monthly/aggTrades/`); các đặc trưng đã tính (`data/processed/aggflow/`, `aggimb_400/`) vẫn giữ. Muốn chạy lại bài 6 từ đầu: `python -m lab.data.aggtrades --symbol BTCUSDT` (tải lại miễn phí từ Binance Vision). (2) `research/` sắp xếp lại: mỗi bài một thư mục `research/articleN/{run.py, design.md, report.md}`, chạy bằng `python -m research.articleN.run`; báo cáo chất lượng dữ liệu ở `research/data_quality/`.
- Bài 12 (2026-12-05): momentum ngày (20/60/120) + rủi ro cố định 2%/lệnh, stop = 3σ GARCH, tối đa 3× (`research/article12/`, `lab/backtest/stops.py`, `lab/data/indices.py` khôi phục từ archive + EUR/USD + lãi suất ECB). NQ/ES dùng ^NDX/^GSPC Yahoo từ 2000-06, chi phí CFD ƯỚC LƯỢNG. Kết quả: NQ (T00098) Sharpe 0.00, p 0.51; ES (T00099) Sharpe 0.07, p 0.35 → không có edge; BTC (T00100, tham chiếu, 2022-02 → 2025-12) Sharpe 0.63, p 0.087. EUR/USD: dữ liệu Yahoo không đạt kiểm tra (open/close/high/low lệch khung thời gian) → EUR và trial danh mục CHỜ chủ dự án chọn nguồn dữ liệu. Tổng 100 trial.
- Bài 13 (2026-12-07, ĐANG KHAI BÁO, chưa chạy): chiến lược đa thị trường của chủ dự án (momentum 4 khung + cấu trúc + volatility + liquidity + order flow). Phase 0–1: `research/article13/feasibility.md` — heatmap/L2 NQ/ES chỉ có trả phí (Databento), BTC miễn phí chỉ có độ sâu theo dải ±1–5% (`bookDepth` 2023→) → phần heatmap/absorption theo sổ lệnh UNVERIFIED. Chủ dự án chốt: chỉ dữ liệu miễn phí; tham số chốt trước + độ nhạy; NQ/ES (proxy ^NDX/^GSPC D1) chỉ nghiên cứu + paper, tiền thật chỉ BTC (vốn ~$200 không đặt được stop hợp lệ với MNQ/MES). Phase 2: `research/article13/design.md` (mục `[~]` chờ duyệt). Chưa có trial mới; tổng vẫn 100.
  - Lớp 1 chạy 2026-12-07 (T00101–T00112, engine 0.3.0 = thêm TP tính từ giá khớp; `lab/backtest/futures_d1.py` cho NQ/ES proxy; `momentum.mtf_direction/structure_stops/mtf_setups`; `us_calendar.next_ny_open`; `tests/test_article13.py`, 199 test pass). **Không biến thể nào đạt: Holm p = 1.0 cả 12**, p thô nhỏ nhất 0.22. Primary B+L: BTC +0.11R (59 lệnh, dưới mức tối thiểu 100), NQ +0.04R, ES +0.04R. Quan sát sau (không kiểm định): short âm trên NQ/ES ở cả 4 biến thể. Báo cáo `research/article13/report.md`. Tổng 112 trial. Lớp 2/3/7 (19 test đã khai báo) chờ chủ dự án quyết định chạy hay đóng bài.
  - 2026-12-07, chủ dự án nghi ngờ kết quả: (1) audit độc lập `research/article13/audit.py` — tín hiệu viết lại bằng vòng lặp khớp 100% (12 tổ hợp), 1 525 lệnh kiểm lại từng nến 0 sai lệch, look-ahead trên dữ liệu thật pass; (2) độ nhạy mục 8 (T00113–T00148, 36 trial): EV −0.15 → +0.15R, p thô nhỏ nhất 0.13 → kết quả không phụ thuộc tham số. Tổng 148 trial. Số lệnh ít (~13/năm BTC) là do thiết kế D1 (1 lệnh mở, giữ đến SL/TP), không phải lỗi; cách vào lệnh trong ngày của chủ dự án (2–3 lệnh/tuần) chưa được đặc tả → bài mới nếu làm.
- Bài 14 (2026-12-07, CHƯA KHAI BÁO): nghiên cứu mới theo cấu trúc ba tầng (mục 11). Nguồn dữ liệu NQ/ES/BTC: `research/article14/data_sources.md`. Chờ chủ dự án duyệt mục 11 và quyết định dữ liệu trước khi viết `research/article14/design.md`. Chưa có trial mới (tổng 148).

- 2026-12-09, **foundation audit + dọn workspace** (`research/foundation/REPORT.md`, chỉ mục `research/INDEX.md`): phạm vi chỉ BTC, NQ, ES, GOLD (ETH/SOL ra khỏi phạm vi; ICT, order flow bài 5–6, ETH/SOL chuyển vào `research/legacy/`, không xóa gì). Dữ liệu: **0/4 PASS** (BTC, GOLD PARTIAL; NQ, ES BLOCKED vì không có intraday futures miễn phí). Momentum 130/65/14/2: **chỉ mô tả, không dự báo** trên cả 4 tài sản (T00306–T00310). Volatility: NQ/ES GJR-N đạt cho rủi ro D1 trên futures; BTC EWMA PARTIAL (σ thấp); GOLD NOT VALIDATED (T00311–T00314). Backtest cũ chưa được audit lại → coi là chưa kiểm chứng. Bài 16 không đổi, chờ chủ dự án ký.
- 2026-12-09, **Milestones A/B momentum + volatility** (`research/foundation/MOMENTUM_VOLATILITY_CLOSEOUT.md`, `READINESS_MATRIX.md`): A (calculation layer `research.foundation.calculate`, one schema) DONE for all 8 pairs. B: momentum BTC NOT VALIDATED (underpowered), NQ/ES NOT VALIDATED, GOLD BLOCKED; volatility NQ/ES GJR-N VALIDATED for daily σ (reused segment, 1 % tail under-stated), BTC EWMA NOT VALIDATED (σ too low), GOLD BLOCKED (T00315–T00322). Counter-review fixes: collector closed-bar margin, stale-return rule, bear count on prices. Article 16 unchanged.
- 2026-12-14, **audit + sửa lỗi** (chủ dự án giao toàn quyền; chi tiết `research/notes/SYSTEM_BUILD_AUDIT_20261214.md`): (1) `stops.py` khớp stop có trượt giá theo SPEC §4 (`STOP_SLIP`, mặc định); bài 12 / T00298 tái lập bằng `NO_SLIP`. (2) floor của `har_forecast` chỉ dùng RV quá khứ (dự báo cũ trùng khớp tuyệt đối trên BTC/ETH/SOL). (3) `lab/live/daily.py` RETIRED (luật bài 12 không có edge). (4) Pre-session không còn hiện bias bài 13 LONG/SHORT. `pytest`: 494 passed. Không trial mới, không commit. Phát hiện: holdout đã mở 2026-12-07 nên BTC chỉ còn dữ liệu forward là sạch; L2 phủ 9.7 % số phút (2026-12-07 → 12-14); đồng hồ máy chậm 16.5 s, Windows Time không chạy.
- 2026-12-14, **Bài 17 — Market State Board** (khai báo trước `research/article17/design.md`, kết quả `research/article17/report.md`, T00340–T00345): `lab/live/state.py` (toán L0–L5), `lab/live/board.py` + `board_calc.js` (trang, Trading menu phím 6). σ theo mùa vụ thắng σ ngày × √thời gian ở cả 6 horizon (Holm ≤ 0.017); σ hiệu chỉnh đúng cỡ 15m–24h, 72–120h không chắc; MC tin được đến ~4h, xác suất chạm ở ≥ 24h cao hơn thực tế 12–21 pp; momentum 0/25 ô có thông tin. Không kết luận holding period tối ưu (chưa có entry/exit được kiểm định).
- 2026-12-14, **Bài 18 — Board cho QQQUSDT, XAUUSDT + sự kiện Mỹ** (khai báo trước `research/article18/design.md`, kết quả `research/article18/report.md`, T00346–T00350): dữ liệu 15m hai perp từ ngày niêm yết (0 nến thiếu); mô hình bài 17 với lịch sử tối thiểu ngắn hơn (90/60/60 ngày). Vàng: σ đúng 15m–1h, hơi nhỏ 4h–72h (z² 1.12–1.18), đỏ ở 120h. QQQ: chỉ 6 tuần đánh giá, CI rất rộng, chỉ mô tả. BTC quanh tin: 15 phút đầu sau CPI ×4.8 σ, FOMC ×4.0, NFP ×2.0; 4h sau ×1.7 / ×2.0 / ×1.2. Lịch FOMC/CPI/NFP chính thức `research/calendar/`. Board 3 tab + cảnh báo sự kiện 24h + tương quan 30/90 ngày. Journal paper `lab/live/paper.py` (phím 7–9).
- 2026-12-15, **Bài 19 — Model khác cho Board** (khai báo `research/article19/design.md`, báo cáo `report.md`, T00351–T00354, BTC 2023-02 → 2025-11, trước holdout): HAR thắng EWMA mùa vụ ở cả 6 horizon (QLIKE thấp hơn 7–22%), HAR + DVOL Deribit thắng thêm ở 4/6 → σ BTC trên Board giờ là HAR + DVOL (DVOL cũ > 3h thì quay về model B). σ điều chỉnh tin: bị loại (đếm trùng, z² 0.1–0.7). Bảng chạm từ lịch sử: không tốt hơn MC, bị loại. Dữ liệu mới `data/processed/BTC_DVOL_1h.parquet` (`lab/data/deribit.py`).
- 2026-12-15, **Bài 20 — Co giãn đường MC theo HAR** (T00355): chỉ thắng ở 15m và 1h, đuôi 1% xấu đi ở 72–120h → không áp dụng. Board thêm 5 đường giá mẫu (minh hoạ). Journal paper: giới hạn −3R/ngày, −6R/tuần, 3 lệnh/ngày (gắn cờ), bảng hiệu chỉnh P(stop trước).
- 2026-12-15, **Thu thập dữ liệu phái sinh Binance + lịch sử dài cho vàng/QQQ** (không có tín hiệu, không đổi model hay Board, không trial): `lab/data/derivs_collector.py` lưu vào `data/raw/binance_derivs/derivs.sqlite` (chỉ INSERT OR IGNORE, giữ JSON gốc): OI 5m 30 ngày (8638 nến, 0 lỗ), funding BTCUSDT từ 2019-09-10 (7959 sự kiện, khoảng cách 8h đo được chứ không giả định), fundingInfo mỗi ngày, luồng thanh lý `!forceOrder@arr` (mọi symbol). **Luồng thanh lý KHÔNG đầy đủ**: Binance chỉ gửi tối đa 1 lệnh/symbol/giây → chỉ là cận dưới; máy ngủ/tắt/mất mạng = mất vĩnh viễn. Binance đã chuyển luồng sang `/market/ws/` (đường `/ws/` cũ bắt tay được nhưng im lặng). Task Scheduler: `lab/live/install_derivs_tasks.ps1` (WS khi đăng nhập + khởi động lại mỗi 15 phút, sync hằng ngày 00:30 UTC). Báo cáo sức khỏe: `python -m lab.data.derivs_collector report` → `research/data_quality/binance_derivs_health.md`. Chủ dự án duyệt Dukascopy (2026-12-15): `XAUUSD_duka_1h` 2004-01 → 2026-11 (138 962 nến BID + ask_close; spot, KHÔNG phải XAUUSDT perp; lợi suất ngày khớp XAUUSDT 303/303 ngày trong 1%), `QQQ_duka_1h` (CFD trên QQQ ETF từ 2017, đang tải; Dukascopy giới hạn tốc độ) qua `research/foundation/dukascopy_export.py`, báo cáo `research/data_quality/dukascopy_xau_qqq.md`. Không cần thư viện mới. `pytest -q` 559 passed.
- 2026-12-15 (tiếp), **Kiểm soát độ mới dữ liệu trên Board** (không đổi model): collector thêm XAUUSDT, QQQUSDT (OI 5m đủ 30 ngày; funding XAUUSDT 4h đo được); sync chỉ `ok` khi dữ liệu thật sự mới (`empty` khi API trả 200 rỗng, `stale` khi cũ). Board: trang tự làm mờ mọi số và ghi "stale" khi quá 20 phút kể từ lúc dựng (kiểm tra trong trình duyệt), tự tải lại mỗi 5 phút nếu form chưa sửa; một dòng chữ trạng thái collector (luồng thanh lý, lần sync cuối, lỗi theo symbol), bỏ nhãn trạng thái dạng tag. Task `QuantTrading-Board` dựng lại Board mỗi 15 phút (`--auto`: không lưu bản HTML theo giờ, không board.json, exchangeInfo lưu 1 bản/ngày, ~0.2 MB raw/lần). `pytest -q` 563 passed.
- 2026-12-15, **Bài 21 — Đuôi rủi ro và rủi ro chạm stop của Monte Carlo** (thiết kế v2 `research/article21/design.md` được duyệt trước, báo cáo `report.md`, T00356–T00360, BTC 2023-02 → 2025-11, walk-forward, không đụng holdout): **giữ M0**, không mô hình nào đạt luật (Holm p = 1.0 ở cả 9 ô). M3 (EVT) **không hợp lệ do lỗi công thức trong thiết kế** (nhân θ vào phân vị biên), phát hiện sau khi chạy, không sửa-chạy-lại. Mô tả: với khoảng tin cậy có xét chồng lấn, đuôi dưới của M0 nằm trong sai số; chỗ hụt rõ là đuôi trên 120h (2.8%). M1 (block bootstrap) sửa gần đúng hoàn toàn xác suất chạm ±1σ (dự báo 40–42% vs thực 40–42%, M0 50–53%) nhưng không tính vào quyết định. Board không đổi.
- 2026-12-15 (tối), **Bài 22 — Xác suất chạm: M1 vs M0** (`research/article22/`, T00361–T00364) và **Bài 23 — EVT đã sửa (M3c)** (`research/article23/`, T00365–T00366); thiết kế khai báo và băm trước khi chạy, chủ dự án duyệt. Bài 22 dùng năm đã mở 2025-12-03 → 2026-11-27 (không sạch; M1 chưa từng chạy ở đây). **Giữ M0 ở cả hai bài.** Bài 22: M1 thắng rõ Brier chạm ±1σ (−9% ở 24/72/120h, Holm p ≤ 0.003) nhưng trượt luật không-kém-hơn cho stop −2/−3σ và IS98 do khoảng tin cậy rộng (720 origin). Sai số Board so với thực tế: chạm ±1σ dự báo ~58% vs thực ~40%; stop −3σ trong 5 ngày dự báo 0.4% vs thực 5.0% (2025–26). Bài 23: M3c hợp lệ (đuôi 1% gần danh nghĩa, ξ 0.1–0.5 = đuôi dày) nhưng không thắng IS98 (Holm p = 1.0). Board ghi kích thước sai số đo được vào chú thích. Đổi giao diện Board (nền tối hơn, viền sao trắng chỉ để trang trí, đường Monte Carlo phát sáng; không thêm số liệu). Kiểm tra toàn bộ dữ liệu: `research/data_quality/active_check_20261215.md` (không gap, không trùng, OHLC hợp lệ; 1 nến mark 15m thiếu; mark_price của funding trống trước 2023-11 do API). Dọn file: báo cáo trạng thái cũ chuyển vào `research/notes/`, audit H1-R vào `research/h1r/`. Task `QuantDailySignals` (bài 12 đã ngừng) được tắt.
- 2026-12-15 (khuya), **Gia cố hệ thống dữ liệu** (không đổi model, không trial, không đụng holdout): `lab/data/gate.py` — Data Quality Gate 10 kiểm tra (schema, timestamp/UTC, thiếu nến, trùng, OHLC, bất thường z>30, độ mới, so với giá mark, instrument hỗ trợ, đủ lịch sử), trạng thái HEALTHY / DEGRADED / STALE / INVALID (+ UNSUPPORTED); Board chạy gate trước khi tính, STALE/INVALID thì không hiện số. `lab/data/collector_health.py` — health theo từng mã × dataset (OI, funding, thanh lý): heartbeat, lần sync thành công cuối, thời điểm dữ liệu thật, lỗi cuối, lỗ 30 ngày, độ trễ; HTTP 200 không đủ để HEALTHY. Board: khung trạng thái mỗi tài sản (data, collector, giờ dữ liệu, model M0, giờ dự báo, cảnh báo đuôi BTC; QQQ/vàng ghi 'chưa kiểm định đuôi'). Lỗi đã biết được phân loại và đo ảnh hưởng (`research/data_quality/known_issues_20261215.md`): nến mark 15m 2023-11-10 03:45 là lỗ nguồn (không có trong file vision), 0 lệnh thoát trong nến đó; mark_price funding trống trước 2023-10-31 là giới hạn API, sai số thay thế tối đa 5.7e-08 notional/sự kiện. QQQ Dukascopy tải xong và xuất `QQQ_duka_1h` (từ 2017-01-26, 17 353 nến): 234/238 file đạt, đủ 119 tháng BID, 4 tháng ASK lỗi timeout (ask_close để NaN); 2 475 ngày phiên: 2 469 đủ, 6 thiếu một phần (9 giờ), 0 ngày mất; lệch giá đóng cửa so Yahoo trung vị 0.013% → PARTIALLY VERIFIED (`research/data_quality/qqq_duka_quality_20261215.md`). Báo cáo tổng kết: `research/notes/system_hardening_20261215.md`. Vận hành: README mục Operations, HUONG_DAN mục 1a.
- 2026-12-15 (khuya, tiếp), **Độ tin cậy L2 + đặc tả chiến lược liquidity** (không trial, không đổi model, không đụng holdout/preregistration cũ, không commit): recorder L2 có ngân sách dung lượng (chủ dự án: tối đa 150 GB, chừa 20 GB đĩa; dừng ghi, không bao giờ xoá) và heartbeat ghi thời điểm flush; collector health tách process / kết nối / nhận event / ghi xuống đĩa / coverage / dung lượng. Báo cáo coverage theo ngày `research/data_quality/l2_coverage.md`: **coverage 11.5 %** (22.3 h hợp lệ / 194 h), 98.5 % thời gian đã ghi là sổ lệnh hợp lệ, 0 sai lệch / 29,093 mức; khung 09–12 NY chỉ 1.3 h. Đồng hồ máy chậm 1–16 s so với Binance tới 2026-12-15 → join theo thời gian sàn E. Feature order flow (`lab/signals/orderflow_l2.py`, định nghĩa `research/orderflow/features.md`, kiểm chứng `feature_validation_20261215.md`): aggTrades khớp kline, OFI khớp Cont–Kukanov–Stoikov (R² 0.44–0.63). SRL2-v0 có preregistration + hash (`research/journal/SRL2_v0_preregistration.md`, `prereg_registry.csv`, test khoá). Bài 14 bước 3: **BLOCKED** (`research/article14/readiness_l2.md`): SRL2-v0 cần ~11 năm dữ liệu cho 100 sự kiện. Paper journal thêm instrument, spread lúc ghi, bằng chứng SRL2 có cấu trúc. Chi tiết: `research/notes/l2_milestone_20261215.md`.
- 2026-12-15 (khuya, chốt gói), **Đóng gói cho vài tháng paper trading** (không trial, không đổi model, không đụng holdout): sửa 3 lỗi do code review tìm ra — ghi heartbeat thất bại không còn làm rớt kết nối L2; một dòng hỏng trong `sessions.csv`/`heartbeat.json` không còn làm Board ngừng cập nhật; `orderflow_ref` của nhật ký paper trỏ đúng file L2 chứa thời điểm kế hoạch. Recorder L2 ghi thêm `heartbeats.csv` (process bị kill vẫn được tính coverage). Menu thêm phím 5 (sức khoẻ collector) và W (coverage hằng tuần); `research/journal/HUONG_DAN.md` mục 3a hướng dẫn vận hành khi vắng. Máy không ngủ khi cắm sạc. ML: chỉ audit + thiết kế (`research/ml/ml_audit_20261215.md`, kết luận PREPARE DATA FIRST); bản nháp chờ duyệt: bài 24 (bookTicker), bài 25 (ML plan evaluator).
- 2026-12-15 (đêm), **Bài 25 — ML đánh giá kế hoạch** (`research/article25/`, T00367–T00374; thiết kế chủ dự án duyệt, khoá hash trước khi có dữ liệu): hồi quy logistic ước lượng P(chạm target trước stop) cho kế hoạch cố định, so với M0 của Board, M1 (bài 22) và M0 hiệu chỉnh isotonic; walk-forward 2023–2025, nhãn bằng `paper.settle` trên nến 1m. **Bị loại**: kém M0 ở cả hai cấu hình (B1 log loss 0.374 vs 0.362); Board giữ M0. Hai cấu hình cố định đều lỗ sau phí (−0.04R và −0.21R mỗi lệnh). Sửa lỗi `paper.settle` khi dòng funding thiếu mark price.
- 2026-12-15 (đêm, tiếp), **Kiểm toán lại bài 1–14** (`research/audit_1_14/report.md`, không trial mới, không đụng holdout): chạy lại mọi bài trong một git worktree tạm; bài 1–4, 7 khớp từng lệnh với trade log, bài 5, 6, 10, 11 báo cáo giống từng byte, bài 13–14 trial chạy lại giống hệt, bài 8 chỉ lệch chữ số thứ 3 của GARCH. Sửa funding 2026-12-14 đổi R trung bình tối đa 0.005 R (77 trial ICT, không đổi dấu); trượt giá stop đổi Sharpe bài 12 ≤ 0.003. Không kết luận nào đổi. Sửa lỗi: báo cáo trong mẫu bài 13 gộp nhầm trial holdout khi tạo lại. Board: nút Update price (giá Binance trực tiếp), icon app. Tài liệu học: `research/journal/KIEN_THUC.md`. README viết lại.
- 2026-12-15 (khuya), **Menu gọn + sổ tay bản 2** (không trial, không đổi model): màn hình chính menu chỉ còn phím dùng khi trade (1 Board, 2–4 paper, H hướng dẫn, K sổ tay, M công cụ khác: báo cáo trước phiên, nhật ký lệnh thật, sức khoẻ collector, coverage L2). `KIEN_THUC.md` viết lại chi tiết hơn, công thức bằng chữ thường (bỏ LaTeX), có ví dụ số và bài tập có đáp án; `lab/live/study_page.py` dựng thành trang HTML có mục lục, mở trong cửa sổ Edge (phím K). Test `tests/test_study_page.py`.

## 11. Cấu trúc chiến lược ba tầng (chủ dự án chốt 2026-12-07)

Chủ dự án tóm tắt: momentum (+ quan sát bằng mắt) xác định xu hướng; volatility xác định rủi ro của ngày; **phần
chính là setup vào lệnh bằng heatmap / order flow / liquidity.** Ba tầng được nghiên cứu và báo cáo **riêng**; một
kết quả âm ở tầng này không được dùng để kết luận về tầng khác.

**Ghi chú về bài 13:** lớp 1 của bài 13 chỉ test **tầng 1 (Directional Bias) với cách vào lệnh đơn giản** (vào ở
09:30 NY sau đóng nến D1, 1 vị thế mở). Kết quả (không có edge) chỉ nói về bias + cách vào lệnh đơn giản đó, **không**
nói về tầng 2 (setup của chủ dự án). Kết quả và mã bài 13 giữ nguyên.

### Tầng 1 — Directional Bias (momentum nhiều khung, chỉ nến D1 đã đóng)
- Vai trò: dài hạn = xu hướng lớn; trung hạn = xu hướng chính; ngắn hạn = pullback; rất ngắn hạn = timing.
- Output: hướng được phép giao dịch {long, short, không giao dịch/sideways} cho ngày hôm sau. Không tự sinh lệnh.
- "Quan sát bằng mắt" của chủ dự án **không backtest được**; luật momentum là phần thay thế có thể lập trình.

### Tầng 1b — Volatility (rủi ro của ngày)
- Output: chế độ Low / Normal / High theo phân vị lịch sử của **chính tài sản**; dùng cho sizing, lọc ngày bất thường,
  buffer SL. Đánh giá dự báo (QLIKE, DM, calibration) tách riêng với tác dụng trong chiến lược.

### Tầng 2 — Entry Timing (tín hiệu intraday, phần chính)
- Chỉ tìm lệnh **cùng hướng tầng 1**. Cửa sổ tìm cơ hội: London (xem xét, không vào lệnh) và New York; giờ định
  nghĩa theo `Europe/London` / `America/New_York`, chuyển sang `Asia/Ho_Chi_Minh` chỉ để hiển thị.
- Hai setup **nghiên cứu và báo cáo riêng**: **Absorption Rejection** và **Liquidity Breakout**; sau đó mới kết hợp.
- Heatmap chỉ xác định vùng quan sát và hỗ trợ xác nhận; không tự quyết định Entry/SL/TP khi thiếu xác nhận cấu trúc
  và hành vi giá. Không giả lập heatmap từ OHLCV.

### Tầng 3 — Position Management
- SL theo cấu trúc (sau swing / điểm sweep) + buffer theo volatility. TP ở liquidity / vùng limit đối diện có căn cứ,
  R:R ≥ 1.5 sau chi phí. Giữ đến SL hoặc TP, **được giữ qua đêm / nhiều ngày**; hết cửa sổ không đóng lệnh. Không dời
  SL về hòa vốn, không chốt một phần (quản lý khác = thử nghiệm riêng).
- Rủi ro 0.25 / 0.5 / 1 / 1.5 / 2 / 2.5 / 3% mỗi lệnh (2–3% là trần, không phải mặc định); mỗi tài sản tối đa 1–2
  lệnh/ngày, ưu tiên 1. NQ + ES: tính tương quan, không coi hai lệnh là độc lập.
- Tin quan trọng (FOMC/lãi suất, thuế quan, CPI/PCE, NFP/thất nghiệp): **chỉ cấm mở lệnh mới**, không đóng lệnh đang mở.

### Quy tắc đã rõ (chủ dự án đã nêu)
| # | Quy tắc |
|---|---|
| C1 | Bốn horizon momentum với vai trò trên; chỉ dùng nến đã đóng; nghiên cứu cả ROC và momentum chuẩn hóa theo vol |
| C2 | So sánh Cách A (đồng thuận) và Cách B (pullback rồi tiếp diễn); lọc dài hạn: cả bắt buộc và không bắt buộc |
| C3 | Volatility theo phân vị của từng tài sản, không dùng ngưỡng tuyệt đối chung |
| C4 | Hai setup Absorption Rejection và Liquidity Breakout, test riêng, rồi mới kết hợp |
| C5 | Heatmap hỗ trợ, không tự quyết định; không giả lập heatmap từ OHLCV |
| C6 | London: chỉ xem xét; New York: cửa sổ tìm lệnh; giờ theo múi giờ có DST |
| C7 | SL = cấu trúc + buffer; TP = liquidity đối diện có căn cứ; R:R ≥ 1.5 sau chi phí; không kéo TP tùy tiện |
| C8 | Giữ qua đêm đến SL/TP; không dời BE, không chốt một phần theo mặc định |
| C9 | Rủi ro 0.25–3%/lệnh; tối đa 1–2 lệnh/ngày/tài sản, ưu tiên 1; tính tương quan NQ–ES |
| C10 | Lọc tin chỉ cấm mở lệnh mới; tin bất ngờ không lọc được và phải ghi rõ |
| C11 | Không mua dữ liệu / đăng ký dịch vụ trả phí khi chưa được duyệt; holdout theo mục 3 |

### Câu hỏi nghiên cứu (chưa chốt, KHÔNG được tự chọn rồi coi là ý chủ dự án)
| # | Câu hỏi |
|---|---|
| RQ-B1 | Chuẩn hóa momentum bằng gì (σ EWMA, GARCH, ATR) và ngưỡng Strong/Neutral/Weak |
| RQ-B2 | Định nghĩa sideways: ngưỡng momentum chuẩn hóa, range/swing, ADX, chế độ ATR, tổ hợp |
| RQ-B3 | Quy đổi đơn vị thời gian BTC (7 ngày/tuần) với phiên futures |
| RQ-E1 | Khung entry: **M5, M15, H1 — so sánh, không chọn trước** |
| RQ-E2 | Định nghĩa liquidity: PDH/PDL, PWH/PWL, swing H1/H4, equal highs/lows (dung sai), high/low phiên Á và London; tuổi, khoảng cách, điều kiện vô hiệu |
| RQ-E3 | Absorption Rejection: giá trị riêng của từng thành phần và trình tự (volume chủ động, tiến triển giá, limit còn tồn tại, replenish, phân kỳ CVD, rejection, micro structure break) |
| RQ-E4 | Liquidity Breakout: thanh khoản bị **khớp** vs bị **rút**; định nghĩa acceptance, retest, continuation |
| RQ-E5 | Sweep: có là điều kiện bắt buộc hay một biến thể |
| RQ-E6 | Volume Profile (POC, VAH/VAL, HVN/LVN): dùng độc lập; và có nên chuyển sang khi volatility thấp không |
| RQ-E7 | Setup phải nằm trong cửa sổ New York hay cả ngoài cửa sổ; cửa sổ thật so với giờ mở cửa NY theo mùa |
| RQ-E8 | Cửa sổ tránh tin 15 / 30 / 60 phút |
| RQ-P1 | Có được mở thêm lệnh khi lệnh trước còn mở (quy tắc danh mục riêng) |
| RQ-P2 | Giới hạn 1 vs 2 lệnh/ngày/tài sản |
| RQ-P3 | Cách tính buffer SL (bội số ATR / σ, khung nào) |
| RQ-P4 | Chọn TP: vùng liquidity/limit nào hợp lệ, xác suất chạm |
| RQ-P5 | Quy tắc tổng rủi ro khi NQ và ES cùng có lệnh |
| RQ-P6 | Chọn mức rủi ro theo drawdown, chuỗi thua, risk of ruin (không theo CAGR) |
| RQ-P7 | Quản lý khác (BE, chốt một phần) — thử nghiệm riêng, không thay phương pháp chính |

### Giả thuyết và cách đánh giá (khung; chi tiết khai báo trong `research/article14/design.md` trước khi chạy)
- **H-E (chính):** setup tầng 2 có EV NET > 0 khi chỉ vào lệnh cùng hướng tầng 1. Đo cho từng setup × khung entry ×
  tài sản, báo cáo riêng.
- **H-B:** tầng 1 làm tăng EV của setup (so setup có lọc bias vs không lọc, cùng thời gian).
- **H-V:** lọc / sizing theo chế độ volatility làm giảm drawdown hoặc tăng EV.
- Hai bước để hạn chế số lần thử: (1) **event study** GROSS (lợi nhuận sau sự kiện setup, rẻ, như bài 5–6) cho mọi
  biến thể đã khai báo; (2) chỉ những biến thể đạt bước 1 mới được backtest đầy đủ bằng engine (chi phí, SL/TP).
- Tiêu chí "đáng nghiên cứu tiếp": EV NET > 0, Holm p < 0.05 trong họ đã khai báo, dương ở train và validation, còn
  dương khi phí/trượt giá ×2 và thêm độ trễ, đủ số lệnh, không sụp khi đổi nhẹ tham số. Mọi lần chạy ghi vào
  `trials.csv` và được tính vào multiple testing.
- Phần nào thiếu dữ liệu đã xác minh (L2) ghi **UNVERIFIED**, không suy ra kết quả.

### Dữ liệu cần cho từng tầng
Chi tiết nguồn: `research/article14/data_sources.md`. Tóm tắt: tầng 1 (D1) đã có cho BTC; NQ/ES hiện là chỉ số tiền
mặt (proxy). Tầng 2 cần intraday OHLCV + trades có phía chủ động + L2: BTC có OHLCV/trades miễn phí, L2 lịch sử phải
trả phí hoặc tự thu từ nay; NQ/ES tất cả intraday đều cần nguồn ngoài (mục đó liệt kê miễn phí / trả phí).
- Bài 14 bước 1 (2026-12-07, khai báo `research/article14/design.md`, chạy `research/article14/run.py`, T00149–T00166): event study BTC phần **không cần sổ lệnh** của Liquidity Breakout và Absorption Rejection (sweep, close-through, delta taker, acceptance, micro break) × M5/M15/H1, lọc bias bài 13, cửa sổ 09:00–12:00 NY. **Không biến thể nào đạt (Holm p = 1.0 cả 18).** Không lọc bias (123–1 080 sự kiện/test): trung bình 4h −8 → +9 bps, dưới chi phí 12 bps. Bias không làm thay đổi kết quả có thể phát hiện. Không sang bước 2, holdout chưa mở. Dữ liệu mới: `BTCUSDT_flow_5m` (`research/data_quality/data_quality_BTCUSDT_5m.md`). Tổng 166 trial.
  - Tự ghi L2 BTC từ 2026-12-07 (`lab/data/l2_recorder.py`, `lab/live/run_l2_recorder.cmd` → `data/raw/binance_l2/`, ~0.7 GB/ngày, chỉ chạy khi máy bật). Phần limit order (RQ-E3/E4) kiểm tra khi đủ dữ liệu (đề xuất ≥ 3 tháng).
  - Holdout: chủ dự án cho phép dùng (2026-12-07); chỉ dùng một lần cho luật đã chốt, không dùng để thiết kế.
- 2026-12-07, chủ dự án: **không có thẻ / phương thức thanh toán quốc tế** → Databento (bắt buộc thẻ khi đăng ký) và mọi nguồn trả phí nước ngoài KHÔNG dùng được. NQ/ES intraday (OHLCV, trades, L2) = **UNAVAILABLE**; NQ/ES chỉ còn D1 (^NDX/^GSPC, proxy) cho tầng 1. Tầng 2 chỉ nghiên cứu trên BTC (dữ liệu Binance miễn phí + L2 tự ghi).
- **2026-12-07: HOLDOUT ĐÃ MỞ** (lần duy nhất, quyết định chủ dự án, cho luật không đạt ngoài mẫu; giao thức `research/holdout_opening.md`, nhật ký `research/holdout.md`). Bài 13 (T00167–T00178) và bài 14 (T00180–T00197; T00179 = lần chạy lỗi) trên 2025-12-03 → 2026-12-02: **không luật nào đạt**, kết quả cùng hướng với trong mẫu (không có edge). Hai p = 0 (ES A 5 lệnh, M15 AR2 3 sự kiện) là bootstrap suy biến, không có giá trị. Khoảng này không còn là holdout. Tổng 197 trial.
- 2026-12-07: **công cụ live mức 1** (theo yêu cầu chủ dự án): `lab/live/presession.py` (báo cáo trước phiên BTC/NQ/ES: momentum 4 khung, volatility EWMA + phân vị, mức liquidity, giờ phiên VN, máy tính khối lượng; luôn ghi "WAIT", không ra lệnh), `lab/live/journal.py` + `research/journal/` (nhật ký lệnh ghi trước kết quả, chấm điểm R NET; cần ≥ 100 lệnh), `HUONG_DAN.md` (hướng dẫn + checklist), menu `lab/live/trading_menu.cmd` (gọi từ DesktopTrading.cmd). Test `tests/test_presession.py`.
- 2026-12-08: sửa `lab/live/presession.py` sau audit (`research/notes/metric_model_spec.md`): PWH/PWL lấy tuần trước theo ngày phiên hiện tại (trước đây sai mỗi thứ Hai), Asia/London chỉ lấy phiên đã kết thúc, giờ phiên dùng chung `entry.CFG`, futures D1 tải 6 tháng cho ATR(14). 3 test mới; `pytest -q` 219 passed. Còn mở: roll NQ=F/ES=F, nến cuối tuần của vàng, kiểm tra thiếu nến.
- 2026-12-08, **bài 15 + review dữ liệu/mô hình** (`research/asset_data_model_review.md`, code `research/article15/`): so sánh 7 mô hình volatility cho BTC/NQ/ES/GOLD (thiết kế khai báo trước). Theo luật đã khai báo: BTC giữ EWMA 0.94 (HAR-RV tốt nhất nhưng không ý nghĩa, Holm p = 1), GOLD giữ EWMA 0.94 (GARCH-t Holm p = 0.088), **NQ/ES chuyển GJR-GARCH(1,1)** (Holm p 2e-6 / 1e-4 trên validation 2010–2025, tốt hơn cả trên năm test — năm này là holdout ĐÃ MỞ). Trial T00198–T00225. Dashboard: `lab/live/checks.py` (V1–V11, fail-closed theo từng khối), NQ/ES giá/ATR/mức theo MỘT hợp đồng micro (MNQ/MES, roll theo volume 15m của phiên đã đóng), vàng σ theo phiên (cuối tuần cộng vào thứ Hai, phương pháp C). `pytest -q` 241 passed. Lịch nghỉ/rút ngắn phiên CME: NOT_VALIDATED (không truy cập được cmegroup.com).
- 2026-12-08 (tiếp), **hoàn thiện review dữ liệu/mô hình** (`research/asset_data_model_review.md` mục K–R): lịch CME 2026–2027 đọc trực tiếp từ cmegroup.com (`lab/data/cme_calendar.py`, raw `data/raw/cme/`): ngày giao dịch cuối MNQ/MES theo lịch sản phẩm CME (M27 = 17/06/2027, không phải thứ Sáu thứ ba), giờ nghỉ/rút ngắn đưa vào `checks.cme_open`; mục sau 2026-12-22 là PROVISIONAL. ^NDX 2001–2005: Yahoo khớp lịch sử chính thức Nasdaq, FRED sai (ghi High/Low thay Close); sensitivity A/B/C không đổi lựa chọn GJR (trial `a15_ndx_sensitivity`). Dashboard NQ/ES dùng đúng bộ ước lượng GJR của bài 15 (refit tháng, cửa sổ mở rộng từ 1999; khớp nghiên cứu 753/753 ngày). Sửa 2 lỗi dashboard buổi tối (dòng daily live của Yahoo bị coi là nến đã đóng; PDH từ nến thiếu giá). Đuôi 1%/0.1%: mọi mô hình dự báo thấp (cảnh báo hiện trên dashboard). Latency Yahoo: probe mới `research/article15/candle_latency.py`, mẫu còn ngắn → NOT_VALIDATED. Trạng thái tổng: PARTIAL.
- 2026-12-08 (đóng đợt audit), **độ tin cậy dữ liệu + benchmark volatility v3** (`research/asset_data_model_review.md` mục A.0–A.1, B.1, C.5, G.v3): estimator GARCH grid+pattern-v2 dùng thống nhất; thêm GJR-t và EGARCH-N (trial T00287–T00294). BTC/GOLD giữ EWMA 0.94 (NO CLEAR WINNER; GOLD vẫn NOT_VALIDATED cho XAUUSDT vì chọn trên GLD). NQ/ES: luật khai báo chọn EGARCH-N nhưng so trực tiếp với GJR-N không khác biệt (p 0.78 / 0.81) → chủ dự án quyết định giữ GJR-N, EGARCH-N là challenger (`research/article15/model_decision.json`). Đối chiếu nguồn: Binance REST = kho data.binance.vision (BTC, XAUUSDT), Bybit/OKX lệch trung vị < 1 bp; Yahoo MNQ/MES nến ngày ≠ nến 15m cùng hợp đồng (DISAGREEMENT, không có nguồn CME miễn phí → NOT_VALIDATED). Dashboard thêm kiểm tra PDH/PDL so với 15m và dòng "Model comparison". Latency Yahoo: mới có giờ đêm CME → NOT_VALIDATED. `pytest -q` 298 passed. Trạng thái tổng: PARTIAL.
