# Sổ tay học quant từ chính hệ thống này

Viết cho chủ dự án (bản 2, 2026-12-15): để học lại, nhớ, vận hành và tự kiểm chứng hệ thống khi không có Claude.
Mở đẹp nhất bằng menu **Quant Trading → phím K** (trang web có mục lục bên trái). Mở bằng Notepad vẫn đọc được.

> Cách đọc: mỗi mục đi theo thứ tự **Hiểu đơn giản → Công thức → Ví dụ bằng số → Nằm ở đâu trong code → Tự kiểm tra**.
> Công thức viết bằng chữ thường (không dùng ký hiệu LaTeX) nên đọc được ở mọi nơi. Phần vận hành hằng ngày (menu,
> checklist) nằm ở `HUONG_DAN.md` (phím H); file này giải thích *tại sao*.

Mục lục

1. Hệ thống làm gì và không làm gì
2. Từ điển thuật ngữ
3. Kiến thức thị trường: perpetual, mark price, funding, phí, thanh lý, R
4. Dữ liệu: nguồn, hợp đồng dữ liệu, holdout, kiểm tra chất lượng
5. Đường đi của một nghiên cứu
6. Toán: lợi suất, đuôi dày, dự báo volatility
7. Mô hình của Board: mùa vụ, Monte Carlo, xác suất chạm
8. Toán: backtest, chi phí, khối lượng, kỳ vọng
9. Thống kê kiểm chứng: t-stat, bootstrap, Holm, walk-forward, chấm điểm xác suất
10. **Đọc từng con số của hệ thống** (thế nào là thấp, bình thường, cao)
11. Dùng Board và paper journal để trade
12. Các lỗi thật đã gặp và bài học
13. Lệnh quan trọng
14. Kết quả 25 bài trong một trang
15. Lộ trình học tiếp và bài tập

---

## 1. Hệ thống làm gì và không làm gì

### Hiểu đơn giản
Hệ thống là một **phòng thí nghiệm**, không phải máy in tiền. Câu hỏi duy nhất của nó:

> Một ý tưởng trade có thật sự có lời **sau phí, trượt giá và funding**, hay chỉ trông đẹp trên backtest?

Kết quả "không có edge" là kết quả hợp lệ, và là kết quả hay gặp nhất. Một hệ thống dám nói "không" có giá trị hơn
một backtest đẹp, vì backtest đẹp rất dễ làm ra bằng cách thử nhiều lần hoặc vô tình nhìn trước tương lai.

### Edge là gì
- *Edge* = kỳ vọng lợi nhuận **sau mọi chi phí** lớn hơn 0.
- Và lớn đến mức **không giải thích được bằng may mắn**, sau khi đã tính đến việc mình đã thử bao nhiêu lần.

### Bốn phần của hệ thống

| phần | thư mục | làm gì |
|---|---|---|
| Dữ liệu | `lab/data/` | tải nến, funding, OI, sổ lệnh; kiểm tra chất lượng; lưu Parquet |
| Tín hiệu | `lab/signals/` | mỗi tín hiệu là một hàm thuần: nhận DataFrame, trả DataFrame |
| Backtest + kiểm định | `lab/backtest/`, `lab/validation/` | mô phỏng lệnh có chi phí, rồi kiểm định thống kê |
| Công cụ hằng ngày | `lab/live/` | Market State Board, báo cáo trước phiên, paper journal, menu |

Hệ thống **không** đặt lệnh thật và không có bot. Mọi quyết định trade là của bạn; Board chỉ **đo rủi ro**.

### Bảy luật bất di bất dịch và lý do

| luật | vì sao |
|---|---|
| Không look-ahead: tín hiệu tính đến hết nến t chỉ khớp ở giá mở nến t+1 | dùng thông tin tương lai là cách nhanh nhất tạo edge giả |
| `data/raw/` bất biến | luôn chạy lại được từ gốc; lỗi xử lý không phá dữ liệu |
| Thời gian luôn là UTC | giờ địa phương và giờ mùa hè làm lệch nến, lệch funding |
| Luôn tính phí, trượt giá, funding | phần lớn "edge" ở khung ngắn chết vì chi phí (bài 1–7) |
| Một hàm tín hiệu cho cả backtest và live | hai bản code sẽ lệch nhau; backtest không còn đo đúng cái bạn trade |
| Mọi lần chạy ghi vào `research/trials.csv` | thử 100 lần sẽ có vài lần "đẹp" do may; số lần thử phải được tính |
| Có test mới xong | code tài chính sai *im lặng*: vẫn chạy, vẫn ra số; chỉ test bắt được |

---

## 2. Từ điển thuật ngữ

| thuật ngữ | nghĩa ngắn |
|---|---|
| perpetual (perp) | hợp đồng tương lai không đáo hạn; giá bám giá spot nhờ funding |
| last price | giá khớp gần nhất trên sàn |
| mark price | giá "công bằng" sàn tính từ nhiều sàn spot; dùng để thanh lý |
| funding | khoản tiền long và short trả cho nhau ở mỗi mốc fundingTime |
| taker / maker | taker = lệnh khớp ngay (market), phí cao hơn; maker = lệnh chờ (limit), phí thấp hơn |
| slippage (trượt giá) | chênh lệch giữa giá muốn khớp và giá khớp thật |
| R | đơn vị rủi ro: 1R = số tiền mất nếu chạm stop theo kế hoạch |
| GROSS / NET | trước chi phí / sau chi phí |
| EV | expected value, kỳ vọng lãi mỗi lệnh (thường đo bằng R) |
| σ (sigma) | độ lệch chuẩn của lợi suất = "dao động bình thường" |
| volatility (vol) | mức dao động; thường đo bằng σ |
| ATR | average true range, biên độ trung bình của nến |
| look-ahead | dùng dữ liệu chưa có tại thời điểm ra quyết định |
| in-sample / out-of-sample | dữ liệu dùng để thiết kế / dữ liệu chưa dùng |
| holdout | phần dữ liệu khoá kín, chỉ mở một lần để đánh giá cuối |
| trial | một lần chạy backtest với một bộ tham số |
| p-value | xác suất thấy kết quả tốt cỡ này nếu thật ra không có edge |
| Monte Carlo | mô phỏng hàng nghìn đường giá ngẫu nhiên để đếm xác suất |
| calibration | xác suất dự báo có khớp tần suất thật không (nói 60% thì xảy ra ~60%) |
| quantile (phân vị) | mức mà x% số quan sát nằm dưới nó |

---

## 3. Kiến thức thị trường

### 3.1 Perpetual futures (BTCUSDT, Binance USDⓈ-M)
**Hiểu đơn giản:** bạn cược giá BTC lên hay xuống bằng tiền ký quỹ USDT, không cần mua BTC thật. Không có ngày đáo hạn.

```
Lãi/lỗ lệnh LONG  = qty × (giá ra − giá vào)
Lãi/lỗ lệnh SHORT = qty × (giá vào − giá ra)
```

**Ví dụ:** LONG 0.001 BTC ở 100,000, thoát ở 101,000 → lãi = 0.001 × 1,000 = 1 USDT (trước phí).

### 3.2 Last price và mark price
- **Last** = giá khớp cuối. Dùng để vào lệnh, ra lệnh, take-profit.
- **Mark** = giá công bằng tính từ index nhiều sàn spot. Dùng để **thanh lý**, và để kích hoạt stop nếu bạn chọn "Mark"
  khi đặt stop.
- Vì sao có hai giá: last có thể bị một lệnh lớn đẩy giật vài giây (râu nến). Mark mượt hơn, khó bị thao túng.
- Hệ thống mặc định stop kích hoạt theo mark (`stop_trigger = "mark"`), giống cách đặt stop thật. Hai chuỗi lưu riêng:
  `BTCUSDT_last_15m`, `BTCUSDT_mark_15m`.

### 3.3 Funding
**Hiểu đơn giản:** để giá perp không chạy quá xa giá spot, cứ mỗi mốc *fundingTime* một phía trả tiền cho phía kia.
Nếu nhiều người long (giá perp cao hơn spot), rate dương và **long trả cho short**.

```
Tiền funding mỗi mốc = rate × qty × mark_price
rate > 0: LONG trả, SHORT nhận
rate < 0: SHORT trả, LONG nhận
```

- Chỉ trả nếu bạn **đang giữ lệnh đúng lúc** fundingTime. Không giữ qua mốc thì không trả.
- BTC thường 8 giờ một lần, nhưng **không được giả định**: vàng XAUUSDT đo được 4 giờ. Hệ thống đọc `fundingTime`,
  `fundingRate` thật từ Binance.
- Trung vị BTC 2024–25: khoảng 0.0076% mỗi 8 giờ.

**Ví dụ:** LONG 0.01 BTC, mark 100,000, rate 0.01% → trả 0.0001 × 0.01 × 100,000 = 0.1 USDT mỗi mốc.
Giữ 3 ngày (9 mốc) → 0.9 USDT. Nhỏ với lệnh lớn, nhưng đáng kể khi stop hẹp (xem mục 8).

### 3.4 Phí và trượt giá
Theo `lab/live/board.py` (`COSTS`) và SPEC mục 9:

