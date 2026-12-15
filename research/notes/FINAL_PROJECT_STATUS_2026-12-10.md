# FINAL PROJECT STATUS — Quant trading (audit 2026-12-10, khoảng 15:45 UTC)

- **Phạm vi:** BTCUSDT, QQQUSDT, XAUUSD. NQ/ES vẫn lưu trữ, không khôi phục.
- **Cách làm:** audit chỉ đọc. Không sửa code, không chạy trial mới, không commit.
- **Ngoại lệ:** một lần chạy `pytest` đầy đủ, kết quả ở §7.

## 1. Executive summary

- Project **đã xong phần nghiên cứu rủi ro cho BTC**: volatility, khoảng xác suất, Monte Carlo đường giá. Phần này ở
  mức PARTIAL, vì chưa có dữ liệu ngoài mẫu sạch.
- Project **không có mô hình dự báo hướng nào đạt kiểm định** trên cả 3 tài sản. Momentum chỉ dùng để mô tả trạng thái.
- **QQQUSDT** quá ngắn: 245 ngày.
- **XAUUSD** dữ liệu đã đủ (BID và ASK 263/263 tháng), nhưng **cổng G1–G7 FAIL ở G5 và G6**, và trial chưa được chủ
  dự án duyệt.
- Có **3 điểm không nhất quán** giữa trang Pre-session và kết quả phase 3 (§6). Chưa nên coi dashboard là nguồn số liệu
  đã kiểm chứng trước khi sửa.
- **Chưa có hệ thống ghi dự báo forward (shadow log) cho phase 3.** `research/live/signals.csv` chỉ có 3 dòng NQ/ES cũ.
  Nhật ký lệnh `research/journal/trade_journal.csv` có 0 lệnh. Đây là nút thắt lớn nhất cho Level B và C.

## 2. Trạng thái tổng thể

| hạng mục | trạng thái | bằng chứng |
|---|---|---|
| Dữ liệu BTC | DONE | audit 2026-12-09; `research/phase3/REPORT_BTCUSDT.md` §1 |
| Dữ liệu QQQUSDT | PARTIAL | 245 dòng ngày, funding 763 sự kiện thật; phí cá nhân chưa xác minh (`output/QQQ/qqq_checks.json`) |
| Dữ liệu XAUUSD | BLOCKED | BID 263/263 và ASK 263/263 (inventory đọc lúc 15:44 UTC, không còn tiến trình tải); gate FAIL G5 1.76 % > 1 %, G6 corr 0.900 < 0.95 (`output/XAU/gate.json`) |
| Momentum (dự báo hướng) | DONE, kết luận **NOT VALIDATED** | T00336 (BTC, 24 ô, Holm 1.0), T00338 (QQQ) |
| Volatility BTC | PARTIAL | T00326: EWMA94 thắng RW30 (Holm 0.007 / 0.032); FHS VaR 1 % vượt 0.79 % |
| Volatility QQQ | PARTIAL (EXPLORATORY) | T00332: RW30 chọn, EWMA không tốt hơn |
| Momentum × Vol | DONE, kết luận **không cải thiện** | T00337, T00339 |
| Monte Carlo đường giá BTC | PARTIAL | T00329: FHS hiệu chỉnh tốt 1–5 ngày; ở 10–20 ngày phủ thiếu |
| Monte Carlo lệnh | DONE trên T00101–T00104, kết luận STRATEGY_NOT_VALIDATED | T00330, `output/BTC/mcb.json` |
| Ghi dự báo forward và chấm điểm (shadow) | **NOT DONE** | không có file log dự báo phase 3 |
| Nhật ký lệnh thật hoặc giấy | NOT DONE (0 lệnh) | `research/journal/trade_journal.csv` |
| Pre-session report | PARTIAL | 16 test `tests/test_presession.py`; 3 điểm lệch (§6) |
| Biểu đồ Monte Carlo trên Pre-session | PARTIAL | có test (`tests/test_phase3.py::test_mc_charts...`); **chưa kiểm tra bằng mắt** |
| Kỳ hạn 5 ngày và xác suất ±k % | NOT DONE (kiểm định) | mới thêm, chưa có trial riêng |

## 3. Bảng theo tài sản

