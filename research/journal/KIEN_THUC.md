# Sổ tay học quant từ chính hệ thống này

Viết 2026-12-15 cho chủ dự án: một file để học lại, nhớ, vận hành và tự kiểm chứng hệ thống khi không có Claude.
Đọc theo thứ tự. Mỗi phần có: **ý tưởng → công thức → nằm ở đâu trong code → lệnh để tự kiểm tra**.
Vận hành hằng ngày (menu, checklist, nhật ký) ở `HUONG_DAN.md`; file này giải thích *tại sao*.

Mục lục
1. Hệ thống làm gì (và không làm gì)
2. Kiến thức thị trường cần biết: perpetual, funding, mark price, thanh lý, phí
3. Dữ liệu: nguồn, hợp đồng dữ liệu, holdout
4. Đường đi của một nghiên cứu: từ ý tưởng đến kết luận
5. Toán: lợi suất, volatility, Monte Carlo, xác suất chạm
6. Toán: backtest, chi phí, sizing, thanh lý
7. Thống kê kiểm chứng: t-stat, bootstrap, Holm, walk-forward, điểm số xác suất
8. Market State Board và paper journal hoạt động thế nào
9. Các lỗi thật đã gặp và bài học
10. Lệnh quan trọng
11. Kết quả 25 bài trong một trang
12. Lộ trình học tiếp

---

## 1. Hệ thống làm gì (và không làm gì)

Mục tiêu (SPEC dòng đầu): **chứng minh một chiến lược CÓ hoặc KHÔNG có edge bằng dữ liệu đáng tin**, không phải
tạo backtest đẹp. Kết quả âm là kết quả hợp lệ.

- *Edge* = kỳ vọng lợi nhuận **sau mọi chi phí** lớn hơn 0, và lớn đến mức không thể giải thích bằng may mắn sau khi
  đã tính số lần thử.
- Hệ thống gồm 4 phần:
  1. `lab/data/`: tải dữ liệu, kiểm tra chất lượng, lưu Parquet.
  2. `lab/signals/`: tín hiệu, mỗi tín hiệu là một hàm thuần (nhận DataFrame, trả DataFrame).
  3. `lab/backtest/` + `lab/validation/`: mô phỏng lệnh có chi phí, rồi kiểm định thống kê.
  4. `lab/live/`: công cụ dùng hằng ngày: Market State Board, báo cáo trước phiên, paper journal, collector dữ liệu.
- Hệ thống **không** đặt lệnh thật. Không có bot. Mọi quyết định trade là của bạn; Board chỉ đo rủi ro.

Bảy luật bất di bất dịch (CLAUDE.md) và lý do của từng luật:

| luật | lý do |
|---|---|
| Không look-ahead: tín hiệu đến hết nến t chỉ khớp ở open t+1 | dùng thông tin tương lai là cách nhanh nhất tạo ra edge giả |
| `data/raw/` bất biến | luôn chạy lại được từ gốc; lỗi xử lý không phá dữ liệu |
| Thời gian là UTC | giờ địa phương và DST làm lệch nến, lệch funding |
| Luôn tính phí, trượt giá, funding | phần lớn "edge" ở khung ngắn chết vì chi phí (bài 1–7) |
| Một hàm tín hiệu cho backtest và live | hai bản code sẽ khác nhau; backtest không còn đo đúng cái bạn trade |
| Mọi lần chạy ghi vào `trials.csv` | thử 100 lần sẽ có vài lần "đẹp" do may; số lần thử phải được tính |
| Có test mới xong | code tài chính sai im lặng; chỉ test mới bắt được |

## 2. Kiến thức thị trường

**Perpetual futures (BTCUSDT USDⓈ-M).** Hợp đồng không đáo hạn, ký quỹ bằng USDT. Lãi/lỗ = qty × (giá ra − giá vào)
cho lệnh long (đổi dấu cho short).

**Last price vs mark price.**
- *Last* = giá khớp cuối cùng. Dùng cho vào/ra lệnh và take-profit.
- *Mark* = giá "công bằng" sàn tính từ index nhiều sàn spot. Dùng cho thanh lý, và cho stop nếu bạn chọn "Mark" khi đặt.
- Hệ thống mặc định stop theo mark (`stop_trigger = "mark"`), giống cách bạn đặt stop thật.
- Hai chuỗi lưu riêng: `BTCUSDT_last_15m`, `BTCUSDT_mark_15m`.