| khoản | giá trị | áp dụng khi |
|---|---|---|
| phí taker | 0.05% giá trị lệnh | vào lệnh market, stop |
| phí maker | 0.02% | take-profit bằng lệnh limit |
| trượt giá vào | 0.01% | vào lệnh market |
| trượt giá stop | max(0.02%, 0.1 × ATR15) | stop luôn khớp tệ hơn giá kích hoạt; thị trường càng nhanh trượt càng nhiều |

Phân biệt **giá kích hoạt** (trigger) và **giá khớp** (execution): stop đặt ở 99,000 không có nghĩa là khớp ở 99,000.
Khi giá rơi nhanh, lệnh market của stop có thể khớp ở 98,950.

### 3.5 Thanh lý (isolated margin, mức 1, mmr = 0.4%)
**Hiểu đơn giản:** nếu lỗ ăn gần hết tiền ký quỹ, sàn tự đóng lệnh. Giá đó là giá thanh lý.

```
Giá thanh lý LONG  = (F − M/q) / (1 − mmr)
Giá thanh lý SHORT = (F + M/q) / (1 + mmr)
F = giá vào, M = ký quỹ, q = khối lượng, mmr = 0.004
```

**Ví dụ:** LONG 0.01 BTC ở 100,000 (giá trị 1,000 USDT), ký quỹ 100 USDT (đòn bẩy 10x):
`(100,000 − 100/0.01) / 0.996 = 90,000 / 0.996 ≈ 90,361`. Giá giảm ~9.6% là mất lệnh.

- Luật an toàn của hệ thống: giá thanh lý phải xa hơn stop ít nhất 1 × ATR, nếu không thì lệnh bị từ chối (`liq_buffer_atr`).
- **Đòn bẩy không đổi rủi ro.** Rủi ro do khoảng cách stop và khối lượng quyết định. Đòn bẩy chỉ quyết định bạn phải để bao
  nhiêu tiền ký quỹ, và giá thanh lý gần hay xa.

### 3.6 R: đơn vị rủi ro
- 1R = số tiền mất nếu chạm stop **theo kế hoạch**.
- Mọi kết quả đo bằng **R NET** (sau phí). Lý do: so được lệnh to với lệnh nhỏ, và tách hai câu hỏi "chiến lược có lời
  không" với "mỗi lệnh cược bao nhiêu".
- Ví dụ: rủi ro 1 USDT mỗi lệnh. Lệnh thắng 1.8 USDT = +1.8R. Lệnh thua 1.16 USDT (stop cộng phí) = −1.16R.

---

## 4. Dữ liệu

### 4.1 Nguồn (tất cả miễn phí)

| dữ liệu | nguồn | code | ghi chú |
|---|---|---|---|
| nến last + mark 1m/15m/1h/4h/1d BTCUSDT | data.binance.vision + API công khai | `lab/data/download.py`, `binance.py` | 2021 → nay, file có checksum |
| funding (rate, time, mark) | API `/fapi/v1/fundingRate` | `lab/data/binance.py` | mark_price trống trước 2023-10-31 |
| open interest 5m | Binance Vision `metrics` | `research/article25/data.py` | OI = 0 ở 471 dòng là lỗi nguồn, coi như thiếu |
| aggTrades | Binance Vision | `lab/data/aggtrades.py` | dữ liệu thô đã xoá (34 GB), đặc trưng còn giữ |
| sổ lệnh L2 BTC | tự ghi qua websocket | `lab/data/l2_recorder.py` | chỉ khi máy bật; ngân sách 50 GB |
| OI, funding, thanh lý trực tiếp | API + websocket | `lab/data/derivs_collector.py` | luồng thanh lý chỉ là cận dưới |
| DVOL (vol ngụ ý của BTC) | Deribit API | `lab/data/deribit.py` | dùng trong σ của Board |
| QQQ ETF ngày | Yahoo | `lab/data/` | giá điều chỉnh split và cổ tức |
| ^NDX, ^GSPC ngày | Yahoo | `lab/data/indices.py` | thay cho NQ/ES (không có futures intraday miễn phí) |
| XAUUSD, QQQ 1h | Dukascopy | `research/foundation/dukascopy_export.py` | spot/CFD, không phải perp |
| lịch FOMC/CPI/NFP | trang chính thức | `research/calendar/` | cảnh báo sự kiện trên Board |

### 4.2 Hợp đồng dữ liệu (SPEC mục 3)
- Nến: index `open_time` (UTC), cột `open, high, low, close, volume`, thời gian tăng dần, không trùng.
- Funding: index `funding_time`, cột `rate, mark_price`.
- Luôn đọc qua `lab.data.store.load(name)`. Hàm này tự cắt bỏ holdout.
- `tests/test_contract.py` kiểm tra các file Parquet thật có đúng hợp đồng không.

### 4.3 Holdout
- **Hiểu đơn giản:** mọi dữ liệu bạn đã nhìn đều "bẩn", vì nó đã ảnh hưởng tới cách bạn thiết kế. Holdout là phần dữ liệu
  khoá lại, không ai được nhìn, để làm bài thi cuối cùng.
- Mốc: 12 tháng 2025-12-03 → 2026-12-02 bị khoá cho đến khi luật đã chốt.
- **Thực tế:** holdout đã mở một lần (2026-12-07) cho bài 13–14. Từ đó, dữ liệu sạch duy nhất của BTC là dữ liệu
  **tương lai** (sau 2026-12-08). Đó là lý do paper journal mấy tháng tới có giá trị: đó là mẫu chưa ai nhìn.

### 4.4 Kiểm tra chất lượng
- Gate 10 kiểm tra (`lab/data/gate.py`): schema, UTC, thiếu nến, trùng nến, OHLC hợp lệ, ngoại lai (z > 30), độ mới,
  lệch so với mark, đúng instrument, đủ lịch sử.
- Kết quả: HEALTHY / DEGRADED / STALE / INVALID. Board không hiện số khi STALE hoặc INVALID.
- Nguyên tắc: **báo cáo lỗi, không tự sửa**. Ví dụ: nến mark 2023-11-10 03:45 thiếu ngay trong file nguồn → ghi lại,
  đo ảnh hưởng (0 lệnh bị ảnh hưởng), không bịa giá.

---

## 5. Đường đi của một nghiên cứu

Mỗi bài `research/articleN/` đi đúng 6 bước:

1. **Giả thuyết** viết thành câu kiểm chứng được. Ví dụ: "lọc xu hướng D1 làm EV ngoài mẫu cao hơn".
2. **Khai báo trước** (`design.md`): dữ liệu, khoảng thời gian, luật, tham số, chỉ số, *luật quyết định*, số trial.
   Từ bài 21: băm SHA-256 file thiết kế vào `research/journal/prereg_registry.csv` *trước khi* có kết quả.
   Sửa thiết kế sau khi thấy kết quả = phá kiểm định.
3. **Code + test** (`tests/test_articleN.py`): test trên dữ liệu tự tạo có đáp án tính tay, và test look-ahead.
4. **Chạy một lần**, ghi trial vào `research/trials.csv`: thời gian UTC, trial_id, tham số, khoảng dữ liệu, hash dữ liệu,
   phí, GROSS và NET, kể cả lần chạy lỗi.
5. **Báo cáo** (`report.md`): kết luận theo đúng luật đã khai báo. Thứ gì ngoài luật ghi là "quan sát, chưa kiểm định".
6. **Tái lập**: chạy lại `run.py` phải ra đúng cùng con số.

### Vì sao phải cực đoan vậy: cần bao nhiêu lệnh?
Muốn phân biệt một edge nhỏ với may mắn, cần rất nhiều lệnh:

```
n cần = (t × σ / μ)²
μ = EV mỗi lệnh (R), σ = độ lệch chuẩn của R mỗi lệnh, t = mức t muốn đạt
```

**Ví dụ:** σ ≈ 2R (đo ở bài 2), edge μ = 0.1R, muốn t = 2 → n = (2 × 2 / 0.1)² = 40² = **1,600 lệnh**.
Dữ liệu ngoài mẫu chỉ có vài trăm lệnh. Vì vậy mỗi lần "thử thêm một biến thể" là thêm một cơ hội tìm ra edge giả.

---

## 6. Toán: lợi suất, đuôi dày, dự báo volatility

### 6.1 Lợi suất log
```
r_t = ln(P_t / P_(t−1))
Giá sau h nến: P_(t+h) = P_t × e^(r_1 + r_2 + ... + r_h)
```
- **Vì sao dùng log:** cộng được theo thời gian. Lợi suất 4 giờ = tổng 16 lợi suất 15 phút.
- **Ví dụ:** 100,000 → 101,000: r = ln(1.01) = 0.00995 ≈ 0.995%. Với biến động nhỏ, log return ≈ % thay đổi.

### 6.2 Đuôi dày và volatility clustering
- BTC 1h: biến động lớn hơn 5σ xảy ra **179 lần**; phân phối chuẩn dự đoán **0.02 lần**. Thị trường có những cú giật
  mà mô hình "chuông" coi là gần như không thể.