| mục | BTCUSDT | QQQUSDT | XAUUSD |
|---|---|---|---|
| 1. Data quality | DONE | PARTIAL: ngắn, phí chưa xác minh | BLOCKED: gate G5, G6 |
| 2. Momentum | Đã kiểm OOS, **không có edge**; dùng mô tả xu hướng được, nhưng không chứng minh dự báo | EXPLORATORY; MDE IC 0.36 sau Holm | NOT DONE (chờ gate và duyệt) |
| 3. Volatility | EWMA94 (HAR-RV tốt nhất nhưng chưa có ý nghĩa, p 0.05–0.07); calibration, tail, FHS đã kiểm | RW30; mean z² 1.37 (σ thấp khoảng 15 %); GJR/HAR BLOCKED | NOT DONE |
| 4. Momentum + Vol | đã kiểm, không cải thiện | 4 kiểm định EXPLORATORY, không cải thiện; bảng trạng thái BLOCKED | NOT DONE |
| 5. Monte Carlo | đường giá: PARTIAL (1–5 ngày); lệnh: STRATEGY_NOT_VALIDATED | đường giá BLOCKED (< 250 residual); lệnh: không có record | NOT DONE |
| 6. Risk mgmt | P(DD) theo % rủi ro mỗi lệnh có (MCB); calculator có BTC; stop theo σ: chưa kiểm forward | thanh lý tính theo MMR 2.5 % (exchangeInfo); **calculator không có QQQUSDT** | calculator chỉ có XAUUSDT perp, **không phải** XAUUSD đã nghiên cứu |
| 7. Execution | phí 0.05 % taker giả định, spread đo 0.02 bp (20 phút), funding thật | phí ASSUMED 4 mức; spread 0.15 bp (20 phút ngoài giờ Mỹ); funding thật | Dukascopy spot ≠ XM hay XAUUSDT; chi phí XM/swap chưa đăng ký |
| 8. Dashboard | có stale check (STALE_MIN 30 phút); model EWMA94 khớp phase 3 | **lệch:** Pre-session dùng EWMA94, phase 3 chọn RW30 | Pre-session hiển thị **XAUUSDT perp** với EWMA94, chưa nghiên cứu |
| 9. Readiness | công cụ đo rủi ro; **không** tín hiệu | chỉ quan sát | không dùng |

## 4. Kết quả đã kiểm chứng (có số, có trial)

1. BTC momentum 130/65/14/2 không dự báo hướng 1–2 ngày (T00336; IC −0.044…+0.019; Holm 1.0).
2. BTC: EWMA94 dự báo σ tốt hơn RW30 (T00326), ổn định 4/4 năm.
3. BTC: phân phối chuẩn đánh giá thấp đuôi; FHS sửa được ở 1–2 ngày (VaR 1 % vượt 0.79 %, Kupiec p 0.40).
4. BTC: kết hợp momentum với vol không cải thiện hướng (T00337).
5. BTC: chiến lược cũ T00101–T00104 không có edge (T00330).
6. Counter-review độc lập: không look-ahead, không rò holdout. Các lỗi MAJOR đã sửa và chạy lại (T00336–T00339).

**Giới hạn chung:** BTC chỉ có dữ liệu đã khám phá. Hơn 330 trial tích luỹ. Không mục nào đạt VERIFIED.

## 5. Chưa đủ bằng chứng

- HAR-RV tốt hơn EWMA (p 0.05–0.07).
- Giả thuyết "130+/65− → lợi suất âm": exploratory, chưa khai báo riêng.
- Mọi kết quả QQQUSDT.
- Khoảng 5 ngày và xác suất chạm ±k %: chưa kiểm định riêng. Xác suất chạm tính trên giá đóng cửa, nên chỉ là cận dưới.
- Phí cá nhân QQQUSDT. Spread lúc biến động mạnh (mẫu chỉ 20 phút yên tĩnh).
- Mọi thứ về XAUUSD.

## 6. Blocker và rủi ro kỹ thuật (đối chiếu các issue cũ)

