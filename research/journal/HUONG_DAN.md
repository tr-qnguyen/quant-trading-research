# Hướng dẫn + checklist

Mọi thứ mở từ **icon con cua trên taskbar** (menu Quant Trading; `Trading.cmd` trên Desktop mở cùng menu).
Màn hình chính chỉ có những phím dùng khi trade:

| Phím | Làm gì |
|---|---|
| 1 | Market State Board BTC / QQQ / vàng (dựng lại + mở): biến động, Monte Carlo, sự kiện Mỹ, tương quan, máy tính lệnh |
| 2 | Paper: dán kế hoạch vừa copy từ Board vào nhật ký paper |
| 3 | Paper: đóng (hoặc huỷ) một lệnh paper ngay bây giờ |
| 4 | Paper: tính kết quả các lệnh + chấm điểm |
| H | Mở file hướng dẫn + checklist này |
| K | Mở sổ tay học `KIEN_THUC.md` (trang web có mục lục) |
| M | Công cụ khác (bên dưới) |
| 0 | Thoát |

Phím **M** mở màn hình phụ (dùng hằng tuần hoặc hiếm khi):

| M → phím | Làm gì |
|---|---|
| 1 | Báo cáo trước phiên (mở trình duyệt) |
| 2 | Mở nhật ký lệnh thật (Excel) |
| 3 | Chấm điểm nhật ký lệnh thật |
| 4 | Sức khoẻ collector: L2, liquidation, OI, funding, dung lượng đĩa (mở `collector_health.md`) |
| 5 | Kiểm tra dữ liệu hằng tuần: báo cáo coverage L2 (~4 phút cho mỗi ngày mới) |
| 0 | Quay lại |

Mục đích: kiểm chứng **kỹ năng đọc thị trường của bạn** (phần luật lập trình không bắt được) bằng số liệu thật.
Cần khoảng **100 lệnh đã đóng** mới kết luận được. Trước đó, mọi con số chỉ để tham khảo.

---

## 1. Báo cáo trước phiên (phần mềm)

**Chạy:** menu → **M** → phím **1**. Sau 10–30 giây, trình duyệt mở báo cáo.
File được lưu ở `research\live\presession\<ngày>_<giờ>.html`.

**Khi nào chạy** (giờ Việt Nam):
| Phiên | Mùa hè Mỹ (giữa tháng 3 → đầu tháng 11) | Mùa đông Mỹ |
|---|---|---|
| Trước London | ~13:30 | ~14:30 |
| Trước New York | ~19:30 | ~20:30 |

Báo cáo tự in giờ mở cửa đúng của hôm đó, không cần nhớ bảng này.

**Đọc báo cáo, từ trên xuống:**
1. **Setup status: WAIT.** Luôn hiện, vì chưa có luật vào lệnh nào được kiểm chứng. Báo cáo chỉ mô tả thị trường, không ra lệnh.
2. **Times today:** giờ London mở, giờ tin Mỹ 08:30 NY (CPI, NFP), NY mở cửa, FOMC. Tất cả quy ra giờ VN.
3. **Mỗi thị trường, một khung** (trên: BTC + Vàng XAUUSDT Binance; dưới: NQ + ES). Cuối trang có checklist tick trong lệnh (không lưu, đóng trang là mất):
   - **Data: OK / STALE.** STALE (đỏ) nghĩa là dữ liệu cũ hơn 30–45 phút. Đừng dùng số của thị trường đó; chạy lại sau, hoặc xem trực tiếp trên sàn.
   - **Momentum:** 4 khung (130 / 65 / 14 / 2 ngày).
     - *ROC* = % thay đổi giá trong khung đó.
     - *z* = ROC chia cho biến động bình thường của khung. |z| > 0.5 hiện UP/DOWN, còn lại FLAT.
     - Dòng "article 13 bias rule": kết quả luật hướng đã test (A và B). **Luật này KHÔNG có edge đã kiểm chứng**, chỉ để tham khảo cho mắt bạn.
   - **Volatility: LOW / NORMAL / HIGH.**
     - *sigma/ngày* = mức dao động dự báo cho phiên tới (EWMA).
     - *Percentile* = so với 2 năm gần nhất của chính thị trường đó. HIGH = trên 80% các ngày.
     - *ATR(D1)* = biên độ ngày trung bình 14 ngày.
     - **Ngày HIGH: giảm khối lượng lệnh, stop xa hơn nên số lượng nhỏ hơn.**
   - **Bảng mức giá** (sắp theo giá, dòng xanh = giá hiện tại):
     - PDH/PDL: đỉnh/đáy hôm qua. PWH/PWL: đỉnh/đáy tuần trước.
     - Asia H/L, London H/L: đỉnh/đáy phiên gần nhất.
     - H4 swing H/L: đỉnh/đáy cấu trúc H4 gần nhất đã xác nhận.
     - Cột "in ATR(D1)" cho biết mức giá cách bao xa so với biên độ một ngày.