- Chỉ số đuôi Hill α ≈ 2.6–3.4: phương sai hữu hạn, nhưng moment bậc 4 có thể vô hạn.
- **Hướng gần như không đoán được** (lợi suất gần như không tự tương quan), nhưng **độ lớn thì đoán được**: |r| tự tương
  quan mạnh (ACF lag 1 khoảng 0.15–0.28). Hôm nay dao động mạnh thì mai nhiều khả năng cũng mạnh.
- Đây là lý do cả hệ thống xoay quanh **đo rủi ro**, không phải đoán hướng.

### 6.3 σ theo thời gian: căn bậc hai
```
σ_h = σ_1 × √h      (nếu các bước độc lập và cùng mức vol)
```
**Ví dụ:** σ 15 phút = 0.25% → σ 4 giờ (16 nến) ≈ 0.25% × 4 = 1.0%. Board không dùng công thức thô này mà cộng
phương sai từng nến theo mùa vụ (mục 7), vì 15 phút lúc Mỹ mở cửa dao động mạnh hơn nhiều so với 15 phút Chủ nhật đêm.

### 6.4 Các mô hình volatility (`lab/signals/volatility.py`)

**RW30: trung bình 30 ngày**
```
σ²_(t+1) = (r²_t + r²_(t−1) + ... + r²_(t−29)) / 30
```
Đơn giản, phản ứng chậm: một cú sốc hôm qua chỉ chiếm 1/30.

**EWMA (RiskMetrics), λ = 0.94**
```
σ²_(t+1) = λ × σ²_t + (1 − λ) × r²_t
```
Trọng số giảm dần theo thời gian, "nhớ" khoảng 11 ngày.
**Ví dụ:** hôm qua σ = 1% (σ² = 0.0001), hôm nay r = 3% (r² = 0.0009):
σ² mới = 0.94 × 0.0001 + 0.06 × 0.0009 = 0.000148 → σ ≈ 1.22%. Một ngày sốc kéo σ lên 22%.

**GARCH(1,1)**
```
σ²_(t+1) = ω + α × r²_t + β × σ²_t       với α + β < 1
Mức dài hạn = ω / (1 − α − β)
```
Giống EWMA nhưng có lực kéo về mức trung bình dài hạn. Tham số ước lượng bằng hợp lý cực đại (maximum likelihood).

**GJR-GARCH:** thêm `γ × r²_t` khi r_t < 0: tin xấu làm vol tăng nhiều hơn tin tốt (hay gặp ở cổ phiếu). NQ/ES dùng mô hình này (bài 15).

**HAR-RV**
```
RV_(t+1) = b0 + b_d × RV_ngày + b_w × RV_trung bình 5 ngày + b_m × RV_trung bình 22 ngày
```
Hồi quy vol hôm sau trên vol ngày / tuần / tháng: ba "nhóm người" với ba tầm nhìn. Thắng ở bài 8 và 19.
Board BTC dùng HAR + DVOL (vol ngụ ý từ quyền chọn Deribit).

**Realized variance (RV)** của một ngày = tổng r² của 96 nến 15 phút. Đây là "đáp án" để chấm dự báo.

### 6.5 Chấm dự báo volatility: QLIKE
```
q = RV thật / dự báo
QLIKE = q − ln(q) − 1        (≥ 0, bằng 0 khi dự báo đúng)
```
**Ví dụ:**
- Vol thật gấp đôi dự báo (q = 2): QLIKE = 2 − 0.693 − 1 = **0.307**.
- Vol thật bằng nửa dự báo (q = 0.5): QLIKE = 0.5 + 0.693 − 1 = **0.193**.

Đánh giá **thấp** rủi ro bị phạt nặng hơn, đúng với thực tế (đánh giá thấp rủi ro nguy hiểm hơn). QLIKE vẫn công bằng
khi RV là ước lượng có nhiễu (Patton 2011).

### 6.6 So hai mô hình: Diebold–Mariano
- d_t = loss mô hình A − loss mô hình B ở từng ngày.
- Kiểm định xem trung bình của d_t có khác 0 không.
- Sai số chuẩn tính bằng HAC (Newey–West) vì d_t của các ngày liền nhau tự tương quan.

---

## 7. Mô hình của Board: mùa vụ, Monte Carlo, xác suất chạm

Code: `lab/live/state.py`. Tên mô hình: **M0**.

### 7.1 Mùa vụ trong tuần
- 672 ô = 7 ngày × 96 nến 15 phút. Mỗi ô có một hệ số:
```
p_ô = trung bình r² trong ô đó / trung bình r² toàn bộ
```
- Ước lượng trên 365 ngày trước tháng hiện tại.
- Ví dụ: 13:30 UTC (Mỹ mở cửa) có p lớn hơn 1; Chủ nhật đêm có p nhỏ hơn 1.

### 7.2 Mức vol hiện tại
```
u_k = r²_k / p_k                    (bỏ mùa vụ ra khỏi lợi suất)
v_k = EWMA của u, λ_15 = 0.94^(1/96) (cùng bộ nhớ ~11 ngày như EWMA ngày)
Phương sai nến k = v_k × p_k
Phương sai cho h nến tới = tổng v × p trên h nến đó
```

### 7.3 Monte Carlo: Filtered Historical Simulation (FHS)
**Hiểu đơn giản:** lấy những "cú sốc" thật trong quá khứ, co giãn theo mức vol hiện tại, rồi ghép ngẫu nhiên thành
hàng nghìn đường giá tương lai.

1. Phần dư chuẩn hoá: `e_k = r_k / √(v_k × p_k)`. Nếu mô hình đúng, e có phương sai 1 nhưng **giữ đuôi dày thật**.
2. Mỗi bước của mỗi đường:
   - rút ngẫu nhiên một e* từ kho phần dư 365 ngày;
   - lợi suất `r = e* × √(v × p)`;
   - cập nhật vol: `v ← v × (λ + (1 − λ) × e*²)`. Cú sốc lớn làm vol tăng ngay trong đường mô phỏng.
3. **Dải giá** = phân vị 1/5/10/…/99% của các đường tại mỗi horizon.

### 7.4 Xác suất chạm stop trước (first passage)
- Với mỗi đường: tìm thời điểm đầu tiên giá chạm stop, thời điểm đầu tiên chạm target.
- Đếm tỷ lệ đường chạm stop trước, target trước, hoặc không chạm gì đến hết giờ.
- Dựa trên giá **đóng cửa** 15 phút, nên râu nến thật chạm nhiều hơn mô phỏng.
- Quan trọng: mô hình **không đoán hướng**, nên đây là xác suất của một lệnh **không có edge**.

### 7.5 Kiểm tra hiệu chỉnh (calibration)
- `z² = (lợi suất thật)² / σ² dự báo`, trung bình phải ≈ 1.
- Dải 80% phải chứa giá thật khoảng 80% số lần; tương tự với 90%, 98%.
- Kupiec: số lần vượt VaR 1% có thật sự khoảng 1% không (kiểm định nhị thức).

### 7.6 Sai số đã đo của Board (bài 22, năm 2025–26)

| con số | Board dự báo | thực tế |
|---|---|---|
| chạm ±1σ trước khi hết giờ | ~58% | ~40% |
| chạm −3σ trong 5 ngày | 0.4% | 5.0% |

Đuôi thật dày hơn mô hình nghĩ. **Đọc số của Board như mức tối thiểu của rủi ro**, không phải con số chính xác.

**M1: block bootstrap** (bài 21–22): rút cả khối liên tiếp (trung bình 288 nến = 3 ngày) để giữ phụ thuộc thời gian.
Chạm ±1σ chính xác hơn, nhưng không qua luật đã khai báo, nên Board giữ M0.

---

## 8. Toán: backtest, chi phí, khối lượng, kỳ vọng

### 8.1 Engine backtest (`lab/backtest/engine.py`)
Một setup = (thời điểm tín hiệu, hướng d = +1 long / −1 short, stop, tp). Trình tự:

1. **Khớp ở open nến t+1:** `F = O_(t+1) × (1 + d × slip_vào)`.
2. **Khối lượng theo rủi ro:** `q = (risk_frac × equity) / |F − stop|`. Ký quỹ = 5 × tiền rủi ro.
   Đòn bẩy = q × F / ký quỹ, là kết quả chứ không phải đầu vào.
3. **Tìm nến đầu tiên** chạm thanh lý / stop / TP. Cùng một nến chạm cả stop và TP → **tính stop** (trường hợp xấu
   nhất) và đánh dấu `ambiguous`. Hơn 5% lệnh mơ hồ thì SPEC bắt dùng nến 1 phút.
4. **Stop:** kích hoạt theo mark; khớp ở stop, hoặc ở open nếu nến mở đã vượt stop (gap); trừ trượt giá stop.
5. **TP:** lệnh limit, phí maker, không trượt.
6. **Funding:** cộng mọi sự kiện funding thật trong lúc giữ lệnh: `−d × rate × q × mark`.