**Funding.** Cứ mỗi *fundingTime* (BTC thường 8 giờ, nhưng **không được giả định**: vàng XAUUSDT đo được 4 giờ):
- người giữ vị thế tại đúng thời điểm đó trả hoặc nhận `rate × qty × mark_price`;
- rate > 0: long trả cho short.
- Hệ thống đọc `fundingTime`, `fundingRate` thật từ Binance. Không giữ lệnh qua mốc → không trả.
- Trung vị BTC 2024–25: khoảng 0.0076% mỗi 8 giờ (`research/costs/stop_width.md`).

**Phí và trượt giá** (`lab/live/board.py` `COSTS`, SPEC §9):

| khoản | giá trị | khi nào |
|---|---|---|
| taker | 0.05% | lệnh market: vào lệnh, stop |
| maker | 0.02% | lệnh limit: take-profit |
| trượt giá vào | 0.01% | vào lệnh market |
| trượt giá stop | max(0.02% × giá, 0.1 × ATR15) | stop luôn khớp tệ hơn giá kích hoạt; biến động càng lớn trượt càng nhiều |

**Thanh lý (isolated, tier 1, mmr = 0.4%).** Với ký quỹ M, khối lượng q, giá vào F:

$$P_{liq}^{long} = \frac{F - M/q}{1 - mmr}, \qquad P_{liq}^{short} = \frac{F + M/q}{1 + mmr}$$

Luật an toàn của hệ thống: giá thanh lý phải xa hơn stop ít nhất 1 × ATR, nếu không thì lệnh bị từ chối
(`liq_buffer_atr`). Đòn bẩy chỉ quyết định ký quỹ, **không** đổi rủi ro: rủi ro do khoảng cách stop và qty quyết định.

**R (đơn vị rủi ro).** 1R = số tiền mất nếu stop chạm *theo kế hoạch*. Mọi kết quả trong hệ thống đo bằng R NET (sau
phí). Lý do: so được lệnh to với lệnh nhỏ, và tách "chiến lược có lời không" khỏi "đặt cược bao nhiêu".

## 3. Dữ liệu

### Nguồn (tất cả miễn phí)

| dữ liệu | nguồn | code | ghi chú |
|---|---|---|---|
| nến last + mark 1m/15m/1h/4h/1d BTCUSDT | data.binance.vision (file tháng/ngày có checksum) + API công khai | `lab/data/download.py`, `binance.py` | 2021 → nay |
| funding (rate, time, mark) | API `/fapi/v1/fundingRate` | `lab/data/binance.py` | mark_price trống trước 2023-10-31 (API không có) |
| open interest 5m, metrics | Binance Vision `metrics` | `research/article25/data.py` | OI = 0 ở 471 dòng là lỗi nguồn → coi như thiếu |
| aggTrades (taker mua/bán) | Binance Vision | `lab/data/aggtrades.py` | thô đã xoá (34 GB), đặc trưng còn giữ |
| sổ lệnh L2 BTC | tự ghi qua websocket | `lab/data/l2_recorder.py` | chỉ khi máy bật; ngân sách 50 GB |
| OI, funding, thanh lý trực tiếp | API + websocket | `lab/data/derivs_collector.py` | luồng thanh lý chỉ là cận dưới (1 lệnh/symbol/giây) |
| DVOL (implied vol BTC) | Deribit API | `lab/data/deribit.py` | dùng trong σ HAR + DVOL của Board |
| QQQ ETF ngày | Yahoo chart API | `lab/data/` | giá split, split+cổ tức, giá thật |
| ^NDX, ^GSPC ngày | Yahoo | `lab/data/indices.py` | proxy cho NQ/ES (không có futures intraday miễn phí) |
| XAUUSD, QQQ 1h dài | Dukascopy | `research/foundation/dukascopy_export.py` | spot/CFD, không phải perp |
| lịch FOMC/CPI/NFP | trang chính thức | `research/calendar/` | cảnh báo sự kiện trên Board |

### Hợp đồng dữ liệu (SPEC §3)
- Nến: index `open_time` UTC, cột `open, high, low, close, volume`, tăng dần, không trùng.
- Funding: index `funding_time`, cột `rate, mark_price`.
- Đọc dữ liệu luôn qua `lab.data.store.load(name)`; mặc định cắt holdout.
- Kiểm tra: `tests/test_contract.py` chạy trên file Parquet thật.

### Holdout
- 12 tháng cuối tính từ ngày tải đầu tiên (mốc **2025-12-03**) bị khoá: không vẽ, không thống kê, không backtest
  cho đến khi luật đã chốt.