4. **Position size calculator** (cuối trang): nhập vốn, % rủi ro, giá vào, stop.
   - Nó tính số BTC hoặc số hợp đồng sao cho **lỗ ở stop, gồm phí và trượt giá**, đúng bằng % rủi ro.
   - Với MNQ/MES và vốn ~$200: thường báo **"Not even 1 contract fits"**. Nghĩa là không đủ vốn để đi đúng rủi ro, **đừng vào lệnh**.

**Nguồn và giới hạn:**
- BTC: Binance, gần thời gian thực.
- NQ/ES: Yahoo, có thể trễ 10–15 phút.
  - Momentum/volatility tính trên chỉ số tiền mặt (^NDX, ^GSPC).
  - Mức giá tính trên hợp đồng tương lai (NQ=F, ES=F).
  - CFD trên XM có thể lệch giá vài điểm so với hợp đồng tương lai.
- Heatmap/sổ lệnh: báo cáo **không có**. Xem trên công cụ bạn vẫn dùng.

---

## 1a. Đọc Market State Board (phím 1)

Mở nhanh: icon **Market Board** trên Desktop (cửa sổ riêng, không tab). Nút **↻ Update price** hỏi giá Binance ngay lúc bấm (trang cũng tự hỏi khi mở); các dải giá và xác suất vẫn theo lần dựng gần nhất (15 phút/lần, trang tự tải lại 5 phút/lần; phím 1 dựng lại ngay).

Đọc theo thứ tự từ trên xuống:

| Chỗ | Ý nghĩa | Dùng để làm gì |
|---|---|---|
| **Khung trạng thái (đầu trang)** | Data quality: HEALTHY = dữ liệu đạt cả 10 kiểm tra; DEGRADED = dùng được nhưng có cảnh báo; STALE = dữ liệu quá cũ; INVALID = không dùng được. Collector: trạng thái OI / funding / liquidation của từng mã. Kèm giờ của nến cuối, phiên bản model, giờ dự báo và cảnh báo đuôi (BTC) | STALE hoặc INVALID: trang không hiện số, đừng giao dịch theo trang. DEGRADED: đọc dòng cảnh báo vàng trước. Collector lỗi không làm sai số trên trang (số lấy từ nến), chỉ là dữ liệu OI / liquidation đang thiếu |
| **Typical move · 4h: ±2.7%** | Giá thường dao động trong khoảng này trong 4 giờ tới. Cứ 3 lần thì khoảng 2 lần giá kết thúc trong dải đó | Stop đặt gần hơn mức này nhiều thì dễ bị quét bởi dao động bình thường |
| **Volatility regime** | Biến động hiện tại so với 365 ngày qua (Quiet / Normal / Elevated / Extreme) | Elevated hoặc Extreme: giảm khối lượng hoặc nới stop |
| **Biểu đồ quạt** | Bên trái là giá thật 5 ngày qua; bên phải là 5,000 đường giá mô phỏng cho 5 ngày tới. Dải đậm chứa 50% số đường, dải nhạt nhất chứa 98% | Xem giá có thể đi xa tới đâu. Quạt đối xứng nghĩa là mô hình không đoán hướng |
| **Bảng Expected move, cột Confidence** | High là con số tin được; Low là con số dễ sai | Tin σ ở 15m–4h. Ở 72h–120h chỉ nên xem tham khảo |
| **Momentum** | Giá **đã** đi bao xa so với dao động bình thường (UP / FLAT / DOWN), kèm tần suất trong quá khứ | Chỉ là bối cảnh, không phải tín hiệu: không ô nào qua kiểm định |
| **Trade plan** | Nhập hướng, stop, target. Kết quả quan trọng nhất là **Win rate needed** | Nếu bạn nghĩ setup của mình không thắng nổi tỉ lệ đó thì đừng vào lệnh |
| **σ của BTC** | Từ 15/12/2026 tính bằng HAR + DVOL (biến động 1/7/30 ngày + chỉ số biến động ngụ ý Deribit), đã thắng model cũ ở mọi horizon (bài 19) | Nếu trang ghi "DVOL unavailable" thì đang dùng model cũ |
| **Example paths** (5 đường mảnh trên biểu đồ) | 5 trong 5,000 đường mô phỏng, mỗi đường bám mức 10/25/50/75/90% | Cho thấy giá thường đi zig-zag, có hồi; **không** phải dự báo, không có đường nào "chắc chắn nhất" |
| **US events, next 7 days** | CPI / NFP / FOMC sắp tới. Trên BTC: 15 phút đầu sau CPI thường mạnh ~4.8 lần, 4 giờ sau ~1.7 lần bình thường | Có tin trong 24h: σ trên trang đang **nhỏ hơn thực tế**, nới stop hoặc giảm khối lượng, hoặc đứng ngoài |
| **Cross-asset** | Tương quan BTC với QQQ và vàng 30/90 ngày (+1 cùng chiều, 0 không liên quan) | BTC đang chạy theo Nasdaq hay tách riêng; đừng mở cùng chiều nhiều mã tương quan cao như thể là các lệnh độc lập |
| **QQQ, vàng** | Mới niêm yết: QQQ chỉ 6 tuần kiểm định, vàng 5.5 tháng | Vàng dùng được 15m–24h; QQQ chỉ để tham khảo |
| **Model checks / Model internals** | Kết quả kiểm định chi tiết, đã thu gọn | Không cần mở mỗi ngày |

