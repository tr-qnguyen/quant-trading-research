# Trading System Build Audit — Liquidity + Heatmap + Order Flow (2026-12-14)

Phạm vi: BTCUSDT USD-M (Binance). ATAS dùng để xem Heatmap/Footprint; hệ thống này lo **dữ liệu đúng, mức giá, kế
hoạch lệnh, rủi ro, nhật ký**. Không tạo tín hiệu BUY/SELL, không đặt lệnh, không có API execution.

Nhãn: COMPLETE (chạy thật + test + bằng chứng) · PARTIAL · PROTOTYPE · MISSING · BLOCKED.
Bằng chứng đo trong phiên này ghi rõ "(đo 2026-12-14)".

## 0. Việc đã sửa trong phiên này (chủ dự án giao toàn quyền, không commit)

| # | Lỗi | Sửa | Tái lập trial cũ | Test |
|---|---|---|---|---|
| 1 | `lab/backtest/stops.py`: stop khớp đúng giá stop, không trượt giá (vi phạm SPEC §4) | Mặc định `STOP_SLIP` = max(0.02 % × giá, 0.1 × biên độ nến), áp cho cả gap ở open; trượt giá tính vào chi phí, không vào GROSS | `research/article12/run.py`, `research/h1r/engine_fix_impact.py` truyền `stop_slip=stops.NO_SLIP` → T00098–T00100, T00298 giữ nguyên quy ước cũ | `tests/test_stops.py` (2 test mới), xfail cũ trong `tests/test_backtest_review_20261209.py` giờ pass |
| 2 | `har_forecast` floor = 1 % trung bình RV **toàn mẫu** (look-ahead) | Floor = 1 % trung bình RV trước ngày fit lại | Dự báo HAR cũ và mới **trùng khớp tuyệt đối** trên BTC, ETH, SOL (max diff 0.0) | xfail cũ trong `tests/test_vol_review_20261209.py` giờ pass |
| 3 | `lab/live/daily.py` vẫn sinh LONG/SHORT + khối lượng từ luật bài 12 (không có edge) | `python -m lab.live.daily` chỉ in lý do RETIRED rồi thoát; `decide()` giữ cho test tái lập | Không đổi | `tests/test_live.py::test_retired_daily_signals_do_not_run` |
| 4 | Pre-session hiển thị "Article 13 bias" LONG/SHORT (luật bị bác bỏ) và checklist "cùng hướng bias" | Bias hiển thị `DISABLED (rejected rule)`; hướng momentum đổi thành UP/DOWN/FLAT (chuyển động đã qua, không phải lệnh); checklist: "hướng là kế hoạch của tôi" | Bias vẫn tính để test nghiên cứu chạy | `tests/test_presession.py::test_rejected_article13_bias_is_never_rendered_as_long_or_short` |

Toàn bộ test sau khi sửa: `.venv\Scripts\python.exe -m pytest -q` → **494 passed, 0 failed, 0 xfailed** (304 s).

Không sửa: dữ liệu gốc, `trials.csv`, mốc holdout, cấu hình hệ thống (đồng hồ Windows — xem §3).
Đính chính audit trước: model σ của QQQ và GOLD trên Pre-session **đã** hiện "NOT VALIDATED" (`model_evidence`,
`presession.py:172-205`) và GOLD có ghi chú "XAUUSDT perp, a separate instrument" (`presession.py:869`); không phải lỗi
hiển thị sai, chỉ là model chưa được kiểm định.

## 1. Kiến trúc hiện có

```
Binance Vision / REST ──► lab/data/binance.py, download.py ──► data/raw (bất biến) ──► data/processed (Parquet)
                                                                     │                   (dừng ở 2026-12-03)
Binance WS depth@100ms ─► lab/data/l2_recorder.py ─► data/raw/binance_l2/BTCUSDT/<ngày>/<giờ>.jsonl.gz + snapshots/
                                                     (KHÔNG có bước dựng lại sổ lệnh)
Binance Vision aggTrades (lịch sử) ─► lab/data/aggtrades.py (footprint, imbalance) ─► data/processed/aggflow (raw đã xoá)
REST klines (live) ─► lab/live/checks.py (đóng nến, trùng, NaN, OHLC, stale) ─► lab/live/presession.py
     ├─ levels(): PDH/PDL, PWH/PWL, phiên, swing — mỗi dòng có trạng thái VALID/INSUFFICIENT/WARNING
     ├─ sigma_path()/vol_panel(): EWMA94 + tail warning + model evidence
     ├─ momentum_panel(): mô tả, không phải tín hiệu
     ├─ mc_charts: dải Monte Carlo (research/phase3/output/dashboard_status.json)
     └─ CALCULATOR (JavaScript trong HTML), CHECKLIST
research/journal/trade_journal.csv ◄── lab/live/journal.py (chấm điểm net R, t-test, ≥ 100 lệnh)
lab/live/trading_menu.cmd: 1 Pre-session · 2 Journal · 3 Score · 4 Guide · 5 L2 status
```