- Lý do: mọi dữ liệu bạn đã nhìn đều "bẩn" vì nó đã ảnh hưởng thiết kế. Holdout là dữ liệu duy nhất còn sạch.
- **Thực tế:** holdout đã mở một lần (2026-12-07) cho bài 13–14. Từ đó, dữ liệu sạch duy nhất của BTC là dữ liệu
  *tương lai* (sau 2026-12-08). Vì vậy paper journal mấy tháng tới có giá trị: đó là mẫu chưa ai nhìn.

### Kiểm tra chất lượng
- Gate 10 kiểm tra (`lab/data/gate.py`): schema, UTC, thiếu nến, trùng, OHLC hợp lệ, ngoại lai z > 30, độ mới,
  lệch so với mark, instrument, đủ lịch sử.
- Trạng thái HEALTHY / DEGRADED / STALE / INVALID. Board không hiện số khi STALE/INVALID.
- Nguyên tắc: **báo cáo lỗi, không tự sửa**. Ví dụ: nến mark 2023-11-10 03:45 thiếu ngay trong file nguồn → ghi lại,
  đo ảnh hưởng (0 lệnh bị ảnh hưởng), không bịa giá.

## 4. Đường đi của một nghiên cứu

Mỗi bài `research/articleN/` theo đúng trình tự này:

1. **Giả thuyết** viết thành câu kiểm chứng được. Ví dụ: "lọc xu hướng D1 làm EV ngoài mẫu cao hơn".
2. **Khai báo trước** (`design.md`): dữ liệu, khoảng thời gian, luật, tham số, chỉ số, *luật quyết định*, số trial.
   Từ bài 21 trở đi: băm SHA-256 file thiết kế, ghi vào `research/journal/prereg_registry.csv` *trước khi* có kết quả.
   Sửa thiết kế sau khi thấy kết quả = làm hỏng kiểm định.
3. **Code + test** (`tests/test_articleN.py`): test trên dữ liệu tự tạo có đáp án tính tay, test look-ahead.
4. **Chạy một lần**, ghi trial vào `research/trials.csv` (thời gian UTC, trial_id, tham số, khoảng dữ liệu, hash dữ liệu,
   phí, GROSS và NET, cả lần chạy lỗi).
5. **Báo cáo** (`report.md`): kết quả theo luật đã khai báo; mọi thứ ngoài luật ghi là "quan sát, không kiểm định".
6. **Tái lập:** `run.py` chạy lại phải ra đúng cùng con số (bài 1–4 so từng lệnh với trade log đã lưu).

Tại sao cực đoan vậy? Với độ lệch chuẩn R khoảng 2 (bài 2), muốn phát hiện EV 0.1R ở t = 2 cần
$n = (t \cdot \sigma / \mu)^2 = (2 \cdot 2 / 0.1)^2 = 1600$ lệnh. Dữ liệu chỉ có vài trăm lệnh ngoài mẫu. Vì vậy mỗi
lần "thử thêm một biến thể" làm tăng mạnh khả năng tìm thấy edge giả.

## 5. Toán: lợi suất, volatility, Monte Carlo

### Lợi suất log
$r_t = \ln(P_t / P_{t-1})$. Cộng được theo thời gian: lợi suất 4 giờ = tổng 16 lợi suất 15 phút.
Giá sau h nến: $P_{t+h} = P_t \, e^{\sum r}$. Board dùng log return ở mọi nơi.

### Đuôi dày và volatility clustering (bài module 2)
- BTC 1h: biến động > 5σ xảy ra 179 lần; phân phối chuẩn dự đoán 0.02 lần.
- Chỉ số đuôi Hill α ≈ 2.6–3.4: phương sai hữu hạn, nhưng moment bậc 4 có thể không.
- Lợi suất gần như **không tự tương quan** (không đoán được hướng), nhưng $|r|$ tự tương quan mạnh (ACF lag 1 0.15–0.28):
  biến động đoán được, hướng thì không. Đây là lý do cả hệ thống xoay quanh **đo rủi ro**, không phải đoán hướng.