## 1c. Các con số liên quan nhau thế nào

```
Nến 15m Binance ──► σ (BTC: HAR+DVOL; QQQ, vàng: EWMA theo mùa) ──► Typical move, Volatility regime, bảng Expected move
      │
      └──► EWMA σ + phần dư lịch sử ──► Monte Carlo 5,000 đường ──► Biểu đồ quạt, Example paths, P(stop trước) trong Trade plan
Lịch tin Mỹ ──► cảnh báo "σ đang nhỏ hơn thực tế" (không đổi con số, chỉ cảnh báo)
Trade plan ──► phím 2 ghi journal (kèm σ, P(stop trước)) ──► phím 4 chấm điểm bằng nến 1m ──► bảng "Board P(stop first) by bucket"
```

| Con số | Tính từ | Ảnh hưởng tới | Kiểm định |
|---|---|---|---|
| σ (bảng Expected move) | BTC: HAR + DVOL; QQQ, vàng: EWMA theo mùa | Typical move, regime, Win rate needed (qua khoảng cách stop/σ) | Bài 17, 19: BTC 15m–24h tốt; 72h–120h đỏ trong 365 ngày gần nhất |
| Biểu đồ quạt, Example paths | Monte Carlo trên EWMA σ (**không** dùng HAR) | Chỉ để nhìn | Bài 17, 20: dải quạt hơi rộng hơn bảng σ hiện tại, cố ý giữ |
| P(stop trước) | Cùng 5,000 đường Monte Carlo | Trade plan, journal | Bài 17: ở 24h+ hơi **cao hơn** thực tế; tự kiểm bằng bảng by bucket |
| Momentum | Giá đã đi bao nhiêu σ | Không ảnh hưởng gì | Bài 17: không có thông tin dự báo |
| Cảnh báo tin | Lịch CPI/NFP/FOMC | Không đổi σ | Bài 18, 19: σ quanh tin bị thấp ~1.3–2.6 lần |
| Cross-asset | Lợi suất ngày BTC, QQQ, vàng | Chỉ bối cảnh | Không kiểm định dự báo |

Hai chỗ **cố ý lệch nhau**: bảng σ (HAR) và quạt (EWMA) có thể khác nhau, đặt stop theo bảng σ. P(stop trước) lấy từ quạt nên khi quạt rộng hơn bảng σ, con số này hơi bi quan.

## 1b. Paper trade (1–2 tháng đầu)