| issue | kết quả kiểm tra |
|---|---|
| QQQUSDT MMR 0.4 % hay 2.5 % | `qqq_checks.py` đọc `maintMarginPercent` = **2.5 %** từ exchangeInfo raw. Không tìm thấy giá trị 0.4 % trong code hiện tại. Bậc MMR theo notional chưa có. **PARTIAL** |
| Calculator hỗ trợ QQQUSDT | **NOT DONE**: chỉ có BTC, GOLD (XAUUSDT), MNQ, MES. Không có kiểm tra thanh lý |
| Session, PDH/PDL, PWH/PWL, stale | có test (`tests/test_presession.py`, 16 test: PWH/PWL, INSUFFICIENT DATA, stale). Coi là DONE theo test; chưa kiểm bằng mắt hôm nay |
| `verify_dashboard` có test riêng | có: `tests/test_verify_dashboard.py` (2 test). Phạm vi mỏng, chỉ cho article 15 |
| Full test suite sau thay đổi mới nhất | xem §7 |
| Biểu đồ MC kiểm tra bằng mắt | **NOT DONE**. Chỉ có test cấu trúc HTML/SVG và dữ liệu lấy từ `dashboard_status.json` |
| 5 ngày và xác suất chạm kiểm định riêng | **NOT DONE** |
| **Mới phát hiện:** model σ QQQ | Pre-session `DASH_MODEL["QQQ"] = EWMA94`, phase 3 chọn RW30 → cần thống nhất |
| **Mới phát hiện:** GOLD trên Pre-session | là XAUUSDT perp với EWMA94; nghiên cứu là XAUUSD Dukascopy → nhãn phải ghi rõ "chưa nghiên cứu" |
| XAUUSD gate | G5: cần xem 99 phiên thiếu nến 16:00 NY (lễ hay lỗi). Lưu ý: bản đăng ký chuẩn (`XAUUSD_TRIAL_DESIGN.md` G5) chỉ đếm phiên < 18 nến; quy tắc "thiếu 16:00" đến từ `design_xau_gate.md` (đề xuất, chưa duyệt). G6: có thể do lệch giờ chốt GC=F. **Chủ dự án quyết định**, không tự nới |
| XAUUSD trial | chưa có `research/gold/XAUUSD_SIGNOFF.md`. Thiết kế đang ở DRAFT v2 |

## 7. Dữ liệu và test

- XAUUSD BID 263/263 và ASK 263/263 tháng `ok` (`dukascopy.inventory`, 15:44 UTC). Không còn tiến trình tải.
- QQQ funding 763 sự kiện (761 Regular, 2 Special); khoảng 8 h ở 745 sự kiện, 1 h ở 12, 4 h ở 3.
- Test phase 3: 23/23 passed.
- Bộ đầy đủ sau mọi thay đổi (2026-12-10, khoảng 15:50 UTC): **488 passed, 2 xfailed in 462.91s (0:07:42)** (`research/logs/pytest_20261210_final.log`).

## 8. Việc còn lại (theo ưu tiên)

| # | việc | tài sản | giờ kỹ thuật | phụ thuộc |
|---|---|---|---|---|
| 1 | Shadow log: mỗi ngày ghi σ dự báo, dải FHS, xác suất chạm (append-only), và script chấm điểm (coverage, QLIKE, Kupiec) | BTC, QQQ | 6–10 | không |
| 2 | Sửa 3 điểm lệch trên Pre-session (σ QQQ, nhãn GOLD, calculator QQQ kèm thanh lý) | BTC, QQQ, XAU | 4–6 | không |
| 3 | Kiểm tra bằng mắt trang Pre-session và biểu đồ MC | tất cả | 1 | 2 |
| 4 | Kiểm định khoảng 5 ngày và xác suất chạm (trial riêng, khai báo trước, trên 2022–2025 BTC) | BTC | 4–6 | không |
| 5 | Chủ dự án: xác minh phí QQQUSDT (trang hợp đồng hoặc API chỉ đọc) và bậc MMR | QQQ | 0.5 (chủ dự án) | không |
| 6 | Điều tra G5 (99 phiên) và G6 (giờ chốt GC=F); chủ dự án duyệt quy tắc | XAU | 3–5 + quyết định | không |
| 7 | Sau duyệt: ký `XAUUSD_SIGNOFF.md`, chạy runner, viết báo cáo | XAU | 3–5 | 6 + chữ ký |
| 8 | Nhật ký lệnh: dùng `trade_journal.csv` cho mọi lệnh giấy hoặc thật | chủ dự án | liên tục | không |
| 9 | Kiểm định HAR-RV forward | BTC | 2–3 sau 3–6 tháng dữ liệu | 1 |
| 10 | Chạy lại phase 3 QQQ khi đủ 500 ngày | QQQ | 4–6 | khoảng 2027-08 |

Tổng việc kỹ thuật cần cho Level B của BTC: **#1–#4, khoảng 15–23 giờ**. Toàn bộ #1–#7: **khoảng 21–38 giờ**.

## 9. ETA (ba kịch bản)

"Buổi" = khoảng 3–4 giờ làm việc. Phần **thời gian lịch** do dữ liệu forward quyết định, không rút ngắn được bằng code.