### 8.2 Engine được kiểm tra thế nào (Tầng A, SPEC mục 6)
- Buy & hold phải khớp đúng thay đổi giá.
- 1,000 tín hiệu ngẫu nhiên phải cho EV ≈ −chi phí (không có edge thì chỉ mất phí).
- Tín hiệu cố ý nhìn `close[t+1]` phải bị `assert_no_lookahead` bắt: cắt dữ liệu ở nhiều điểm, quyết định trước điểm cắt
  không được đổi.
- Chuỗi giá tự tạo có đáp án tính tay phải khớp từng lệnh.
- Các ca khó: gap, stop và TP cùng nến, `liq_buffer`, funding đổi chu kỳ 8h → 4h.

### 8.3 Khối lượng lệnh
```
Tiền rủi ro = vốn × % rủi ro
q = tiền rủi ro / lỗ mỗi đơn vị (gồm phí)
```
**Ví dụ:** vốn 200 USDT, rủi ro 1% = 2 USDT. LONG ở 45,000, stop 44,550 (1%).
Lỗ mỗi BTC ≈ 450 × 1.16 (gồm phí, xem 8.4) ≈ 524 → q ≈ 2 / 524 ≈ 0.0038 BTC.
Binance chỉ cho khối lượng theo bước **0.001 BTC** và giá trị lệnh **tối thiểu 50 USDT**, nên size làm tròn xuống
0.003 BTC (giá trị ~135 USDT). Ví dụ chi tiết ở mục 10.10.

### 8.4 Máy tính chi phí của Board (`lab/live/board_calc.js`)
```
s = +1 (long) hoặc −1 (short), F = giá khớp vào, S' = giá khớp stop (đã trượt)
funding mỗi đơn vị = max(0, s × rate) × F × số mốc funding trong lúc giữ

lỗ mỗi đơn vị  = s × (F − S') + phí_vào × F + taker × S' + funding
lãi mỗi đơn vị = s × (TP − F) − phí_vào × F − maker × TP − funding

RR_net        = lãi / lỗ
p_hoà_vốn     = 1 / (1 + RR_net)       (tỷ lệ thắng tối thiểu để EV = 0)
```

**Ví dụ tính tay:** LONG, stop 1%, TP 2% (RR gross 2), giữ 24h, ATR15 = 0.31% giá:
- Chi phí khi thua (tính theo % giá): phí vào 0.05% + trượt vào 0.01% + phí stop 0.05% + trượt stop max(0.02%, 0.031%)
  + funding 3 × 0.0076% ≈ **0.164%**. Lỗ = 1% + 0.164% = 1.164%.
- Khi thắng: 2% − 0.05% − 0.01% − 0.02% − 0.023% ≈ 1.897%.
- RR_net = 1.897 / 1.164 ≈ **1.63**. p_hoà_vốn = 1 / 2.63 ≈ **38%**.

### 8.5 Bảng then chốt: stop càng hẹp, phí càng ăn R
Nguồn: `research/costs/stop_width.md` (LONG, 24h, thị trường bình thường):

| độ rộng stop | phí thêm khi dính stop | RR net (gross 1.5) | cần thắng | RR net (gross 2) | cần thắng |
|---|---|---|---|---|---|
| 0.25% | 0.65 R | 0.66 | 60% | 0.96 | 51% |
| 0.5% | 0.33 R | 0.98 | 51% | 1.35 | 43% |
| 0.75% | 0.22 R | 1.12 | 47% | 1.53 | 40% |
| 1% | 0.16 R | 1.20 | 45% | 1.63 | 38% |
| 2% | 0.08 R | 1.34 | 43% | 1.80 | 36% |
| 5% | 0.03 R | 1.43 | 41% | 1.92 | 34% |

Phí là % cố định của giá; stop hẹp thì 1R nhỏ, nên cùng số phí đó chiếm nhiều R hơn. Đây là lý do chính bài 1–7 (stop
sát, đòn bẩy ~30x) lỗ dù GROSS ≈ 0.

### 8.6 Kỳ vọng (EV)
```
EV (R) = p × RR_net − (1 − p) × 1        (nếu chỉ có hai kết cục: thắng hoặc thua)
```
**Ví dụ:** thắng 45%, RR_net 1.63 → EV = 0.45 × 1.63 − 0.55 = **+0.18R** mỗi lệnh.
Thắng 35% → EV = 0.35 × 1.63 − 0.65 = **−0.08R**: tỷ lệ thắng nghe ổn nhưng vẫn lỗ.

Lệnh có thoát theo thời gian (hết giờ giữ) có kết cục thứ ba, phải cộng thêm. Bài 25 quên điều này trong luật quyết
định (đã ghi trong báo cáo).

### 8.7 Chỉ số hiệu quả
- **Sharpe năm hoá** = trung bình lợi suất ngày / độ lệch chuẩn ngày × √365 (crypto giao dịch 365 ngày).
  Ví dụ: trung bình 0.1%/ngày, độ lệch 2% → 0.05 × 19.1 ≈ 0.96.
- **Max drawdown** = mức sụt lớn nhất từ đỉnh vốn. Ví dụ: vốn 100 → 120 → 90: drawdown = 90/120 − 1 = −25%.
- **Profit factor** = tổng lãi / tổng lỗ.
- **Kelly** (chỉ để hiểu, không dùng để chọn rủi ro): `f* = p − (1 − p) / RR`.
  Ví dụ p = 0.45, RR = 1.63 → f* = 0.45 − 0.337 ≈ 11% vốn mỗi lệnh. Vì p và RR chỉ là ước lượng có sai số, Kelly đầy đủ
  quá mạo hiểm; hệ thống dùng 0.25–0.5%.

---

## 9. Thống kê kiểm chứng

### 9.1 Ba tầng (SPEC mục 6)
- **A: backtest tính đúng chưa?** (test engine, mục 8.2)
- **B: kết quả có ý nghĩa thống kê không?** (t-stat, bootstrap, Holm)
- **C: còn đúng trên dữ liệu chưa dùng để thiết kế không?** (ngoài mẫu, walk-forward, holdout)

Paper trading chỉ kiểm tra **vận hành** và **kỹ năng của bạn**, không phải bằng chứng cho một luật đã backtest.

### 9.2 t-stat
```
t = R trung bình / (s / √n)
s = độ lệch chuẩn của R, n = số lệnh
```
**Ví dụ:** 100 lệnh, trung bình +0.1R, s = 2R → t = 0.1 / (2 / 10) = **0.5**: không nói lên gì.
Mốc tham chiếu là **t ≈ 3**, không phải 2 (Harvey, Liu & Zhu 2016), vì cả ngành đã thử hàng nghìn chiến lược.
t giả định các lệnh độc lập và đuôi không quá dày; với R của trading cả hai thường sai → dùng thêm bootstrap.

### 9.3 Sai số của tỷ lệ thắng
```
Sai số chuẩn = √(p × (1 − p) / n)
```
- n = 100, p = 50% → √(0.25/100) = **5%**. Tỷ lệ thắng 50% thật ra có thể là 40% hay 60%.
- **Khoảng tin cậy Wilson 95%** (tốt hơn công thức trên khi n nhỏ), z = 1.96:
```
tâm   = (p + z²/(2n)) / (1 + z²/n)
nửa   = z / (1 + z²/n) × √(p(1 − p)/n + z²/(4n²))
CI    = tâm ± nửa
```
**Ví dụ:** 45 thắng / 100 lệnh → CI ≈ **35.6% – 54.8%**. Nếu mức cần thắng là 38% thì CI vẫn chứa 38%: chưa chứng minh
được có edge, cần thêm lệnh.

### 9.4 Block bootstrap (`lab/validation/evaluate.py`)
**Hiểu đơn giản:** coi chính dữ liệu của mình là "vũ trụ", rút lại mẫu hàng nghìn lần để xem trung bình dao động bao nhiêu.

1. Rút lại có hoàn lại theo **khối liên tiếp** (5, 10, 20 lệnh hoặc ngày) để giữ phụ thuộc thời gian.
2. Lặp 2,000–10,000 lần → phân phối của trung bình.
3. Khoảng tin cậy 95% = phân vị 2.5% và 97.5%.
4. p một phía = tỷ lệ lần bootstrap có trung bình ≤ 0 (sau khi dời tâm).
5. Thử nhiều độ dài khối và báo **khoảng rộng nhất** (không chọn độ dài cho kết quả đẹp nhất).

### 9.5 Kiểm định nhiều lần: Holm
**Vấn đề:** làm 20 kiểm định ở mức 5%, dù không có gì thật, trung bình vẫn có 1 cái "có ý nghĩa".

```
Sắp p tăng dần: p(1) ≤ p(2) ≤ ... ≤ p(m)
p_adj(i) = max over j ≤ i của min(1, (m − j + 1) × p(j))
Bác bỏ khi p_adj < 0.05
```
Holm giữ xác suất có *ít nhất một* phát hiện giả ≤ 5%. Mạnh hơn Bonferroni (nhân tất cả với m) mà vẫn đúng.

**Ví dụ thật (bài 5):** absorption h = 1h có p thô 0.012. Có 8 kiểm định → nhân 8 → 0.096 → **không đạt**.
Thêm nữa: hiệu ứng +1.3 bps vẫn nhỏ hơn chi phí 12 bps.