### Ước lượng volatility (`lab/signals/volatility.py`)
| mô hình | công thức | ý nghĩa |
|---|---|---|
| RW30 | $\hat\sigma^2_{t+1} = \frac{1}{30}\sum_{i=0}^{29} r_{t-i}^2$ | trung bình 30 ngày, phản ứng chậm |
| EWMA (RiskMetrics) | $\hat\sigma^2_{t+1} = \lambda\hat\sigma^2_t + (1-\lambda) r_t^2$, λ = 0.94 | trọng số giảm dần, nhớ ~11 ngày |
| GARCH(1,1) | $\sigma^2_{t+1} = \omega + \alpha r_t^2 + \beta\sigma^2_t$, α+β < 1 | quay về mức dài hạn $\omega/(1-\alpha-\beta)$; ước lượng bằng hợp lý cực đại |
| GJR-GARCH | thêm $\gamma r_t^2 \mathbb{1}[r_t<0]$ | tin xấu làm vol tăng nhiều hơn (cổ phiếu) |
| HAR-RV | $RV_{t+1} = b_0 + b_d RV_t + b_w \overline{RV}_{5} + b_m \overline{RV}_{22}$ | hồi quy trên vol thực hiện ngày/tuần/tháng; thắng ở bài 8 và 19 |

*Realized variance* RV của một ngày = tổng $r^2$ của 96 nến 15 phút: "đáp án" để chấm dự báo.

**Chấm dự báo volatility: QLIKE.** Với q = RV / dự báo:
$$\text{QLIKE} = q - \ln q - 1 \ge 0$$
Bằng 0 khi dự báo đúng. Phạt dự báo *thấp* nặng hơn dự báo cao (đánh giá thấp rủi ro nguy hiểm hơn).
QLIKE vẫn công bằng khi RV là ước lượng có nhiễu (Patton 2011).

**So sánh hai mô hình: Diebold–Mariano.** $d_t$ = chênh lệch loss. Kiểm định trung bình của $d_t$ khác 0, với sai số
chuẩn HAC (Newey–West) vì $d_t$ tự tương quan.

### Mô hình M0 của Board (`lab/live/state.py`)
1. **Mùa vụ trong tuần:** 672 ô (7 ngày × 96 nến 15 phút). Với mỗi ô, $p_{slot} = \overline{r^2}_{slot} / \overline{r^2}$,
   ước lượng trên 365 ngày trước tháng hiện tại. Ví dụ: 13:30 UTC (giờ Mỹ mở) có p lớn, Chủ nhật đêm có p nhỏ.
2. **Mức vol hiện tại:** $u_k = r_k^2 / p_k$ (bỏ mùa vụ), rồi EWMA của u với $\lambda_{15} = 0.94^{1/96}$ (cùng bộ nhớ
   ~11 ngày như EWMA ngày).
3. **Phương sai nến k:** $v_k \cdot p_k$. Phương sai cho horizon h = tổng các $v \cdot p$ trên h nến tới.
4. **Phần dư chuẩn hoá:** $e_k = r_k / \sqrt{v_k p_k}$. Nếu mô hình đúng, e có phương sai 1 nhưng giữ đuôi dày thật.
5. **FHS: Filtered Historical Simulation** (Barone-Adesi 1999). Sinh 2000 đường giá. Mỗi bước:
   - rút ngẫu nhiên $e^*$ từ kho phần dư 365 ngày;
   - $r = e^*\sqrt{v\,p}$;
   - cập nhật $v \leftarrow v(\lambda + (1-\lambda)e^{*2})$.
   Cú sốc lớn làm vol tăng trong đường mô phỏng, giống thị trường thật.
6. **Dải giá:** phân vị 1/5/10/…/99% của các đường tại mỗi horizon.
7. **Xác suất chạm** (`first_passage`): với mỗi đường, tìm thời điểm đầu tiên min chạm stop, max chạm target; đếm tỷ lệ
   đường chạm stop trước, target trước, hoặc không chạm. Dựa trên giá **đóng cửa** 15 phút, nên râu nến thật chạm
   nhiều hơn.

**Hiệu chỉnh (calibration).** Dự báo 80% phải chứa giá thật ~80% số lần. Kiểm tra:
- $z^2 = (\text{lợi suất thật})^2 / \hat\sigma^2$ trung bình phải ≈ 1;
- tỷ lệ phủ của dải 80/90/98%;
- Kupiec: số lần vượt VaR 1% có khớp 1% không (kiểm định nhị thức).

**Sai số đã đo của Board** (bài 22, năm 2025–26): xác suất chạm ±1σ dự báo ~58%, thực tế ~40%; stop −3σ trong 5 ngày
dự báo 0.4%, thực tế 5.0%. Đuôi thật dày hơn mô hình nghĩ. **Đọc số của Board như mức tối thiểu của rủi ro, không phải
con số chính xác.**

**M1: block bootstrap** (bài 21–22): thay vì rút từng $e^*$ độc lập, rút cả khối liên tiếp (trung bình 288 nến = 3 ngày)
để giữ phụ thuộc thời gian. Chạm ±1σ chính xác hơn, nhưng không qua luật đã khai báo → Board giữ M0.