| mốc | best | realistic | worst |
|---|---|---|---|
| BTC Level B (shadow chạy được) | 4 buổi, khoảng 1 tuần | 6–7 buổi, khoảng 2 tuần | 3–4 tuần (lỗi dữ liệu live hoặc calibration) |
| BTC Level C (rủi ro nhỏ, vào lệnh thủ công, dùng công cụ rủi ro) | Level B + 6 tuần shadow (khoảng 30 ngày chấm điểm, coverage không lệch rõ) | Level B + 8–12 tuần | không xác định: nếu shadow cho thấy σ hoặc dải sai lệch thì quay lại nghiên cứu |
| QQQ Level B | cùng lúc BTC (dùng chung log) | 2–3 tuần (thêm xác minh phí) | phí hoặc MMR khác giả định → tính lại |
| QQQ Level A | khoảng 2027-08 (500 ngày) | 2027-08 đến 2027-12 | lâu hơn nếu mô hình đổi |
| QQQ Level C | không trước giữa năm 2027 | cuối 2027 | — |
| XAU Level A | 2 buổi + quyết định của chủ dự án | 1–2 tuần | gate không sửa được → cần nguồn dữ liệu khác, không ước lượng được |
| XAU Level C | **không ước lượng được**: XAUUSD Dukascopy không phải công cụ giao dịch. Cần đăng ký mới với chi phí XM/swap và dữ liệu forward | | |

**Phần trăm công việc thật sự cần cho Level C của BTC:**
- Phần nghiên cứu: khoảng 80 %.
- Phần vận hành (shadow log, chấm điểm, sửa dashboard, nhật ký): khoảng 30 %.
- Tổng: khoảng 60 % theo khối lượng. Nhưng thời gian lịch còn lại phần lớn là **chờ dữ liệu forward**.

**Làm song song được:**
- #1, #2, #4, #5, #6 độc lập với nhau.
- #3 sau #2. #7 sau #6 và chữ ký. #9 sau #1 cộng 3–6 tháng.

## 10. Mốc A/B/C theo tài sản