### 9.6 Ngoài mẫu và walk-forward
- Chia dữ liệu theo **thời gian**, không bao giờ ngẫu nhiên: xáo trộn làm tương lai rò vào phần train.
- *Expanding walk-forward* (bài 25): fold 2023 train trên mọi thứ trước 2023, test 2023; fold 2024 train đến hết 2023,
  test 2024; và cứ thế.
- **Purging:** mẫu train có nhãn nhìn tới t + giờ giữ. Nếu t + giờ giữ vượt qua ngày bắt đầu fold test thì nhãn đã "thấy"
  dữ liệu test → bỏ mẫu đó.

### 9.7 Chấm điểm xác suất (bài 22, 25)
```
Log loss = −trung bình của [y × ln(p) + (1 − y) × ln(1 − p)]
Brier    = trung bình của (p − y)²
y = 1 nếu sự kiện xảy ra, 0 nếu không; p = xác suất dự báo
```
**Ví dụ log loss:** dự báo 90% mà sự kiện không xảy ra → −ln(0.1) = **2.30**. Dự báo 60% mà không xảy ra → −ln(0.4) =
**0.92**. Tự tin mà sai bị phạt rất nặng.

**Reliability:** chia dự báo thành 10 nhóm, so p trung bình với tần suất thật. Board M0 ở bài 25: dự báo 11.1%,
thực tế 11.8%.

### 9.8 Mô hình ML đã thử (bài 25)
- **Hồi quy logistic:** `P(y = 1 | x) = 1 / (1 + e^−(b0 + b·x))`, phạt L2, giải bằng phương pháp Newton:
```
b ← b − H⁻¹ × gradient
gradient = Xᵀ(p − y) + λb
H        = Xᵀ W X + λI,   W = p(1 − p)
```
- **Isotonic (PAV):** ánh xạ đơn điệu tăng từ dự báo cũ sang xác suất đã hiệu chỉnh; gộp các khối kề nhau vi phạm thứ tự
  thành trung bình của chúng.
- **Kết quả:** logistic với 10 đặc trưng **kém hơn** M0 (log loss 0.374 so với 0.362). Bài học: mô hình đơn giản
  (vol + mùa vụ + mô phỏng) khó thắng; momentum, funding, OI, taker không mang thêm thông tin về việc chạm stop hay
  target trước.

### 9.9 Chuỗi Markov trạng thái
```
P_ij = số lần đi từ trạng thái i sang j / số ngày ở i
Thời gian ở lại trung bình = 1 / (1 − P_ii)
```
Ví dụ: P_ii = 0.9 → trung bình ở lại 10 ngày. Kiểm định bậc 1 so với bậc 2 bằng G² (likelihood ratio).
BTC: bậc 1 bị bác bỏ, nghĩa là trạng thái hôm kia vẫn còn thông tin.

---

## 10. Đọc từng con số của hệ thống

Mục này đi qua **mọi con số** bạn sẽ thấy, theo thứ tự trên màn hình: con số đó là gì, thế nào là thấp / bình thường /
cao, và nên làm gì. Ví dụ dùng BTC quanh 45,000.

**Ba điều cần nhớ trước:**

1. Board **không đoán hướng**. Mọi xác suất trên Board là của một lệnh **không có edge** (giá đi ngẫu nhiên).
2. Các ngưỡng "thấp / cao" dưới đây là **mốc tham khảo để đọc số**, không phải luật trade đã kiểm chứng.
3. Số có cột **Confidence = Low** thì chỉ xem cho biết.

### 10.1 Dòng trên cùng: giá và nút Update price

| bạn thấy | là gì | đọc thế nào |
|---|---|---|
| `44,869.9` (số to) | giá đóng cửa nến 15 phút cuối lúc dựng Board | mọi dải giá bên dưới tính từ giá này |
| `live 45,158.6` | giá last ngay lúc bấm Update price | giá thật bây giờ |
| `mark 45,163.6` | mark price ngay lúc bấm | stop của bạn (nếu chọn Mark) và thanh lý dùng giá này |
| `0.64% since the board's price` | giá đã đi bao xa từ lúc dựng Board | nhỏ hơn σ 15m (bảng Expected move, dòng 15m): không sao. Lớn hơn σ 1h: dải giá đã cũ, bấm phím 1 dựng lại |
| giờ UTC và giờ Việt Nam | lúc dựng và nến cuối | trang tự mờ khi số cũ hơn **20 phút**: đừng dùng, dựng lại |

Last và mark thường chỉ lệch vài phần trăm của 1% (ví dụ 45,158.6 và 45,163.6 lệch 0.01%). Lệch lớn bất thường nghĩa là
thị trường đang giật; stop theo mark sẽ phản ứng khác với nến last bạn nhìn trên chart.

### 10.2 Khung trạng thái

| dòng | giá trị | nghĩa | làm gì |
|---|---|---|---|
| Data quality | **HEALTHY** | nến qua đủ 10 kiểm tra | dùng số bình thường |
| | **DEGRADED** (vàng) | dùng được nhưng có cảnh báo | đọc dòng cảnh báo vàng trước khi dùng |
| | **STALE** (đỏ) | dữ liệu quá cũ | trang không hiện số; đợi 15 phút, vẫn vậy thì kiểm tra mạng |
| | **INVALID** (đỏ) | dữ liệu hỏng | không dùng trang |
| Collector | open interest / funding / liquidations / order book (L2) | bộ thu dữ liệu nền | lỗi ở đây **không** làm sai số trên trang (số lấy từ nến); chỉ là dữ liệu nghiên cứu đang bị hụt. Xem M → 4 |
| Actual data time | giờ nến 15m cuối đã đóng | | cũ hơn 30 phút là có vấn đề |
| Model | M0 + tên mô hình σ | | "HAR + DVOL" là bình thường với BTC; "DVOL unavailable" nghĩa là đang dùng mô hình dự phòng |
| Tail risk | dòng vàng | cảnh báo đuôi đã kiểm chứng: cú rơi 3σ trong 3–5 ngày xảy ra **3–10 lần** nhiều hơn mô phỏng | đừng tin xác suất rủi ro cực đoan trên Board; luôn có stop |

### 10.3 Bốn ô lớn

**Typical move · next 4h: ±1.9%** (và next 24h)
- Là **1σ** của horizon đó: khoảng **2 trong 3 lần** giá kết thúc trong dải ghi bên dưới (ví dụ 44,010 – 45,746).
- Không phải mức giá sẽ đi tới, mà là **độ ồn bình thường**. So nó với khoảng cách stop của bạn (bảng Stop distance,
  mục 10.10).
- Con số này cao hay thấp so với thường lệ thì xem ô **Volatility regime** bên cạnh.

**Volatility regime**: vol ngày hiện tại so với 365 ngày qua.

| nhãn | phân vị | làm gì |
|---|---|---|
| Quiet | thấp hơn 75% số ngày (dưới phân vị 25) | bình thường; cẩn thận phá vỡ đột ngột sau giai đoạn yên |
| Normal | phân vị 25 – 75 | bình thường |
| Elevated | phân vị 75 – 95 | giảm khối lượng hoặc nới stop |
| Extreme | trên phân vị 95 | rủi ro ≤ 0.25% hoặc đứng ngoài |

**Recent move: FLAT 1d · DOWN 2w**
- Giá **đã** đi bao xa so với dao động bình thường trong 1 ngày / 2 tuần. z trên +1 = UP, dưới −1 = DOWN, còn lại FLAT.
- Đây là **chuyện đã xảy ra, không phải dự báo** (bài 17: 0/25 ô có thông tin dự báo).

### 10.4 Biểu đồ quạt (Price: last 5 days and 5,000 simulated paths)

- Bên trái: giá thật 5 ngày. Bên phải: 5,000 đường mô phỏng cho 5 ngày tới.
- Dải đậm nhất chứa **50%** số đường, rồi **80%**, **90%**, nhạt nhất **98%**. Đường đứt nét trắng là trung vị.
- 5 đường màu (path ~10%, ~25%, …) là ví dụ cho thấy giá đi zig-zag, có hồi. **Không có đường nào là dự báo.**
- **Đọc độ rộng, không đọc hướng.** Quạt gần như đối xứng vì mô hình không đoán hướng. Quạt càng xoè thì càng bất định.
- Ví dụ: mép dưới dải 90% sau 2 ngày ở 40,000 nghĩa là khoảng 5% số đường xuống thấp hơn 40,000 trong 2 ngày. Với đuôi
  thật dày hơn (dòng Tail risk), thực tế còn hay hơn thế.

### 10.5 Bảng Expected move by horizon

| cột | nghĩa | ví dụ (4h) |
|---|---|---|
| 1σ | dao động bình thường của horizon | ±1.93% |
| Likely range (68%) | dải giá kết thúc **2 trong 3 lần** | 44,010 – 45,746 |
| Wide range (95%) | dải kết thúc **19 trong 20 lần** (theo mô hình; đuôi thật dày hơn) | 43,167 – 46,640 |
| Touches +1σ / −1σ | xác suất giá **chạm** mức +1σ / −1σ **lúc nào đó** trước khi hết horizon | 30% / 33% |
| Confidence | độ tin của dòng đó, lấy từ kiểm tra mô hình | High / Medium / Low |