## 2. Build completion matrix

| # | Module | Trạng thái | Bằng chứng | Thiếu gì |
|---|---|---|---|---|
| 1 | Market data infrastructure | **PARTIAL** | Lịch sử BTC last/mark 15m–1d + funding: 0 trùng, 0 thiếu (mark thiếu 1 nến), funding 8h, UTC (đo 2026-12-14). Live: `checks.py` (14 test) | Processed dừng 2026-12-03; không có luồng trades live; **đồng hồ máy chậm 16.5 s** (§3); tick/step/minNotional không được đọc ở đâu |
| 2 | L2 recorder + order book reconstruction | Recorder **PROTOTYPE**; reconstruction **MISSING** | `l2_recorder.py` + `tests/test_l2_recorder.py`; snapshot REST mỗi giờ và mỗi lần kết nối | Độ phủ **9.7 %** số phút; 20 gzip member hỏng; không có code áp diff vào snapshot (`lastUpdateId`, `U/u/pu`); trades không được ghi |
| 3 | Market context + liquidity levels | **PARTIAL** (gần đủ) | `presession.levels()`; `lab/signals/liquidity.py`, `entry.liquidity_pool` (equal highs/lows, tuần); ~50 test (presession, roll, checks, cme) | Mức lấy từ nến, không từ sổ lệnh; chưa kiểm bằng mắt; chưa xuất ra để vẽ lên ATAS |
| 4 | Heatmap analysis | **MISSING** / BLOCKED bởi #2 | Không có code | Ma trận thời gian × mức giá của khối lượng chờ; pulling/stacking |
| 5 | Order flow (bid/ask, delta, CVD, footprint, absorption) | **PROTOTYPE (offline)** | `lab/signals/orderflow.py` (delta/CVD từ taker volume của nến), `aggtrades.footprint()` (lịch sử); 18 test dự đoán, 0 có ý nghĩa | Không có live; absorption/replenishment cần sổ lệnh + trades đồng bộ; aggTrades thô đã xoá |
| 6 | Trade setup / decision engine | **MISSING (cố ý)** | Không setup nào được xác nhận; tín hiệu cũ đã tắt (§0) | Chỉ được có sau khi một setup qua kiểm định forward |
| 7 | Risk management | **PARTIAL** | σ EWMA94 (PARTIAL: z² 1.15), FHS (chỉ trong nghiên cứu), MC dải giá, công thức thanh lý isolated trong `engine.py:145` | Calculator không làm tròn theo step, không chặn dưới minNotional, không kiểm thanh lý, không tính funding; giới hạn lỗ ngày/tuần chỉ là chữ trong checklist |
| 8 | Trade planning | **MISSING** | Chỉ có checklist + calculator JS | Đối tượng kế hoạch có đủ trường (§9) |
| 9 | Trading journal | **PARTIAL** | `journal.py` (score, t-test, ngưỡng 100 lệnh); CSV 0 dòng | Thiếu: invalidation, chi phí ước tính, R:R, trạng thái dữ liệu, timestamp UTC, nguồn, liên kết với plan |
| 10 | Paper trading | **MISSING** | `daily.py` đã RETIRED; bài 16 forward là thí nghiệm rủi ro, dừng ở 5 ngày | Ghi "khớp giấy" từ plan theo giá thật |
| 11 | Live execution | **MISSING (cố ý)** | Không có code `ccxt`/`create_order` | Giữ như vậy |
| 12 | Monitoring + reporting | **PARTIAL** | Trạng thái STALE/INSUFFICIENT trên Pre-session; `l2_recorder --status` | Không có cảnh báo; không kiểm đồng hồ; không có báo cáo độ phủ L2 hằng ngày; Pre-session chạy lần cuối 2026-12-10 |

**Không module nào đạt COMPLETE.** Gần nhất: #3 (levels) và phần lịch sử của #1.