Mỗi lệnh ~15 giây, kết quả do máy tính từ nến 1 phút Binance — bạn không tự ghi lời/lỗ.
1. Phím **1** mở Board. Ở mục L4 điền side, entry, stop, target, giờ giữ, **tên setup** (và ghi chú nếu muốn).
   Board phải báo **OK** (REJECT = sửa kế hoạch trước).
2. Bấm **Copy plan → paper journal**, rồi phím **2** trong 10 phút. Kế hoạch được ghi kèm giờ server, σ, P(stop trước),
   trạng thái thị trường. Board cũ hơn 60 phút → mở lại Board (phím 1).
   Máy hỏi thêm 3 dòng (Enter = bỏ trống): `strategy_version` (vd. `SRL2-v0`, luật ở `strategy_SRL2_v0.md`),
   `setup_evidence` (mức bị quét, low/close của nến), `rule_check` (`ok` hoặc luật chưa đạt). File L2 đang ghi được tự
   gắn vào `orderflow_ref` để dựng lại sổ lệnh đúng lúc đó; trống = lúc đó không có L2 → không phải lệnh SRL2 hợp lệ.
   Với SRL2, gõ `setup_evidence` theo dạng `key=value; ...` với đủ 5 khoá, ví dụ:
   `level=PDL 47210.5; sweep=low 47180.2; reclaim=close 47230.0; of1=delta -350 (p75 210); of2=imb 0.12`.
   Thiếu khoá → lệnh vẫn được ghi nhưng `evidence_check` = `missing: ...` và bị tính là vi phạm luật. Spread lúc ghi
   (`spread_bp`, từ bookTicker Binance) và `instrument` được máy tự điền.
3. Muốn thoát sớm / huỷ lệnh limit chưa khớp: phím **3**, gõ mã lệnh (vd. P0003).
4. Cuối ngày: phím **4** → kết quả từng lệnh + `research\journal\paper_score.md`.

Luật khớp (thận trọng): market vào ở giá mở phút kế tiếp + trượt giá; limit chỉ khớp khi giá **xuyên qua** giá limit;
stop theo mark price + trượt giá; stop và target cùng một phút = tính stop; hết giờ giữ → thoát giá mở phút kế tiếp.
File `paper_journal.csv` **không sửa tay**.

**Giới hạn tài khoản** (tự kiểm khi ghi lệnh, phím 2): lỗ −3R trong ngày UTC, hoặc đã 3 lệnh trong ngày, hoặc −6R trong tuần → màn hình in `ACCOUNT LIMIT REACHED` và lệnh bị gắn cờ `limit_breach`. Dừng giao dịch tới hết kỳ. `paper_score.md` đếm số lệnh vi phạm và có bảng **Board P(stop first) by bucket**: nếu Board nói 60% mà thực tế stop trước 80%, đừng tin con số đó cho setup của bạn.

## 2. Nhật ký lệnh

**File:** `research\journal\trade_journal.csv`, mở bằng Excel. Lưu lại đúng định dạng CSV; khi Excel hỏi, chọn "Keep current format".

**Ba luật bắt buộc (không có chúng, nhật ký vô giá trị):**
1. **Ghi kế hoạch TRƯỚC khi vào lệnh:** các cột từ `id` đến `reason`. Sau khi có kết quả, không sửa các cột này.
2. **Ghi cả setup bạn thấy nhưng KHÔNG vào** (`taken = N`, có lý do). Nếu chỉ ghi lệnh đã vào, kết quả bị lệch.
3. **Không xóa dòng nào**, kể cả lệnh thua hay lệnh "làm sai". Ghi sai thì thêm ghi chú ở `notes`.

**Các cột (14). Điền 11 cột đầu (id → reason) TRƯỚC khi vào lệnh, 3 cột cuối sau khi đóng:**
| Cột | Ghi gì | Ví dụ |
|---|---|---|
| id | Số tăng dần | 1 |
| date_vn | Ngày giờ lên kế hoạch | 2026-12-08 20:45 |
| market | BTC / NQ / ES | BTC |
| side | LONG / SHORT | LONG |
| setup | LB, AR hoặc tên khác cố định | AR |
| entry / stop / target | Giá dự định | 48100 / 47700 / 49000 |
| risk_usd | Tiền lỗ nếu chạm stop (máy tính khối lượng) | 1.00 |
| taken | Y = vào lệnh, N = thấy nhưng không vào | Y |
| reason | Một câu: thấy gì (heatmap, mức giá, khung giờ) | Sweep Asia L M15, tường bid 47.7k giữ |
| net_pnl_usd | Lãi/lỗ **sau phí và funding**, lấy từ lịch sử lệnh trên sàn | 1.65 |
| followed_plan | Y / N (dời stop, vào sớm… = N) | Y |
| notes | Tùy ý (tên ảnh chụp nếu có) | |