**"Kết thúc trong dải" khác "chạm".** Giá có thể chạm −1σ rồi quay về, nên xác suất chạm luôn cao hơn xác suất kết thúc
ngoài dải. Lý thuyết (bước ngẫu nhiên liên tục, không có xu hướng):

```
P(chạm một mức cách k × σ trong horizon) ≈ 2 × (1 − Φ(k))
k = 0.5 → ~62%     k = 1 → ~32%     k = 1.5 → ~13%     k = 2 → ~5%
Φ = hàm phân phối của phân phối chuẩn
```

Cột Touches trên Board là con số tốt hơn lý thuyết (vì có mùa vụ và đuôi thật), nhưng ở 24h trở lên nó **cao hơn thực tế
khoảng 15 điểm %** (bài 17, 22).

**Confidence** lấy mức tệ nhất trong các kiểm tra của horizon đó (mục 10.11):

| nhãn | nghĩa | dùng thế nào |
|---|---|---|
| High | mọi kiểm tra trong ngưỡng xanh | tin được |
| Medium | có kiểm tra ở ngưỡng vàng | dùng, nhưng nới biên an toàn |
| Low | có kiểm tra đỏ | chỉ tham khảo; thường gặp ở 24h–120h |

### 10.6 Where price may end (biểu đồ cột)
- Phân phối lợi suất sau 24h (hoặc 5 ngày) của 5,000 đường. Cột đỏ = thấp hơn giá hiện tại, xanh = cao hơn.
- "Higher than now in **46%** of paths": luôn quanh 50% vì mô hình không đoán hướng. 46% hay 53% **không** phải tín hiệu.
- Thông tin nằm ở **độ rộng**: cột trải tới ±10% nghĩa là một ngày có thể đi rất xa.

### 10.7 Momentum (how far price has already moved)
- Mỗi ô: lookback (4 giờ, 1 ngày, 3 ngày, 2 tuần, 3 tháng), trạng thái UP / FLAT / DOWN, và z.
- z = (giá đã đi) / (dao động bình thường của khung đó). |z| < 1: bình thường. |z| > 2: đã chạy rất xa so với thường lệ.
- Bảng bên dưới: "Price higher 4h later **51%** vs 51%": khi ở trạng thái này, tỷ lệ giá cao hơn sau 4h trong quá khứ là
  51%, so với 51% của mọi lúc. Chênh vài điểm % là **nhiễu**; bài 17 không tìm thấy ô nào có thông tin.

### 10.8 US events, next 7 days
- CPI, NFP, FOMC sắp tới, giờ UTC và giờ Việt Nam.
- Cột "BTC move vs normal, 15m / 4h": BTC dao động gấp bao nhiêu lần bình thường sau tin (2022–2025).

| tin | 15 phút đầu | 4 giờ sau |
|---|---|---|
| CPI | ×4.8 | ×1.7 |
| FOMC | ×4.0 | ×2.0 |
| NFP | ×2.0 | ×1.2 |

- Có tin trong 24h tới → Board hiện cảnh báo vàng. Lúc đó σ trên trang **nhỏ hơn thực tế**: nới stop, giảm khối lượng,
  hoặc không mở lệnh mới từ 15 phút trước đến 15 phút sau tin.

### 10.9 Cross-asset (tương quan)
- Tương quan lợi suất ngày, 30 và 90 ngày: +1 cùng chiều hoàn toàn, 0 không liên quan, −1 ngược chiều.

| độ lớn tương quan (bỏ dấu) | đọc là |
|---|---|
| dưới 0.2 | gần như không liên quan |
| 0.2 – 0.5 | liên quan vừa |
| trên 0.5 | liên quan mạnh: hai lệnh cùng chiều trên hai mã này gần như là **một lệnh gấp đôi** |

- "BTC beta on QQQ 1.03": QQQ đi 1% thì BTC trung bình đi ~1.03% cùng chiều (trong cửa sổ đó). Là mô tả quá khứ, không
  phải dự báo.

### 10.10 Trade plan: kết quả máy tính lệnh

Ô nhập: Side, Entry, Order (taker/maker), Stop, Target, Hold (giờ), Equity, Risk %, Leverage, Setup, Note.

| ô kết quả | là gì | thấp / bình thường / cao |
|---|---|---|
| **Plan valid / Not valid** | kế hoạch có hợp lệ không, kèm lý do | Not valid thì sửa trước, không copy được |
| Size | khối lượng BTC, làm tròn **xuống** bước 0.001 | nhỏ nhất 0.001 BTC |
| Notional | giá trị lệnh = size × giá | Binance đòi **tối thiểu 50 USDT** |
| Margin | ký quỹ = notional / leverage | không được lớn hơn vốn |
| Liquidation | giá thanh lý | phải xa hơn stop ít nhất 1 × ATR 15m, nếu không: hạ leverage |
| Loss at stop, all costs | tiền mất nếu chạm stop, gồm phí, trượt, funding | đây chính là **1R** thật; thường nhỏ hơn Equity × Risk% một chút do làm tròn size |
| Gain at target, net | tiền lãi nếu chạm target, sau phí | |
| Reward : risk, net | RR sau phí | dưới 1: kém. 1 – 1.5: cần thắng nhiều. **≥ 1.5** là mức checklist |
| Win rate needed | tỷ lệ thắng tối thiểu để hoà vốn (mục 8.4) | so với tỷ lệ thắng **thật lòng** bạn nghĩ setup này có |
| Stop distance | stop cách entry bao nhiêu σ của thời gian giữ | xem bảng dưới |
| Fees + funding | tổng chi phí nếu dính stop | chia cho Loss at stop: trên ~0.3R là stop quá hẹp |
| Stop first / Target first (sim.) | xác suất chạm stop trước / target trước nếu giá **đi ngẫu nhiên** | phần còn lại = không chạm gì đến hết giờ |

**Stop distance (σ) đọc thế nào:**

| stop cách | nghĩa | P(chạm) theo lý thuyết |
|---|---|---|
| dưới 0.5σ | rất hẹp: dao động bình thường gần như chắc quét | trên ~60% |
| 0.5 – 1σ | hẹp | ~30 – 60% |
| 1 – 2σ | bình thường cho lệnh giữ vài giờ – 1 ngày | ~5 – 30% |
| trên 2σ | rộng: ít bị nhiễu quét, nhưng size nhỏ | dưới ~5% |

**Đọc "Target first" so với "Win rate needed":**
- Target first (sim.) là tỷ lệ thắng của một lệnh **không có edge**.
- Target first ≈ Win rate needed → lệnh ngẫu nhiên chỉ hoà vốn. Setup của bạn phải thắng **rõ ràng nhiều hơn** mức đó.
- Target first thấp hơn nhiều so với Win rate needed → target quá xa hoặc giờ giữ quá ngắn; nhiều lệnh sẽ hết giờ mà không
  chạm gì.

**Ví dụ thật với tài khoản nhỏ** (giá 45,000, LONG, stop 1% = 44,550, target 2%, giữ 24h, vốn 200 USDT):
- Lỗ mỗi BTC gồm chi phí ≈ 450 + 4.5 (trượt vào) + 22.5 (phí vào) + 22.3 (phí stop) + 14 (trượt stop) + 10.3 (funding)
  ≈ **524 USDT**.
- Risk 1% = 2 USDT → size = 2 / 524 = 0.0038 → làm tròn xuống **0.003 BTC**, notional ≈ 135 USDT, 1R thật ≈ 1.57 USDT.
- Risk 0.5% = 1 USDT → size 0.0019 → làm tròn xuống **0.001 BTC**, notional ≈ 45 USDT **< 50** → **Not valid: notional
  below minimum 50**. Nghĩa là: với 200 USDT, stop 1% và rủi ro 0.5%, lệnh nhỏ nhất Binance cho phép đã quá lớn.
- Với paper trade, kết quả đo bằng R, nên có thể nhập Equity lớn hơn (ví dụ 1,000) để kế hoạch hợp lệ mà không đổi kết quả R.
  Với tiền thật, đây là giới hạn thật của tài khoản nhỏ.

### 10.11 Model checks (bảng thu gọn cuối trang)

| cột | đo gì | xanh (tốt) | vàng | đỏ |
|---|---|---|---|---|
| Size check z² | (lợi suất thật / σ dự báo)², trung bình | 0.90 – 1.10 | 0.80 – 1.25 | ngoài 0.80 – 1.25 |
| 80% band | % lần giá thật nằm trong dải 80% | lệch ≤ 3 điểm % | 3 – 6 | > 6 |
| 90% band | như trên cho dải 90% | lệch ≤ 2 | 2 – 4 | > 4 |
| 98% band | như trên cho dải 98% | lệch ≤ 1 | 1 – 2 | > 2 |
| Tail test p | Kupiec: số lần vượt mức lỗ 1% có đúng ~1% không | p > 0.05 | 0.01 – 0.05 | p < 0.01 |
| Touch sim / real | xác suất chạm ±1σ: mô phỏng so với thật | lệch ≤ 5 điểm % | 5 – 10 | > 10 |