## 3. Data quality assessment

| Hạng mục | Kết quả | Trạng thái |
|---|---|---|
| Nguồn | Binance Vision (lịch sử), REST fapi (live), WS `depth@100ms` (L2), Yahoo (NQ/ES/QQQ, đã lưu trữ) | — |
| Timestamp lịch sử | UTC, tăng dần, không trùng | VERIFIED |
| **Đồng hồ máy** | `local − Binance serverTime = −16 515 ms` (đo 2026-12-14); dịch vụ Windows Time **không chạy** (`w32tm` lỗi 0x80070426). Trong file L2: `local_receive − E` trung vị −5 052 ms, p1 −15 716 ms | **FAILED** |
| L2 độ phủ | 36 file giờ, 563 482 message, 2026-12-07 08:52 → 2026-12-14 09:02 UTC; **979 / 10 089 phút có dữ liệu (9.7 %)**; theo ngày: 171, 241, 144, 241, 83, 34, 33, 32 phút | **FAILED** (không dùng được cho nghiên cứu) |
| L2 sequence | 22 lần đứt `pu ≠ u` trước (mỗi lần kết nối lại), 0 trùng / 0 lùi | Đúng thiết kế, nhưng mỗi đoạn phải dựng lại từ snapshot |
| L2 file | **20 gzip member hỏng** (máy tắt/ngủ khi đang ghi); `gzip.open` chuẩn dừng ở chỗ hỏng; đọc từng member thì lấy lại được hết | FAILED cho trình đọc chuẩn |
| Trades đồng bộ với L2 | Không ghi trades live; định dùng aggTrades Vision sau (trễ 1 ngày) và nối theo thời gian **sàn** | MISSING |
| Tick / lot (exchangeInfo 2026-12-09) | BTCUSDT tick 0.10, step 0.001, minQty 0.001, minNotional 50 USDT | Có file raw, **không code nào dùng** |
| MMR | SPEC dùng 0.4 % tier 1; `maintMarginPercent` trong exchangeInfo = 2.5 (trường chung, không phải bậc) — bậc thật cần endpoint có key | UNVERIFIED |
| Stale detection | Pre-session: `checks.freshness`, STALE_MIN 30 phút, nến chưa đóng bị loại; số không hiện khi INSUFFICIENT | VERIFIED (test) — nhưng tính theo đồng hồ máy lệch 16 s |
| Báo cáo chất lượng | Có cho nến (`research/data_quality/`); **không có cho L2** | PARTIAL |

**Đủ điều kiện:** nến/funding BTC lịch sử; levels Pre-session khi trạng thái VALID.
**Chỉ tham khảo:** L2 đã ghi (9.7 %), footprint lịch sử, NQ/ES/QQQ proxy.
**Không dùng:** L2 cho heatmap/absorption cho đến khi #2 đạt tiêu chí §9.

## 4. Module còn thiếu

1. Dựng lại sổ lệnh từ snapshot + diff (theo quy tắc "local order book" của Binance USD-M).
2. Ghi trades live (`aggTrade` WS) cùng recorder, cùng thời gian sàn.
3. Báo cáo chất lượng L2 hằng ngày (độ phủ, sequence, độ lệch đồng hồ, file hỏng).
4. Heatmap (resting liquidity theo mức giá × thời gian), pulling/stacking, absorption/replenishment — chỉ sau 1–3.
5. Trade plan (đối tượng + kiểm tra + file append-only).
6. Paper fill (ghi giá khớp giả định từ dữ liệu thật cho mỗi plan).
7. Monitoring: kiểm đồng hồ, recorder sống, dữ liệu cũ.

## 5. Dependency map

```
đồng hồ (NTP) ─┬─► L2 recorder (thời gian sàn E/T) ─► L2 quality report ─► book reconstruction ─┬─► heatmap
               │                                    trades recorder ─────────────────────────────┘   └─► absorption /
               │                                                                                       pulling / stacking
               └─► live klines + checks ─► levels (presession) ─┐
exchangeInfo (tick, step, minNotional) ─────────────────────────┼─► trade plan ─► journal v2 ─► paper fill ─► score
σ EWMA94 + MC (risk) ─────────────────────────────────────────────┘
```
Trade plan **không** phụ thuộc vào L2: làm được ngay. Heatmap/absorption phụ thuộc toàn bộ chuỗi L2.

## 6. Technical debt