| | Level A — nghiên cứu xong | Level B — shadow | Level C — live nhỏ có kiểm soát |
|---|---|---|---|
| BTCUSDT | **Đạt cho phần rủi ro (PARTIAL)**; phần hướng: kết luận là không có edge | chưa: thiếu shadow log (#1) | chưa: cần B cộng ≥ 30 ngày chấm điểm tốt, phí và stop theo dải đã kiểm |
| QQQUSDT | chưa (dữ liệu ngắn) | chưa: #1, #2, #5 | chưa, sớm nhất giữa năm 2027 |
| XAUUSD | chưa (gate FAIL, chưa duyệt) | không áp dụng (tài liệu tham chiếu) | không áp dụng |

**Ý nghĩa Level C ở project này:** chủ dự án tự chọn hướng bằng phân tích thủ công, còn mô hình chỉ cung cấp σ, dải
giá, cỡ lệnh và giới hạn rủi ro. Chưa có, và chưa có kế hoạch có, mô hình quyết định hướng.

## 11. Kết luận sử dụng

**Dùng được ngay (BTC, mức PARTIAL):**
- σ 1–2 ngày (EWMA94), chế độ biến động.
- Dải FHS 80/90/98 % cho 1–2 ngày.
- Ước tính P(drawdown) theo % rủi ro mỗi lệnh (MCB): ở 1 % rủi ro mỗi lệnh, P(DD ≥ 20 %) tới 26 % → nên ≤ 0.5 %.

**Tuyệt đối chưa dùng để:**
- Xác định hướng vào lệnh bằng momentum.
- Đặt cỡ lệnh QQQUSDT bằng calculator (chưa hỗ trợ, phí chưa xác minh).
- Giao dịch vàng dựa trên số liệu XAUUSD hay trang Pre-session GOLD.
- Đòn bẩy cao: QQQUSDT 10x chỉ cách thanh lý khoảng 4 σ.
- Tin vào khoảng 5 ngày hay xác suất chạm như đã kiểm định.

## 12. Hướng dẫn cho session tiếp theo

1. Đọc file này, `research/phase3/SUMMARY.md`, `CLAUDE.md`.
2. Bắt đầu bằng việc #1 (shadow log), lập kế hoạch trước và chờ duyệt theo CLAUDE.md.
3. Lệnh:
   - `.venv\Scripts\python.exe -m pytest -q`
   - `-m research.phase3.dashboard`
   - `-m research.phase3.daily_report`
   - `-m research.phase3.xau` (gate)
   - `Trading.cmd` → 1
4. XAUUSD: chỉ chạy `research.gold.xauusd_v11_run` khi chủ dự án đã tạo `research/gold/XAUUSD_SIGNOFF.md` và gate PASS.
   Runner sẽ tự từ chối nếu thiếu.
5. Mọi thay đổi của phase 3 chưa commit (`git status`). Chủ dự án quyết định commit.

## 13. Xác minh lại lúc 16:05 UTC (session bàn giao)

| điểm kiểm | kết quả | cách kiểm |
|---|---|---|
| File code/research/test sửa sau bản audit | không có | `find lab research tests -newer <file này>` |
| Tiến trình tải Dukascopy | **không có**. Hai `python.exe` đang chạy là `chroma-mcp` của claude-mem | `Win32_Process` CommandLine |
| Inventory XAUUSD | không tháng nào lỗi. BID 278 tháng `ok` (2003-01…2026-11), ASK 275 (2004-01…2026-11). Khoảng thiết kế 2005-01…2026-11 = 263 tháng: đủ cả hai phía | `dukascopy.inventory(data/raw/dukascopy/xauusd_20261209, "XAUUSD")` |
| Gate XAU | G1–G4, G7 PASS; **G5, G6 FAIL**; `all_pass` = false | `research/phase3/output/XAU/gate.json` |
| Chữ ký XAU | `research/gold/XAUUSD_SIGNOFF.md` **không tồn tại** | `ls` |
| σ QQQ trên Pre-session | vẫn `EWMA94` (`lab/live/presession.py:55`), lệch với RW30 của phase 3 | grep |
| Calculator | BTC, GOLD (XAUUSDT), MNQ, MES; **không có QQQUSDT** | `lab/live/presession.py:944+` |
| Full test suite | 488 passed, 2 xfailed. Không chạy lại vì code không đổi | `research/logs/pytest_20261210_final.log` |
| `dashboard_status.json` | sinh lúc 11:15 UTC, sau các bản sửa counter-review | trường `generated_utc` |

## 14. Trả lời trực tiếp

1. **Hoàn thành đến đâu?**
   - BTC: nghiên cứu khoảng 80 %, vận hành khoảng 30 %, tổng khoảng 60 % khối lượng tới Level C.
   - Kết luận đã chốt: momentum không dự báo được hướng. Công cụ rủi ro (EWMA94, FHS 1–2 ngày, MCB) dùng được ở mức PARTIAL.
   - QQQUSDT: EXPLORATORY, bị giới hạn bởi dữ liệu (245 ngày).
   - XAUUSD: dữ liệu đủ, gate FAIL G5/G6, chưa có chữ ký.
2. **Bao lâu tới paper/shadow?**
   - BTC (và QQQ dùng chung log): khoảng 15–23 giờ kỹ thuật, tức 4–7 buổi.
   - Lịch: 1–2 tuần (realistic), 3–4 tuần (worst).
   - Việc chặn đường: shadow log và script chấm điểm (#1).
3. **Bao lâu tới controlled live?**
   - BTC, chỉ phần công cụ rủi ro, hướng do chủ dự án tự chọn:
     - sớm nhất khoảng 7 tuần (Level B + khoảng 30 ngày chấm điểm sạch), tức khoảng cuối tháng 1/2027;
     - realistic: tháng 2–3/2027.
   - Thời gian này chủ yếu là chờ dữ liệu forward, code thêm không rút ngắn được.
   - QQQ: không trước giữa năm 2027.
   - XAUUSD: chưa ước lượng được.
4. **Tài sản nào xong trước?**
   - **BTCUSDT.** Nó không phụ thuộc QQQ hay XAU.
   - XAU Level A có thể xong song song nếu chủ dự án quyết định về G5/G6, nhưng không dẫn tới giao dịch được.
5. **Ba việc quan trọng nhất tuần tới:**
   - (a) Shadow log append-only kèm chấm điểm coverage/QLIKE/Kupiec cho BTC và QQQ (#1).
   - (b) Sửa 3 điểm lệch Pre-session, rồi kiểm tra bằng mắt (#2, #3):
     - σ QQQ: chọn một trong RW30 hoặc EWMA94;
     - nhãn GOLD ghi "chưa nghiên cứu";
     - calculator QQQUSDT có kiểm tra thanh lý.
   - (c) Chủ dự án quyết định quy tắc G5/G6 của XAUUSD và xác minh phí, bậc MMR của QQQUSDT (#5, #6). Đây là việc của chủ dự án, không phải code.