z² < 1: Board đang **thổi phồng** rủi ro (an toàn). z² > 1: Board đang **đánh giá thấp** rủi ro (nguy hiểm hơn).

### 10.12 Báo cáo trước phiên (menu M → 1)

| con số | nghĩa | ngưỡng |
|---|---|---|
| Data OK / STALE | dữ liệu mới hay cũ | STALE (cũ hơn 30–45 phút): không dùng thị trường đó |
| Momentum ROC | % giá đã đi trong 130 / 65 / 14 / 2 ngày | |
| Momentum z | ROC / dao động bình thường của khung | z trên +0.5 hiện UP, dưới −0.5 hiện DOWN (chỉ để hiển thị, không phải luật) |
| Volatility sigma/ngày | dao động dự báo cho phiên tới (EWMA) | |
| Percentile | so với 2 năm của chính thị trường đó | dưới 20 = LOW, 20–80 = NORMAL, trên 80 = HIGH → rủi ro ≤ 0.25% |
| ATR(D1) | biên độ ngày trung bình 14 ngày | |
| Bảng mức giá, cột "in ATR(D1)" | mức giá cách giá hiện tại bao nhiêu ATR ngày | dưới 0.5: rất gần, có thể chạm trong ngày; trên 2: xa |

### 10.13 Kết quả paper trade (`paper_score.md`, phím 4)

| dòng | nghĩa | đọc thế nào |
|---|---|---|
| plans logged · closed · not filled · open | số kế hoạch đã ghi / đã đóng / limit không khớp / còn mở | chỉ "closed" được chấm |
| win rate (95% CI) · break-even needed | tỷ lệ thắng, khoảng tin cậy Wilson, mức cần thắng trung bình | **cả CI nằm trên break-even** mới là bằng chứng |
| mean net R (±) | R trung bình mỗi lệnh sau phí, ± là nửa khoảng tin cậy 95% | (mean − ±) > 0 mới đáng tin |
| total R · worst trade | tổng R và lệnh tệ nhất | lệnh tệ nhất dưới −1.5R: có trượt lớn hoặc không tôn trọng stop |
| MAE / MFE | MAE = lệnh đi ngược tối đa bao nhiêu R; MFE = đi thuận tối đa bao nhiêu R | MFE trung bình lớn mà kết quả nhỏ: target quá xa hoặc thoát sớm. MAE trung bình gần −1R: lệnh thường suýt chạm stop, đừng thu hẹp stop |
| board P(stop first) mean vs stop first in fact | Board dự báo so với thực tế | lệch > 10 điểm %: Board không hợp với setup của bạn |
| trades logged after an account limit | lệnh vào sau khi đã chạm giới hạn ngày/tuần | phải bằng 0 |
| bảng "by bucket" | như dòng trên, chia theo mức xác suất | cột "in fact" có CI; CI chứa "board mean" là khớp |
| expectancy · profit factor | R trung bình; tổng lãi / tổng lỗ | PF dưới 1: lỗ. 1 – 1.3: mỏng. Trên 1.5 (với ≥ 100 lệnh): tốt |
| average win / loss · max drawdown | lãi TB, lỗ TB (R), sụt tối đa (R) | drawdown 10R là bình thường kể cả với chiến lược có edge nhỏ |
| Cost sensitivity | kết quả GROSS, NET, NET với phí ×2, ×3 | còn dương ở phí ×2 thì edge chịu được trượt giá xấu |
| slippage per trade median | trượt giá trung vị, đơn vị R | trên ~0.05R: lệnh vào/ra đang chịu trượt lớn |
| Rule compliance | số lệnh đủ checklist, R khi đúng luật vs sai luật | đúng luật mà R tốt hơn: kỷ luật đang có giá trị |
| By setup / state / session | chia theo nhóm | **chỉ mô tả**: mỗi nhóm thường quá ít lệnh để kết luận |

**Cần bao nhiêu lệnh:**

| số lệnh đã đóng | nói được gì |
|---|---|
| dưới 30 | gần như không gì; chỉ kiểm tra bạn ghi chép đúng quy trình |
| 30 – 100 | xu hướng sơ bộ; CI tỷ lệ thắng còn rộng ±10–18 điểm % |
| 100 trở lên | bắt đầu kết luận; CI khoảng ±10 điểm % |

### 10.14 Sức khoẻ dữ liệu (menu M → 4 và M → 5)

| bạn thấy | nghĩa | làm gì |
|---|---|---|
| L2 / liquidation **STALE**, "process not running" | bộ thu đã dừng | Task Scheduler → chạy lại `QuantTrading-L2` / `QuantTrading-DerivsWS`, hoặc khởi động lại máy |
| DEGRADED trong 24 giờ sau khi máy tắt | phần dữ liệu lúc tắt máy bị mất | bình thường, tự hết |
| "storage: N days left" | ổ đĩa / ngân sách L2 50 GB sắp đầy | không xoá `data\raw`; chép `data\raw\binance_l2` ra ổ ngoài |
| "storage full" | bộ ghi L2 tự dừng (đúng thiết kế) | như trên |
| lag p50 trên 1000 ms (M → 5) | đồng hồ máy lệch | Settings → Time → Sync now |

---

## 11. Dùng Board và paper journal để trade

### 11.1 Board được dựng thế nào
```
Task Scheduler (mỗi 15 phút)             cửa sổ app Edge
  pythonw -m lab.live.board --auto  →    research/live/board/latest_BTC.html
     1 tải nến 15m mới                     - giá, dải giá 15m…120h, biểu đồ quạt
     2 kiểm tra chất lượng (gate)          - máy tính lệnh (board_calc.js)
     3 dựng mô hình → σ, M0, đường MC      - nút Update price (hỏi Binance ngay)
     4 ghi HTML (số + JS)                  - tự mờ nếu số cũ hơn 20 phút
```
Nút **Update price** chỉ lấy giá mới. Dải giá và xác suất vẫn là của lần dựng gần nhất; muốn tính lại ngay: menu phím 1.

### 11.2 Dùng các con số để ra quyết định
Board **không đoán hướng**. Nó trả lời ba câu: đặt stop bao xa, cần thắng bao nhiêu % mới có lời sau phí, khi nào nên
đứng ngoài.

1. **Typical move 4h** (ví dụ ±2.7%): khoảng giá thường đi trong 4 giờ. Stop gần hơn mức này nhiều sẽ dễ bị dao động
   bình thường quét. Đặt stop ở **chỗ setup sai**, thường không hẹp hơn 0.75–1% với BTC.
2. **Win rate needed:** sau khi nhập stop và TP, Board tính mức thắng tối thiểu (mục 8.4). Nếu bạn không tin setup của mình
   thắng nổi mức đó, đừng vào.
3. **P(stop first):** xác suất chạm stop trước nếu giá đi **ngẫu nhiên**. Nếu Board nói 62% chạm stop trước (tức ~38%
   chạm TP trước) và mức cần thắng cũng là 38%, thì một lệnh không có edge chỉ hoà vốn. **Edge phải đến từ setup của bạn.**
4. **Khối lượng:** rủi ro 0.25–0.5% vốn mỗi lệnh; máy tính tự ra qty (mục 8.3).
5. **Đứng ngoài hoặc giảm khối lượng khi:** Volatility regime Elevated/Extreme; có CPI/NFP/FOMC trong 24 giờ (σ trên Board
   lúc đó nhỏ hơn thực tế); đã −3R trong ngày hoặc đã 3 lệnh trong ngày.
6. **Momentum, Cross-asset:** chỉ là bối cảnh. Không ô nào qua kiểm định.

### 11.3 Paper journal (`lab/live/paper.py`)
1. Điền kế hoạch trên Board → **Copy plan** → menu **phím 2** trong 10 phút. Kế hoạch được ghi vào
   `research/journal/paper_journal.csv` **trước khi** biết kết quả.
2. Thoát sớm hoặc huỷ: **phím 3**.
3. **Phím 4** chấm bằng nến 1 phút thật: vào lệnh taker ở open phút kế tiếp, stop theo mark, TP maker, hết giờ thoát ở
   open, funding thật. Kết quả ở `research/journal/paper_score.md`.
4. Cần **≥ 100 lệnh** trước khi kết luận (sai số tỷ lệ thắng ~5%, mục 9.3).

### 11.4 Đọc `paper_score.md` sau ~100 lệnh
- **mean net R > 0** và **p < 0.05**: setup của bạn có edge.
- **followed plan ≥ 90%**: thấp hơn thì vấn đề là kỷ luật, không phải chiến lược.
- **Bảng P(stop first) by bucket:** Board nói 60% mà thực tế lệnh của bạn chạm stop trước 80% → đừng tin con số đó cho
  setup của bạn.
- Tính CI Wilson của tỷ lệ thắng (mục 9.3) và so với mức cần thắng trung bình.

---

## 12. Các lỗi thật đã gặp và bài học