- `presession.py` 1 003 dòng: dữ liệu, kiểm tra, mô hình, HTML và calculator JS chung một file; calculator không có test Python.
- Ba nơi chọn model σ: `phase3/output/BTC/results.json`, `article15/model_decision.json`, `presession.DASH_MODEL`.
- Hai cách khớp stop đã thống nhất về mặt quy tắc (§0), nhưng `engine.py` dùng ATR còn `stops.py` dùng biên độ nến.
- Recorder dùng thời gian máy để chia file theo giờ và đo khoảng trống; ghi gzip kiểu nối thêm nên dễ hỏng khi máy tắt.
- Recorder chỉ chạy khi máy bật và không ngủ → độ phủ phụ thuộc thói quen dùng laptop.
- `test_live.py` mất ~310 s (fit GARCH toàn lịch sử SPX).
- Khoảng 1 tuần code chưa commit (bài 12–16, phase 3, `lab/live`, 31 file test).
- 22+ file báo cáo .md ở `research/`, nhiều file "FINAL" đã lỗi thời.

## 7. Kiến trúc đề xuất (tối thiểu, dùng lại code có sẵn)

- **ATAS = màn hình quan sát** heatmap/footprint (nếu kết nối được Binance Futures — chưa xác minh). Không xây lại giao diện.
- **Python = kiểm chứng + kế hoạch + nhật ký:**
  - `lab/data/l2_recorder.py` (sửa): thêm stream `aggTrade` (cùng kết nối combined stream), đặt tên file theo **thời gian sàn E**, mỗi lần kết nối một file mới (không nối gzip vào file có thể đã hỏng).
  - `lab/data/l2_book.py` (mới): `read_messages(path)` chịu lỗi gzip; `rebuild(snapshot, diffs)` → các đoạn sổ lệnh hợp lệ (mỗi đoạn bắt đầu bằng snapshot, kết thúc ở lần đứt sequence); `book_at(t)`; kiểm tra sổ không bị cắt chéo (bid < ask).
  - `lab/data/l2_quality.py` (mới): báo cáo ngày → `research/data_quality/l2_BTCUSDT_<ngày>.md`.
  - `lab/signals/heatmap.py` (sau): ma trận khối lượng chờ theo bucket tick; thay đổi khối lượng chờ tách phần do khớp (trades) và phần do huỷ/thêm (pulling/stacking).
  - `lab/live/plan.py` (mới): tạo, kiểm tra, ghi kế hoạch lệnh; dùng `exchangeInfo`, σ, `checks`, công thức thanh lý của `engine.py`.
  - `lab/live/journal.py` (sửa): schema v2 gắn `plan_id`.
- **Không có** decision engine và execution cho đến khi một setup qua kiểm định forward.

## 8. Implementation roadmap

| Giai đoạn | Việc | File | Phụ thuộc |
|---|---|---|---|
| A (ngay) | Đồng bộ đồng hồ (chủ dự án, quyền admin) + kiểm đồng hồ trong code | Windows Time; `lab/live/checks.py` | — |
| A | Báo cáo chất lượng L2 + recorder bền hơn + ghi trades | `l2_recorder.py`, `l2_quality.py` | đồng hồ |
| A | Trade plan + journal v2 | `lab/live/plan.py`, `journal.py` | exchangeInfo |
| B | Dựng lại sổ lệnh | `lab/data/l2_book.py` | L2 ≥ 95 % phút, 7 ngày liền |
| B | Paper fill cho plan | `lab/live/plan.py` | plan, trades |
| C | Heatmap, pulling/stacking, absorption (chỉ đo, không tín hiệu) | `lab/signals/heatmap.py` | book + trades |
| C | Khai báo trước 1 giả thuyết liquidity/order flow, chấm forward | `research/article17/` | C |
| D (hoãn) | Decision engine, execution | — | giả thuyết đạt |

## 9. Acceptance criteria