## 6. Toán: backtest, chi phí, sizing

### Engine (`lab/backtest/engine.py`)
Một setup = (signal_time, side d = ±1, stop, tp). Trình tự:
1. Khớp ở open nến t+1: $F = O_{t+1}(1 + d \cdot slip_{entry})$.
2. Khối lượng theo rủi ro: $q = \frac{risk\_frac \times equity}{|F - stop|}$. Ký quỹ = 5 × tiền rủi ro.
   Đòn bẩy = $qF / margin$, là kết quả, không phải đầu vào.
3. Tìm nến đầu tiên chạm thanh lý / stop / TP. **Cùng nến chạm cả stop và TP → tính stop** (trường hợp xấu nhất),
   và đánh dấu `ambiguous`. Nếu > 5% lệnh mơ hồ, SPEC bắt dùng nến 1m.
4. Stop: kích hoạt theo mark; khớp tại stop, hoặc tại open nếu nến mở vượt stop (gap); trừ trượt giá stop.
5. TP: limit, phí maker, không trượt.
6. Funding: cộng mọi sự kiện funding thật trong lúc giữ lệnh, $-d \cdot rate \cdot q \cdot mark$.

### Kiểm tra engine (Tầng A, SPEC §6)
- buy & hold khớp thay đổi giá;
- 1000 tín hiệu ngẫu nhiên cho EV ≈ −chi phí;
- tín hiệu cố ý nhìn `close[t+1]` bị `assert_no_lookahead` bắt (cắt dữ liệu ở nhiều điểm; quyết định trước điểm cắt
  phải không đổi);
- chuỗi giá tự tạo có kết quả tính tay khớp từng lệnh;
- gap, stop và TP cùng nến, `liq_buffer`, funding đổi chu kỳ 8h → 4h.

### Máy tính chi phí của Board (`lab/live/board_calc.js`)
Với s = ±1, F = giá khớp, $S'$ = giá khớp stop (đã trượt), funding mỗi đơn vị = $\max(0, s \cdot rate) \cdot F \cdot
\lceil hold / interval \rceil$:

$$\text{loss/unit} = s(F - S') + fee_{in} F + taker \cdot S' + funding$$
$$\text{gain/unit} = s(TP - F) - fee_{in} F - maker \cdot TP - funding$$
$$RR_{net} = \frac{gain}{loss}, \qquad p_{hoà\,vốn} = \frac{1}{1 + RR_{net}}$$

$p_{hoà\,vốn}$ = tỷ lệ thắng tối thiểu để EV = 0. Ví dụ (`research/costs/stop_width.md`, LONG, 24h, RR gross 1.5):

| stop | phí thêm | RR net | cần thắng |
|---|---|---|---|
| 0.25% | 0.65 R | 0.66 | 60% |
| 0.5% | 0.33 R | | 51% |
| 1% | 0.16 R | 1.20 | 45% |
| 2% | 0.08 R | | 43% |

Bài học: chi phí cố định theo % giá, nên **stop càng hẹp thì phí tính theo R càng lớn**. Đây là lý do chính bài 1–7
(stop sát, đòn bẩy ~30x) lỗ dù GROSS ≈ 0.

### Kỳ vọng (EV)
$EV = p \cdot RR_{net} - (1-p) \cdot 1$ (đơn vị R), nếu chỉ có hai kết cục. Với lệnh có thoát theo thời gian, phải
cộng thêm kết cục thứ ba. Bài 25 quên điều này trong luật quyết định (lỗi thiết kế, ghi trong báo cáo).

### Chỉ số hiệu quả
- Sharpe năm hoá $= \bar r / s_r \cdot \sqrt{365}$ (lợi suất ngày, crypto giao dịch 365 ngày).
- Max drawdown $= \min_t (E_t / \max_{s \le t} E_s - 1)$.
- Profit factor = tổng lãi / tổng lỗ.
- Kelly (chỉ để hiểu, không dùng để chọn rủi ro): $f^* = p - (1-p)/RR$. Với p và RR ước lượng có sai số, Kelly đầy đủ
  quá mạo hiểm.

## 7. Thống kê kiểm chứng

### Ba tầng (SPEC §6)
- **A: backtest tính đúng chưa?** (test engine ở trên)
- **B: có ý nghĩa thống kê không?**
- **C: còn đúng trên dữ liệu chưa dùng để thiết kế không?** (ngoài mẫu, walk-forward, holdout)

Paper trading chỉ kiểm tra **vận hành**, không phải bằng chứng edge.

### t-stat
$t = \bar R / (s / \sqrt n)$. Mốc tham chiếu **t ≈ 3**, không phải 2 (Harvey, Liu & Zhu 2016), vì ngành đã thử hàng
nghìn chiến lược. t giả định các lệnh độc lập và không quá đuôi dày; với R của trading cả hai thường sai → dùng thêm
bootstrap.

### Block bootstrap (`lab/validation/evaluate.py`)
- Lấy lại mẫu có hoàn lại theo **khối liên tiếp** (5, 10, 20 lệnh hoặc ngày) để giữ phụ thuộc thời gian.
- Lặp 2000–10000 lần → phân phối của trung bình → khoảng tin cậy 95% = phân vị 2.5% và 97.5%.
- p một phía = tỷ lệ lần bootstrap có trung bình ≤ 0 (sau khi dời tâm).
- Thử nhiều độ dài khối và báo cáo **khoảng rộng nhất** (không chọn độ dài đẹp nhất).

### Multiple testing: Holm
Có m kiểm định, p sắp tăng dần $p_{(1)} \le \dots \le p_{(m)}$. Holm: $p^{adj}_{(i)} = \max_{j \le i} \min(1,
(m-j+1)\,p_{(j)})$. Bác bỏ khi $p^{adj} < 0.05$. Kiểm soát xác suất có *ít nhất một* phát hiện giả ≤ 5%. Mạnh hơn
Bonferroni (nhân tất cả với m) mà vẫn đúng.

Ví dụ thật: bài 5, absorption h = 1h có p thô 0.012, nhưng Holm trên 8 kiểm định = 0.09 → không đạt. Và +1.3 bps
vẫn nhỏ hơn chi phí 12 bps.

### Ngoài mẫu và walk-forward
- Chia theo **thời gian**, không bao giờ ngẫu nhiên: thị trường có trạng thái, xáo trộn sẽ cho tương lai rò vào train.
- *Expanding walk-forward* (bài 25): fold 2023 train trên mọi thứ trước 2023, test 2023; fold 2024 train đến hết 2023…
- **Purging:** một mẫu train có nhãn nhìn tới $t + hold$; nếu $t + hold$ vượt qua ngày bắt đầu fold test thì nhãn đã
  "thấy" dữ liệu test → bỏ mẫu đó (`t + hold ≤ fold start`).

### Chấm điểm xác suất (bài 22, 25)
- **Log loss** $= -\frac1n\sum [y\ln p + (1-y)\ln(1-p)]$: phạt nặng khi tự tin mà sai.
- **Brier** $= \frac1n\sum (p - y)^2$.
- **Reliability:** chia dự báo thành 10 nhóm, so p trung bình với tỷ lệ xảy ra thật. Board M0 bài 25: dự báo 11.1%,
  thực tế 11.8%.

### Mô hình ML đã thử (bài 25)
- **Hồi quy logistic:** $P(y=1|x) = 1/(1+e^{-(b_0 + b^\top x)})$, phạt L2 $\frac{\lambda}{2}\|b\|^2$, giải bằng
  Newton:
  $b \leftarrow b - H^{-1}\nabla$, với $\nabla = X^\top(p-y) + \lambda b$ và $H = X^\top W X + \lambda I$, $W = p(1-p)$.
- **Isotonic** (PAV): ánh xạ đơn điệu tăng từ dự báo cũ sang xác suất đã hiệu chỉnh. Gộp các khối kề nhau vi phạm thứ tự
  thành trung bình của chúng.
- Kết quả: logistic với 10 đặc trưng **kém hơn** M0 (log loss 0.374 vs 0.362). Bài học: một mô hình vật lý đơn giản
  (vol + mùa vụ + mô phỏng) khó thắng; đặc trưng thị trường (momentum, funding, OI, taker) không mang thông tin
  thêm về việc chạm stop hay target trước.

### Markov chain trạng thái (module 2)
$P_{ij}$ = (số lần đi từ i sang j) / (số ngày ở i). Thời gian ở lại trung bình $= 1/(1-P_{ii})$. Kiểm định bậc 1 vs
bậc 2 bằng G² (likelihood ratio). BTC: bậc 1 bị bác bỏ, nghĩa là trạng thái hôm kia vẫn còn thông tin.

## 8. Board và paper journal hoạt động thế nào

```
Task Scheduler (mỗi 15 phút)            trình duyệt (cửa sổ app Edge)
  pythonw -m lab.live.board --auto  →    research/live/board/latest_BTC.html
     1 tải nến 15m mới (API)              - giá, dải giá 4h…120h, phân phối
     2 gate chất lượng dữ liệu             - máy tính lệnh (board_calc.js)
     3 build_model → σ, M0, đường MC       - nút ↻ Update price (hỏi Binance ngay)
     4 ghi HTML (số + JS)                  - tự mờ nếu số cũ > 20 phút
```

- Vì trang là HTML tĩnh, nút **Update price** chỉ lấy giá mới (JS gọi `fapi.binance.com`). Dải giá và xác suất vẫn
  là của lần dựng gần nhất. Muốn tính lại ngay: menu phím 6.
- **Paper journal** (`lab/live/paper.py`):
  1. Bạn điền kế hoạch trên Board → *Copy plan* → menu phím 7 dán vào `research/journal/paper_journal.csv` (ghi
     **trước** khi biết kết quả).
  2. Phím 9 chấm bằng nến 1m thật: khớp taker ở open phút kế tiếp, stop theo mark low/high, TP maker, hết giờ thoát ở
     open, funding thật.
  3. Kết quả cần ≥ 100 lệnh trước khi nói gì về tỷ lệ thắng (sai số chuẩn của tỷ lệ 50% với n = 100 là 5%).
- Collector chạy nền: L2 recorder, derivs (OI/funding/thanh lý), Board. Sức khoẻ: menu phím 5.

## 9. Lỗi thật đã gặp và bài học

| lỗi | cách phát hiện | bài học |
|---|---|---|
| so thời gian micro giây với nano giây → TP dùng mức giá tương lai | test look-ahead trên setup | đơn vị thời gian pandas phải thống nhất; test cắt dữ liệu bắt được |
| funding ở open nến vào lệnh bị tính dù lệnh khớp sau đó vài ms | audit 2026-12-14 | thêm `exec_delay` 1 phút; 77 trial ICT lệch tối đa 0.005 R, không đổi dấu (`research/audit_1_14/report.md`) |
| stop của bài 12 khớp đúng giá stop, không trượt | audit 2026-12-14 | trigger ≠ execution; `STOP_SLIP` |
| EVT bài 21 nhân θ vào phân vị biên | sau khi chạy | lỗi công thức trong thiết kế → ghi là không hợp lệ, không sửa-rồi-chạy-lại; sửa trong bài 23 riêng |
| đặc trưng tên `side` ghi đè cột LONG/SHORT | KeyError trước khi xem nhãn | đặt tên không trùng cột có sẵn; nếu chạy thì mọi lệnh thành SHORT |
| `fillna` khớp theo timestamp có ms → không lấy được mark thay thế | lệnh bị bỏ | so khớp thời gian sau khi `floor` |
| OI = 0 trong dữ liệu Binance | đặc trưng vô hạn | giá trị không thể có = lỗi nguồn, coi như thiếu và đếm |
| CI rỗng (không lệnh nào được nhận) đọc thành True | review sau khi chạy | điều kiện "CI > 0" phải đòi CI hữu hạn |

Mẫu số chung: **lỗi nguy hiểm nhất là lỗi im lặng**. Code vẫn chạy, ra số đẹp. Chỉ test có đáp án biết trước và audit
độc lập mới bắt được.

## 10. Lệnh quan trọng

Chạy trong thư mục dự án, PowerShell hoặc Git Bash, sau khi kích hoạt `.venv`:

| việc | lệnh |
|---|---|
| chạy toàn bộ test | `pytest -q` |
| một nhóm test | `pytest -q tests/test_board.py` |
| dựng Board ngay | `python -m lab.live.board` (hoặc menu phím 6) |
| menu giao dịch | `lab\live\trading_menu.cmd` |
| sức khoẻ collector | `python -m lab.data.collector_health` (phím 5) |
| chấm paper journal | menu phím 9 |
| tải / cập nhật nến | `python -m lab.data.download --symbol BTCUSDT --interval 1h --start 2021-01-01` |
| kiểm tra toàn bộ dữ liệu | `python -m research.data_quality.active_check` |
| coverage L2 | `python -m research.data_quality.l2_coverage` (phím W) |
| chạy lại một bài | `python -m research.articleN.run` (N = 1, 8, 9, 12–25; bài 2–6 nằm ở `research/legacy/`) |
| vẽ lại icon app | `python -m lab.live.icon` |
| bảng chi phí theo stop | `python -m research.costs.stop_width` |
| xem trial | mở `research/trials.csv` (không bao giờ sửa tay) |
| đọc dữ liệu trong Python | `from lab.data.store import load; df = load("BTCUSDT_last_15m")` |
| git: xem thay đổi | `git status`, `git diff`, `git log --oneline -10` |

## 11. Kết quả 25 bài trong một trang

| bài | câu hỏi | kết luận |
|---|---|---|
| 1–4 | setup ICT FVG (lọc xu hướng, SL rộng, ETH/SOL, xác nhận bật) | không có edge; đóng hướng ICT |
| 5–6 | order flow theo nến / footprint / bong bóng lệnh lớn | 0/18 luật có ý nghĩa; tất cả nhỏ hơn chi phí |
| 7 | Creamer-lite (value area + order flow) | âm cả trước phí (lưu trữ, không công bố) |
| 8 | dự báo volatility | **EWMA/HAR thắng trung bình 30 ngày**: kết quả dương duy nhất loại "dự báo" |
| 9 | momentum ngày theo GARCH | giảm drawdown, không tăng Sharpe có ý nghĩa |
| 10 | order flow để chọn giờ khớp | tệ hơn vào ngay |
| 11 | luật chu kỳ xu hướng H4 của chủ dự án | không đạt (lưu trữ) |
| 12 | momentum ngày + rủi ro 2% | NQ/ES không có edge; BTC p 0.087 |
| 13 | momentum nhiều khung + cấu trúc | 0/12 đạt; holdout cũng không |
| 14 | Liquidity Breakout / Absorption (không sổ lệnh) | 0/18 đạt; bước L2 bị chặn vì thiếu dữ liệu |
| 15 | so sánh 7 mô hình volatility | BTC giữ EWMA; NQ/ES dùng GJR-GARCH |
| 16 | H1-R quản lý rủi ro theo vol | chờ ký |
| 17–18 | Market State Board cho BTC, QQQ, vàng | σ theo mùa vụ thắng; MC tin được ~4h |
| 19 | HAR + DVOL cho σ | thắng → Board BTC dùng HAR + DVOL |
| 20–23 | co giãn MC, EVT, block bootstrap | giữ M0; đo được sai số Board |
| 24 | order flow bookTicker | bản nháp, chưa chạy |
| 25 | ML đánh giá kế hoạch | logistic kém M0 → bị loại |

Tổng: 374 trial, đều trong `research/trials.csv`. Bài 1–14 đã được kiểm toán lại 2026-12-15: mọi con số tái tạo được, không kết luận nào đổi (`research/audit_1_14/report.md`). Không chiến lược hướng giá nào qua được kiểm định. Những gì có giá
trị là **đo rủi ro** (volatility, dải giá, chi phí) và **quy trình** không tự lừa mình.

## 12. Lộ trình học tiếp

1. **Xác suất:** biến ngẫu nhiên, kỳ vọng, phương sai, luật số lớn, định lý giới hạn trung tâm. Tại sao sai số chuẩn
   giảm theo $1/\sqrt n$ (mục 4).
2. **Thống kê:** kiểm định giả thuyết, p-value, khoảng tin cậy, bootstrap (Efron), kiểm định nhiều lần (Holm, FDR).
3. **Chuỗi thời gian:** tự tương quan, tính dừng, ARCH/GARCH (MIT 18.S096 bài volatility), HAR (Corsi 2009).
4. **Mô phỏng:** Monte Carlo, FHS, block bootstrap (Politis–Romano 1994).
5. **Đánh giá dự báo:** QLIKE (Patton 2011), Diebold–Mariano, log loss/Brier, calibration.
6. **Chống overfitting:** Bailey & López de Prado (Deflated Sharpe, Probability of Backtest Overfitting); Harvey, Liu &
   Zhu (2016) "…and the Cross-Section of Expected Returns".
7. **Microstructure:** sổ lệnh, OFI (Cont, Kukanov, Stoikov 2014), spread, impact; dùng dữ liệu L2 bạn đang tự ghi.

Bài tập tự kiểm tra (làm bằng chính repo này):
- Tính tay $p_{hoà\,vốn}$ cho lệnh stop 0.5%, RR 2, rồi so với máy tính trên Board.
- Đọc `tests/test_backtest.py`, chọn một test, đổi một con số trong engine (trên nhánh nháp) và xem test nào đỏ.
- Chạy `python -m research.article8.run` và giải thích vì sao HAR có QLIKE thấp hơn RW30.
- Sau 100 lệnh paper: tính tỷ lệ thắng và CI 95% bằng Wilson, so với $p_{hoà\,vốn}$ trung bình của các lệnh.
