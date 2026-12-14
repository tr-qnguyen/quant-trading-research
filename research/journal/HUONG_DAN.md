# Hướng dẫn + checklist

Mọi thứ mở từ **một file: `Trading.cmd` trên Desktop**.
| Phím | Làm gì |
|---|---|
| 1 | Báo cáo trước phiên (mở trình duyệt) |
| 2 | Mở nhật ký lệnh (Excel) |
| 3 | Chấm điểm nhật ký |
| 4 | Mở file hướng dẫn + checklist này |
| 5 | Kiểm tra bộ ghi L2 còn chạy không |
| 0 | Thoát |

Mục đích: kiểm chứng **kỹ năng đọc thị trường của bạn** (phần luật lập trình không bắt được) bằng số liệu thật.
Cần khoảng **100 lệnh đã đóng** mới kết luận được. Trước đó, mọi con số chỉ để tham khảo.

---

## 1. Báo cáo trước phiên (phần mềm)

**Chạy:** mở `Trading.cmd` trên Desktop → phím **1**. Sau 10–30 giây, trình duyệt mở báo cáo.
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

**Chấm điểm:** `Trading.cmd` → phím **3**. Kết quả hiện ra và được lưu ở `research\journal\score.md`:
- **mean net R:** lãi trung bình mỗi lệnh tính theo R, sau phí và funding. Đây là con số quan trọng nhất, quan trọng hơn win rate.
- **p:** xác suất thấy kết quả này nếu bạn thật ra không có lợi thế. Dưới 0.05 với ≥ 100 lệnh mới có ý nghĩa.
- **followed plan %:** dưới khoảng 90% nghĩa là vấn đề nằm ở kỷ luật, không phải ở chiến lược.

---

## 3. Lịch trình 3 tháng
- Mỗi ngày giao dịch: checklist bên dưới.
- Mỗi tuần: chạy chấm điểm, đọc lại các lệnh `followed_plan = N`.
- Khoảng tháng 3/2027:
  - ~100 lệnh nhật ký, và ~3 tháng dữ liệu L2 tự ghi.
  - Hai bài test thật: kỹ năng của bạn (nhật ký) và heatmap theo luật (L2).
  - Rủi ro thật trong giai đoạn này: **0.25–0.5% mỗi lệnh**, hoặc chỉ paper.

---

## 4. Checklist mỗi phiên (in ra hoặc mở cạnh màn hình)

## A. Trước phiên (10 phút)
- [ ] Bộ ghi L2 đang chạy (cửa sổ thu nhỏ còn trên taskbar; file giờ hiện tại đang lớn dần)
- [ ] `Trading.cmd` → 1; mọi thị trường định giao dịch đều **Data OK** (không STALE)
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
- [ ] Cuối tuần: `Trading.cmd` → 3, đọc lại các lệnh N

## Luật cứng
1. Rủi ro tối đa mỗi lệnh 0.5% (giai đoạn kiểm chứng). Thua 3 lệnh liên tiếp → nghỉ hết ngày.
2. Tối đa 1–2 lệnh/ngày mỗi thị trường, ưu tiên 1.
3. Không ghi nhật ký = không vào lệnh.