| Module | Điều kiện hoàn thành (kiểm chứng được) | Test cần có |
|---|---|---|
| Đồng hồ | `|local − serverTime|` < 500 ms; plan/report từ chối (trạng thái CLOCK) khi > 1 s | test với offset giả lập |
| L2 recorder | ≥ 95 % phút có dữ liệu trong 7 ngày liên tiếp; mọi file đọc được bằng `gzip.open`; file chia theo thời gian sàn; trades được ghi | file theo E; kết nối lại tạo file mới; trades và depth cùng tiến trình |
| L2 quality | Báo cáo mỗi ngày: phút phủ, số đoạn, đứt sequence, độ lệch đồng hồ p50/p99, member hỏng | dữ liệu tổng hợp có gap/đứt/member hỏng → số đếm đúng |
| Book reconstruction | Tại mỗi snapshot giờ: best bid/ask và 20 mức đầu khớp snapshot REST (sai khác 0); đoạn bị đứt → INVALID, không nội suy | áp diff tay 5–10 bước; diff `u < lastUpdateId` bị bỏ; `pu` sai → đoạn mới; giá làm tròn theo tick 0.10; sổ chéo bị phát hiện |
| Heatmap / absorption | Chỉ tính trên đoạn VALID; mỗi giá trị kèm trạng thái; định nghĩa toán khai báo trước | dữ liệu tổng hợp: lệnh chờ bị khớp vs bị huỷ được tách đúng |
| Trade plan | Có đủ: instrument, direction (người nhập), setup, entry zone, invalidation, SL, TP, size, chi phí ước tính, R:R sau phí, trạng thái dữ liệu, timestamp UTC + nguồn; size làm tròn xuống theo step 0.001; dưới minNotional/minQty → REJECT; thanh lý không xa hơn SL ≥ 1 ATR → REJECT; dữ liệu STALE/INSUFFICIENT → REJECT; không bao giờ tự điền direction | mỗi luật REJECT một test; ví dụ tính tay size/chi phí/R:R |
| Journal v2 | Mỗi lệnh có `plan_id`; ghi trước khi biết kết quả; điểm số giữ ngưỡng 100 lệnh | schema cũ vẫn đọc được; hàng thiếu plan_id bị báo |
| Paper fill | Giá khớp giấy = giá trade thật đầu tiên chạm vùng entry (+ trượt giá), SL theo mark; không có trade → NO FILL | ví dụ tay |
| Monitoring | Một lệnh in: đồng hồ, recorder sống, độ phủ hôm qua, ngày dữ liệu mới nhất | trạng thái từng phần |

## 10. Ba nhiệm vụ nên triển khai đầu tiên

1. **Sửa nền dữ liệu L2 và đồng hồ** (mỗi ngày trễ là mất dữ liệu forward không lấy lại được).
   - Chủ dự án: bật Windows Time (`sc config w32time start= auto`, `net start w32time`, `w32tm /resync`, quyền admin); cấu hình máy không ngủ khi recorder chạy, hoặc chạy recorder trên máy luôn bật.
   - Code: `lab/data/l2_recorder.py` (file theo thời gian sàn, file mới mỗi kết nối, thêm `aggTrade`), `lab/data/l2_quality.py` mới.
   - Xong khi: báo cáo L2 hằng ngày tồn tại; 7 ngày liên tiếp ≥ 95 % phút; |lệch đồng hồ| < 500 ms.
   - Test: `tests/test_l2_recorder.py` (tên file theo E, file mới sau kết nối lại), `tests/test_l2_quality.py` (đếm gap, đứt sequence, member hỏng trên dữ liệu tổng hợp).
2. **Trade plan + journal v2** (dùng được ngay, không cần L2).
   - Code: `lab/live/plan.py` mới (dùng `lab/live/checks.py`, `presession.sigma_path`, công thức thanh lý `engine.py:145`, `data/raw/.../fapi_v1_exchangeInfo.json`), sửa `lab/live/journal.py`, mục 2 của `trading_menu.cmd`.
   - Xong khi: tạo được plan đủ 13 trường §9 cho BTCUSDT, ghi append-only vào `research/journal/plans.csv`, journal tham chiếu `plan_id`, mọi luật REJECT hoạt động.
   - Test: `tests/test_plan.py` (làm tròn step, minNotional, thanh lý, chi phí + funding ước tính, R:R sau phí, dữ liệu STALE → REJECT, không có direction mặc định).
3. **Dựng lại sổ lệnh** (`lab/data/l2_book.py`) — bắt đầu khi nhiệm vụ 1 đã cho ≥ 7 ngày dữ liệu sạch.
   - Xong khi: tại mọi snapshot giờ, sổ dựng lại khớp REST snapshot ở 20 mức đầu; đoạn đứt được đánh INVALID.
   - Test: `tests/test_l2_book.py` (chuỗi diff tay, bỏ diff cũ, đứt `pu`, tick, sổ chéo, đọc file gzip có member hỏng).
