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
- **KHÔNG làm** (cho đến khi được yêu cầu): HFT, order book/heatmap, options, ML, web dashboard. Không thêm công nghệ/mô hình chỉ để dự án phức tạp hơn.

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
- [x] Nguồn QQQ: Yahoo, đủ từ 1999-03-10; có giá thật, giá điều chỉnh split và giá điều chỉnh split + cổ tức (xem mục 3). Giới hạn: chưa có nhà cung cấp giá QQQ thứ hai độc lập. Đối chiếu bằng ^NDX: lịch giao dịch khớp 100%, lợi nhuận ngày lệch trung vị 0.03% từ 2010; 145 ngày lệch > 1%, phần lớn ở 1999–2003, ghi trong `research/data_quality.md`, không sửa.
- [x] Lịch ngày lễ sàn Mỹ: tự viết danh sách NYSE 2026–2027 trong `lab/data/us_calendar.py` (đối chiếu nyse.com 2026-12-03), không thêm thư viện. Hết 2027 phải bổ sung.
- [x] Biểu phí: tiêu chuẩn, taker 0.05% / maker 0.02% (chủ dự án 2026-12-04).
- [x] Maintenance margin rate tier 1 của BTCUSDT: dùng 0.4% (bảng công khai Binance, chủ dự án duyệt 2026-12-04), vẫn chưa đối chiếu trên tài khoản.
- [x] Mặc định Module 4 (chủ dự án duyệt 2026-12-04): `liq_buffer` = 1 × ATR(14) M15; ký quỹ = 5 × tiền rủi ro; đòn bẩy tối đa 125x; trượt giá vào 0.01%, trượt giá stop = max(0.02%, 0.1 × ATR); funding thiếu mark price → giá mở nến mark M15 tại giờ funding; nến thiếu mark → kích hoạt stop/thanh lý theo last price (đếm trong `mark_missing_bars`).
- [x] `stop_trigger` = `mark` — khớp cách chủ dự án đặt stop khi trade thật (xác nhận 2026-12-03, nhắc lại 2026-12-04).
- [x] Giờ phiên cho setup ICT = killzone kiểu ICT theo giờ New York (Asia 20:00–00:00, London 02:00–05:00, NY 07:00–10:00), chi tiết ở `research/ICT_RULES.md` (xác nhận 2026-12-04).

## 10. Trạng thái
- [x] Module 1 — xong 2026-12-03. BTCUSDT last + mark (1h, 4h, 1d) và funding 2021-01 → 2026-12, QQQUSDT 1h + `us_session`, QQQ ETF 1999-03 → 2026-12, `research/data_quality.md`, `research/holdout.md` (mốc 2025-12-03), 50 test pass (gồm test data contract trên file Parquet thật).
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
- [x] Module 6 — xong 2026-12-04 (3 bài). Bài 1: lọc xu hướng D1+H4 vs không lọc (`research/article1_design.md` khai báo trước, `research/article1.py` → `research/article1_report.md`, tái lập được: 4 trial mới T00065–T00068 tính lại khớp từng lệnh).
  - Kết quả: **không có bằng chứng bộ lọc xu hướng giúp tăng EV ngoài mẫu** (Holm p ≥ 0.65 cả 4 so sánh). Ở lớp 0, bản không lọc có R NET +0.08 → +0.11 nhưng không có ý nghĩa (t ≈ 1.4, CI chứa 0, năm 2025 ≈ 0) → giả thuyết mới, cần dữ liệu mới để kiểm.
- Bài 2 xong 2026-12-04: SL rộng (xa hơn giữa swing chưa quét và mép xa của vùng) + bỏ lọc xu hướng (`research/article2_design.md`, `research/article2.py` → `research/article2_report.md`, trial T00069–T00072, tái lập khớp).
  - Kết quả: **không cấu hình nào có EV ngoài mẫu dương có ý nghĩa** (Holm p ≥ 0.66). Lớp 0: R NET ngoài mẫu +0.08 → +0.11 nhưng CI chứa 0; SL rộng chỉ giảm chi phí ~0.01R ở lớp 0 (SL swing thường đã nằm ngoài vùng), ~0.05R ở lớp 4; không tốt hơn SL swing có ý nghĩa.
  - Độ mạnh kiểm định: độ lệch chuẩn R ≈ 2.0 → cần ~1600 lệnh để phát hiện EV 0.1R ở t = 2; dữ liệu ngoài holdout chỉ có ~300–400 lệnh ngoài mẫu.
- Bài 3 xong 2026-12-04: chốt cứng ứng viên tốt nhất BTC (lớp 0, không lọc xu hướng, SL rộng, TP cố định 2R ròng = T00070) rồi chạy trên ETHUSDT + SOLUSDT chưa từng xem (`research/article3_design.md` khai báo trước, `research/article3.py` → `research/article3_report.md`, trial T00073–T00074, tái lập khớp). Dữ liệu ETH/SOL 2021-01 → 2025-12-02 (tải 2026-12-04, báo cáo `research/data_quality_ETHUSDT.md`, `..._SOLUSDT.md`; holdout cắt chung mốc 2025-12-03).
  - Kết quả: **2,335 lệnh, R NET trung bình −0.005 (CI 95% −0.07 → +0.05), p = 0.59 → ứng viên BỊ LOẠI** theo luật khai báo trước. ETH ≈ 0, SOL hơi âm. Kết quả dương nhỏ trên BTC (+0.08R, t 1.44) không lặp lại → nhiều khả năng do ngẫu nhiên / chọn sau nhiều lần thử.
  - Tổng trial: 74. Module 6 đủ 3 bài. Holdout BTC **chưa mở** (không có ứng viên đủ điều kiện).
  - `lab/signals/`: `mtf.align_closed` (hàm DUY NHẤT ghép khung lớn, chỉ nến đã đóng), `structure` (ATR, swing fractal, xu hướng HH/HL, 3 định nghĩa regime: MA, momentum, structure), `fvg` (FVG/IFVG có vòng đời), `liquidity` (đỉnh/đáy ngày trước, swing D1, phiên killzone, đánh dấu bị quét, tín hiệu sweep), `ict` (setup theo `research/ICT_RULES.md`, lớp 0/1/3/4 qua config).
  - `tests/test_signals.py`: 24 test trên dữ liệu tự tạo, gồm test nến khung lớn chưa đóng (Tầng A #6) và test không look-ahead cho toàn bộ setup (cắt dữ liệu giữa chừng → setup trước điểm cắt không đổi). Test này đã bắt một lỗi thật (so thời gian micro giây với nano giây → TP dùng mức giá tương lai), đã sửa. Toàn bộ: 99 test pass.
  - Số setup ngoài holdout (2021-01 → 2025-12, TP "first"): lớp 0: 623, lớp 1: 946, lớp 2: 404, lớp 3: 408, lớp 4: 109 (sau khi sửa SL = swing chưa bị quét) (lớp 2–4 cộng dồn premium/discount). Chỉ đếm, chưa tính lãi lỗ.
  - `python -m research.ict_setups` → `research/ict_setups.csv` để chủ dự án đối chiếu với nhật ký thật.
  - Chi tiết thực thi Claude Code tự chọn: `research/ICT_RULES.md` mục 10 (`[~]`, chờ duyệt). Lớp 2 premium/discount đã code (2026-12-04); tín hiệu funding đã bỏ.