| lỗi | phát hiện thế nào | bài học |
|---|---|---|
| so thời gian micro giây với nano giây → TP dùng mức giá tương lai | test look-ahead | đơn vị thời gian pandas phải thống nhất; test cắt dữ liệu bắt được |
| funding ở open nến vào lệnh bị tính dù lệnh khớp sau đó vài ms | kiểm toán 2026-12-14 | thêm `exec_delay` 1 phút; 77 trial ICT lệch tối đa 0.005 R, không đổi dấu |
| stop của bài 12 khớp đúng giá stop, không trượt | kiểm toán 2026-12-14 | trigger ≠ execution; thêm `STOP_SLIP` |
| EVT bài 21 nhân θ vào phân vị biên | sau khi chạy | lỗi trong thiết kế → ghi không hợp lệ, không "sửa rồi chạy lại"; làm lại ở bài 23 |
| đặc trưng tên `side` ghi đè cột LONG/SHORT | KeyError trước khi xem nhãn | đặt tên không trùng cột sẵn có; nếu chạy thì mọi lệnh thành SHORT |
| `fillna` khớp theo timestamp có ms → không lấy được mark thay thế | lệnh bị bỏ | so khớp thời gian sau khi `floor` |
| OI = 0 trong dữ liệu Binance | đặc trưng vô hạn | giá trị không thể có = lỗi nguồn; coi như thiếu và đếm |
| CI rỗng (không lệnh nào) đọc thành True | review sau khi chạy | điều kiện "CI > 0" phải đòi CI hữu hạn |

Mẫu số chung: **lỗi nguy hiểm nhất là lỗi im lặng**. Code vẫn chạy và ra số đẹp. Chỉ test có đáp án biết trước và kiểm
toán độc lập mới bắt được.

---

## 13. Lệnh quan trọng

### 13.1 Menu (icon con cua trên taskbar)

| phím | việc |
|---|---|
| 1 | Market State Board (dựng lại và mở) |
| 2 | Paper: ghi kế hoạch vừa copy từ Board |
| 3 | Paper: đóng hoặc huỷ một lệnh ngay |
| 4 | Paper: tính kết quả + chấm điểm |
| H | Hướng dẫn + checklist |
| K | Sổ tay này |
| M | Công cụ khác: báo cáo trước phiên, nhật ký lệnh thật, sức khoẻ collector, kiểm tra L2 hằng tuần |
| 0 | Thoát |

### 13.2 Dòng lệnh
Chạy trong thư mục dự án (PowerShell hoặc Git Bash), sau khi kích hoạt `.venv`:

| việc | lệnh |
|---|---|
| chạy toàn bộ test | `pytest -q` |
| một nhóm test | `pytest -q tests/test_board.py` |
| dựng Board ngay | `python -m lab.live.board` |
| mở sổ tay này | `python -m lab.live.study_page` |
| sức khoẻ collector | `python -m lab.data.collector_health` |
| coverage L2 | `python -m research.data_quality.l2_coverage` |
| tải / cập nhật nến | `python -m lab.data.download --symbol BTCUSDT --interval 1h --start 2021-01-01` |
| kiểm tra toàn bộ dữ liệu | `python -m research.data_quality.active_check` |
| chạy lại một bài | `python -m research.articleN.run` (N = 1, 8, 9, 12–25; bài 2–6 ở `research/legacy/`) |
| bảng chi phí theo stop | `python -m research.costs.stop_width` |
| vẽ lại icon | `python -m lab.live.icon` |
| xem trial | mở `research/trials.csv` (không bao giờ sửa tay) |
| đọc dữ liệu trong Python | `from lab.data.store import load; df = load("BTCUSDT_last_15m")` |
| git: xem thay đổi | `git status`, `git diff`, `git log --oneline -10` |

---

## 14. Kết quả 25 bài trong một trang

| bài | câu hỏi | kết luận |
|---|---|---|
| 1–4 | setup ICT FVG (lọc xu hướng, SL rộng, ETH/SOL, xác nhận bật) | không có edge; đóng hướng ICT |
| 5–6 | order flow theo nến / footprint / lệnh lớn | 0/18 luật có ý nghĩa; tất cả nhỏ hơn chi phí |
| 7 | value area + order flow | âm cả trước phí (lưu trữ) |
| 8 | dự báo volatility | **EWMA/HAR thắng trung bình 30 ngày** |
| 9 | momentum ngày theo GARCH | giảm drawdown, không tăng Sharpe có ý nghĩa |
| 10 | order flow để chọn giờ khớp | tệ hơn vào ngay |
| 11 | luật chu kỳ xu hướng H4 | không đạt (lưu trữ) |
| 12 | momentum ngày + rủi ro 2% | NQ/ES không có edge; BTC p 0.087 |
| 13 | momentum nhiều khung + cấu trúc | 0/12 đạt; holdout cũng không |
| 14 | liquidity breakout / absorption | 0/18 đạt; bước L2 thiếu dữ liệu |
| 15 | so sánh 7 mô hình volatility | BTC giữ EWMA; NQ/ES dùng GJR-GARCH |
| 16 | quản lý rủi ro theo vol (H1-R) | chờ duyệt |
| 17–18 | Market State Board cho BTC, QQQ, vàng | σ theo mùa vụ thắng; Monte Carlo tin được ~4h |
| 19 | HAR + DVOL cho σ | thắng → Board BTC dùng HAR + DVOL |
| 20–23 | co giãn MC, EVT, block bootstrap | giữ M0; đo được sai số của Board |
| 24 | order flow bookTicker | bản nháp, chưa chạy |
| 25 | ML đánh giá kế hoạch | logistic kém M0 → bị loại |

Tổng: 374 trial, đều trong `research/trials.csv`. Bài 1–14 đã được kiểm toán lại ngày 2026-12-15: mọi con số tái tạo
được, không kết luận nào đổi (`research/audit_1_14/report.md`). Không chiến lược đoán hướng giá nào qua kiểm định.
Những gì có giá trị là **đo rủi ro** (volatility, dải giá, chi phí) và **một quy trình không tự lừa mình**.

---

## 15. Lộ trình học tiếp và bài tập

### 15.1 Lộ trình
1. **Xác suất:** biến ngẫu nhiên, kỳ vọng, phương sai, luật số lớn, định lý giới hạn trung tâm. Vì sao sai số chuẩn giảm
   theo 1/√n (mục 5, 9.3).
2. **Thống kê:** kiểm định giả thuyết, p-value, khoảng tin cậy, bootstrap (Efron), kiểm định nhiều lần (Holm, FDR).
3. **Chuỗi thời gian:** tự tương quan, tính dừng, ARCH/GARCH (MIT 18.S096 phần volatility), HAR (Corsi 2009).
4. **Mô phỏng:** Monte Carlo, FHS, block bootstrap (Politis–Romano 1994).
5. **Đánh giá dự báo:** QLIKE (Patton 2011), Diebold–Mariano, log loss, Brier, calibration.
6. **Chống overfitting:** Bailey & López de Prado (Deflated Sharpe, Probability of Backtest Overfitting); Harvey, Liu &
   Zhu (2016).
7. **Microstructure:** sổ lệnh, OFI (Cont, Kukanov, Stoikov 2014), spread, impact; dùng dữ liệu L2 đang tự ghi.

### 15.2 Bài tập (có đáp án để tự kiểm)
1. LONG ở 100,000, stop 0.5%, TP 1% (RR gross 2), giữ 24h, ATR15 = 0.31%. Tính RR_net và mức cần thắng.
   *Đáp án: chi phí khi thua ≈ 0.164% → lỗ 0.664%; thắng ≈ 1% − 0.103% = 0.897%; RR_net ≈ 1.35; cần thắng ≈ 43%
   (khớp bảng mục 8.5).*
2. LONG 0.02 BTC ở 80,000 với ký quỹ 200 USDT. Giá thanh lý?
   *Đáp án: (80,000 − 200/0.02) / 0.996 = 70,000 / 0.996 ≈ 70,281.*
3. EWMA: σ hôm qua 2%, lợi suất hôm nay −5%. σ mới?
   *Đáp án: 0.94 × 0.0004 + 0.06 × 0.0025 = 0.000526 → σ ≈ 2.29%.*
4. 60 lệnh, trung bình +0.2R, độ lệch chuẩn 1.5R. t bằng bao nhiêu, đã đủ chưa?
   *Đáp án: t = 0.2 / (1.5 / √60) = 0.2 / 0.194 ≈ 1.03. Chưa đủ (cần ≈ 3).*
5. 5 kiểm định có p = 0.004, 0.02, 0.03, 0.2, 0.5. Cái nào qua Holm ở 5%?
   *Đáp án: p_adj = 0.02, 0.08, 0.09, 0.4, 0.5 → chỉ cái đầu qua.*
6. Trên repo: đọc `tests/test_backtest.py`, chọn một test, đổi một con số trong engine (trên nhánh nháp) và xem test nào đỏ.
7. Chạy `python -m research.article8.run` và giải thích vì sao HAR có QLIKE thấp hơn RW30.
8. Sau 100 lệnh paper: tính CI Wilson của tỷ lệ thắng, so với mức cần thắng trung bình trong `paper_score.md`.