**Chấm điểm:** menu → **M** → phím **3**. Kết quả hiện ra và được lưu ở `research\journal\score.md`:
- **mean net R:** lãi trung bình mỗi lệnh tính theo R, sau phí và funding. Đây là con số quan trọng nhất, quan trọng hơn win rate.
- **p:** xác suất thấy kết quả này nếu bạn thật ra không có lợi thế. Dưới 0.05 với ≥ 100 lệnh mới có ý nghĩa.
- **followed plan %:** dưới khoảng 90% nghĩa là vấn đề nằm ở kỷ luật, không phải ở chiến lược.

---

## 3. Lịch trình 3 tháng
- Mỗi ngày giao dịch: checklist bên dưới.
- Mỗi tuần: chạy chấm điểm, đọc lại các lệnh `followed_plan = N`.
- Khoảng tháng 3/2027:
  - ~100 lệnh nhật ký, và ~3 tháng dữ liệu L2 tự ghi.
  - Bài test thật: kỹ năng của bạn (nhật ký, ~100 lệnh). L2 theo luật SRL2 chưa test được (xem
    `research/article14/readiness_l2.md`); bài 24 (bookTicker) và bài 25 (ML) là bản nháp chờ bạn duyệt.
  - Rủi ro thật trong giai đoạn này: **0.25–0.5% mỗi lệnh**, hoặc chỉ paper.

## 3a. Vận hành vài tháng không có Claude (từ 2026-12-15)

Máy tự làm (Task Scheduler, chỉ khi máy bật và bạn đã đăng nhập): Board 15 phút/lần, bộ ghi L2, luồng liquidation,
đồng bộ OI/funding mỗi ngày. Máy không tự ngủ khi cắm sạc (đã chỉnh 2026-12-15); dùng pin thì vẫn ngủ sau 4 giờ.

**Mỗi ngày (10 giây):** nhìn dòng trạng thái trên Board (phím 1). `Data quality HEALTHY` là đủ để dùng số.
DEGRADED ở collector trong 24 giờ đầu sau khi máy tắt là bình thường, tự hết.

**Mỗi tuần (5–30 phút):** phím 4 (tính kết quả + chấm điểm), M → 4 (sức khoẻ), M → 5 (coverage L2).

| thấy gì | làm gì |
|---|---|
| Board ghi STALE / INVALID | không dùng số hôm đó; đợi 15 phút; vẫn vậy thì kiểm tra mạng, mở lại máy |
| M → 4: L2 hoặc liquidation STALE ("process not running") | Task Scheduler → `QuantTrading-L2` / `QuantTrading-DerivsWS` → Run; hoặc khởi động lại máy rồi đăng nhập |
| M → 4: "storage: N days left" | ổ đĩa sắp đầy hoặc gần 50 GB (bộ ghi L2 dừng khi dùng 50 GB hoặc khi ổ C chỉ còn 50 GB trống, không bao giờ xoá): không xoá gì trong `data\raw`; chép thư mục `data\raw\binance_l2` ra ổ ngoài rồi hỏi lại khi quay lại dự án |
| M → 4: "storage full" | bộ ghi L2 đã tự dừng (đúng thiết kế); như dòng trên |
| M → 5: lag p50 vượt 1000 ms | đồng hồ máy lệch: Settings → Time → Sync now |
| phím 2 báo "plan copied at ..." | kế hoạch cũ hơn 10 phút: copy lại từ Board |
| phím 2 báo "ACCOUNT LIMIT REACHED" | dừng giao dịch đến hết ngày/tuần (luật −3R ngày, −6R tuần, 3 lệnh/ngày) |

**Không làm:** sửa/xoá file trong `data\raw`, `research\trials.csv`, `research\holdout*.md`,
`research\journal\strategy_SRL2_v0.md`, `SRL2_v0_preregistration.md` (test sẽ báo lỗi nếu bị sửa); sửa kết quả lệnh
paper bằng tay (dùng `paper.amend`, có nhật ký).

**Khi quay lại dự án:** mang theo `research\journal\paper_journal.csv`, `paper_score.md`, `l2_coverage.md`;
quyết định bài 24 / 25 (bản nháp) và phiên bản SRL2 có thể kiểm định.

---

## 4. Checklist mỗi phiên (in ra hoặc mở cạnh màn hình)

## A. Trước phiên (10 phút)
- [ ] Bộ ghi L2 đang chạy (cửa sổ thu nhỏ còn trên taskbar; file giờ hiện tại đang lớn dần)
- [ ] Menu → M → 1 (báo cáo trước phiên); mọi thị trường định giao dịch đều **Data OK** (không STALE)
- [ ] Ghi hướng của bạn cho từng thị trường (momentum + mắt): LONG / SHORT / KHÔNG GIAO DỊCH
- [ ] Ghi chế độ volatility. **HIGH → rủi ro ≤ 0.25%** hoặc đứng ngoài
- [ ] Xem lịch tin hôm nay (CPI, NFP, FOMC…). **Không mở lệnh MỚI từ 15 phút trước đến 15 phút sau tin**
- [ ] Đánh dấu trên chart các mức trong bảng: PDH/PDL, PWH/PWL, Asia, London, H4 swing
- [ ] Hôm nay đã có 1–2 lệnh trên thị trường này? → **dừng, không tìm thêm**
- [ ] Tâm lý: vừa thua đậm, mệt, vội? → **không giao dịch hôm nay**

## B. Khi thấy setup (TRƯỚC khi bấm lệnh)
- [ ] Setup cùng hướng với bias đã ghi ở A (ngược hướng → không vào)
- [ ] Gọi tên setup: LB / AR / khác (cố định tên, không đặt tên mới mỗi lần)
- [ ] Giá đang ở/vừa quét một mức trong bảng (không phải giữa khoảng trống)
- [ ] Bằng chứng heatmap/order flow cụ thể, viết được thành 1 câu
- [ ] Stop đặt ở nơi setup sai (không phải theo số tiền muốn mất)
- [ ] TP ở mức liquidity tiếp theo; **R:R sau phí ≥ 1.5**
- [ ] Stop BTC **≥ khoảng 0.75–1 %** giá: stop 0.25 % mất thêm 0.65 R phí mỗi lần dính stop và cần thắng 60 % mới hoà vốn (bảng `research/costs/stop_width.md`)
- [ ] Máy tính khối lượng: lỗ ở stop = đúng % rủi ro. "Not even 1 contract fits" → **không vào**
- [ ] **Ghi dòng nhật ký** (kế hoạch + ảnh chụp) → rồi mới bấm lệnh
- [ ] Thấy setup nhưng quyết định không vào → vẫn ghi, `taken = N`

## C. Trong lệnh
- [ ] Đặt SL và TP trên sàn ngay khi khớp
- [ ] Không dời stop xa hơn. Chỉ được dời về hòa vốn/kéo lời nếu đã ghi trong kế hoạch
- [ ] Không mở thêm lệnh cùng thị trường (quy tắc thêm vị thế chưa được kiểm chứng)
- [ ] Giữ qua đêm được, nhưng nhớ funding (BTC) / phí qua đêm (CFD trên XM)

## D. Sau lệnh / cuối ngày
- [ ] Điền phần kết quả: giờ và giá thoát, lý do thoát, pnl, phí, funding
- [ ] `followed_plan`: trả lời thật (Y/N), lý do vào `notes`
- [ ] Không sửa phần kế hoạch đã ghi
- [ ] Cuối tuần: menu → M → 3 (nhật ký thật) hoặc phím 4 (paper), đọc lại các lệnh N

## Luật cứng
1. Rủi ro tối đa mỗi lệnh 0.5% (giai đoạn kiểm chứng). Thua 3 lệnh liên tiếp → nghỉ hết ngày.
2. Tối đa 1–2 lệnh/ngày mỗi thị trường, ưu tiên 1.
3. Không ghi nhật ký = không vào lệnh.
