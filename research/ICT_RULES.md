# Sổ luật ICT — bản nháp

Mục đích: biến cách trade bằng mắt thành luật máy tính tính được, trước Module 3.

Ký hiệu:
- `[x]` = chủ dự án đã chốt.
- `[~]` = MẶC ĐỊNH ĐỀ XUẤT (chủ dự án chưa có câu trả lời). Claude Code dùng mặc định này, nhưng phải
  liệt kê lại cho chủ dự án duyệt ở bước lập kế hoạch Module 3. Chốt xong thì KHÔNG chỉnh theo kết quả backtest.
- `[ ]` = chưa chốt, phải hỏi.

Mọi biến thể khai báo trước; mỗi biến thể chạy = 1 dòng `trials.csv`. Không thêm biến thể sau khi xem kết quả.

## 1. Xu hướng (D1, H4)
- [x] Xu hướng = cấu trúc thị trường liên tục nhiều ngày:
  - Giảm mạnh: chuỗi swing high thấp dần (LH) và swing low thấp dần (LL).
  - Tăng mạnh: chuỗi swing high cao dần (HH) và swing low cao dần (HL).
  - Không thuộc hai loại trên = sideway → đứng ngoài.
- [~] Swing = fractal N nến mỗi bên, N = 2 (đỉnh cao hơn 2 nến trước và 2 nến sau).
  Swing chỉ được biết sau khi N nến sau đã ĐÓNG → không được dùng sớm hơn (look-ahead).
- [~] "Liên tục" = 2 swing high gần nhất VÀ 2 swing low gần nhất cùng chiều (tức ≥ 2 lần HH+HL hoặc LH+LL).
- [~] D1 quyết định chiều; H4 phải cùng chiều thì mới trade. Chỉ dùng nến D1/H4 ĐÃ ĐÓNG (SPEC mục 4).
- Biến thể khai báo trước: N ∈ {2, 3}.

## 2. Liquidity
- [~] Liquidity D1 = đỉnh/đáy ngày trước + swing high/low D1 chưa bị quét.
- [x] Đỉnh/đáy phiên Asia, London, New York.
- [x] Giờ phiên = (A) killzone kiểu ICT, theo giờ New York (tự tính giờ mùa hè): Asia 20:00–00:00, London 02:00–05:00, NY 07:00–10:00.
  Phiên Asia bắt đầu 20:00 tối HÔM TRƯỚC theo giờ New York.
  Lưu trong code theo giờ địa phương của từng sàn rồi đổi sang UTC (dùng `zoneinfo` có sẵn trong Python, không cần thư viện mới).

## 3. Vùng vào lệnh (H1, H4)
- [x] Tìm FVG hoặc IFVG cùng chiều xu hướng.
- FVG tăng: `low[t] > high[t-2]`; FVG giảm: `high[t] < low[t-2]`.
- [~] IFVG = FVG bị một nến ĐÓNG CỬA xuyên qua hoàn toàn → đổi vai trò (FVG giảm bị phá lên thành vùng hỗ trợ cho long, và ngược lại).
- [~] FVG hết hiệu lực khi: bị đóng cửa xuyên qua (thành IFVG) hoặc sau 50 nến.
- [~] Độ rộng FVG tối thiểu = 0.1 × ATR(14) cùng khung (lọc FVG quá nhỏ).
- [~] Nhiều FVG thì chọn FVG còn hiệu lực GẦN GIÁ NHẤT theo chiều xu hướng.

## 4. Premium / Discount
- [x] Chủ dự án: cách đo range "khá tùm lum" → chưa có luật.
- [~] Bản cơ sở KHÔNG dùng premium/discount. Test riêng như một lớp (mục 9) với định nghĩa:
  range = từ swing low đến swing high của cú đẩy tạo ra FVG; long chỉ khi FVG nằm dưới 50% range, short ngược lại.
- [x] (2026-12-04) Cú đẩy của vùng tạo ở nến t = từ swing NGƯỢC chiều gần nhất tại hoặc trước nến t-2 đến swing CÙNG chiều
  đầu tiên từ nến t-1 trở đi (swing cùng khung với vùng, N như mục 1). Với IFVG, t = nến đóng cửa phá vùng.
  So điểm giữa vùng với 50% cú đẩy. Chỉ dùng được sau khi CẢ HAI swing đã xác nhận (chống look-ahead).

## 5. Vào lệnh (M15)
- [x] Đợi giá chạm FVG/IFVG (H1/H4) và có phản ứng rồi mới vào.
- [~] "Phản ứng" = sau khi giá chạm vùng, xuất hiện FVG M15 cùng chiều xu hướng.
- [~] Chờ tối đa 8 nến M15 (2 giờ) kể từ lúc chạm vùng; quá thì bỏ.
- [~] Entry = giá mở nến M15 kế tiếp sau khi FVG M15 hình thành (market, phí taker).
- [~] Hủy setup nếu trước khi vào lệnh: giá đóng cửa xuyên qua vùng ngược chiều, hoặc xu hướng D1/H4 chuyển thành sideway.

## 6. Stop loss
- [x] Đặt sau thanh khoản gần nhất có nguy cơ bị quét, cộng thêm khoảng đệm để tránh bị quét rồi quay đầu.
- [~] "Thanh khoản gần nhất" = swing M15 gần nhất phía sau entry (N như mục 1) mà CHƯA bị quét (chưa có nến nào đi qua nó tính đến nến tín hiệu). Sửa 2026-12-04 sau khi chủ dự án xem chart: bản đầu lấy cả swing đã bị quét → SL quá sát.
- [~] Khoảng đệm = 0.2 × ATR(14) M15 (không dùng pip: BTC từ 16k lên 100k+, pip cố định sẽ sai).
- [x] Trigger SL theo **mark price** (SPEC: `stop_trigger = mark`).

## 7. Take profit
- [x] TP tại thanh khoản phía đối diện; chỉ trade nếu R:R ≥ 2, tính SAU khi đã trừ phí ước lượng.
- [x] KHÔNG dời SL về hòa vốn, KHÔNG chốt một phần → lệnh chỉ kết thúc ở SL hoặc TP (hoặc liquidation/hết dữ liệu).
- [~] Chủ dự án chưa có luật chọn TP → test cả 3 biến thể khai báo trước:
  - (a) liquidity ĐẦU TIÊN cho R:R ≥ 2
  - (b) liquidity XA NHẤT ("gần cuối")
  - (c) cố định 2R

## 8. Quản lý
- [x] Rủi ro mỗi lệnh 2–3% vốn (chủ dự án đổi 2026-12-04, trước đó 3–4%). Backtest chạy cả 2% và 3%.
- [x] (2026-12-04) Khối lượng tính TỪ số tiền chấp nhận mất: khối lượng = tiền rủi ro / |giá vào − SL|.
  Đòn bẩy KHÔNG phải tham số, nó là kết quả: đòn bẩy = giá trị vị thế / ký quỹ (ví dụ ký quỹ 10$, rủi ro 2$).
  Tiền rủi ro = lỗ theo giá tại SL, phí tính riêng (giống PnL Binance hiển thị).
  - Cảnh báo toán: 10 lệnh thua liên tiếp ở 3% → còn 0.97^10 ≈ 74% vốn (DD ~26%). Module 7 phải đo chuỗi thua thực tế và DD bằng block bootstrap ở mức 2% và 3%.
- [x] Tối đa 2–3 lệnh mở cùng lúc.
  - Lưu ý: chỉ trade BTCUSDT → 3 lệnh cùng chiều gần như là 1 lệnh lớn, rủi ro mở tổng có thể tới 9–12% vốn. Backtest phải báo rủi ro mở tối đa.
  - [~] Backtest chạy cả 1 lệnh tối đa và 3 lệnh tối đa.

## 9. Thứ tự test (cộng dần từng lớp, so EV ngoài mẫu)
0. Chỉ xu hướng (mục 1) + vào/SL/TP như trên, vùng = FVG bất kỳ cùng chiều
1. + IFVG
2. + premium/discount (mục 4)
3. + liquidity phiên làm TP/lọc
4. + xác nhận M15 (mục 5) so với vào ngay khi chạm vùng
Lớp nào không tăng EV ngoài mẫu → bỏ.

## 10. Chi tiết thực thi trong code (Module 3, 2026-12-04) — `[~]` chờ chủ dự án duyệt
Code: `lab/signals/` (`structure.py`, `fvg.py`, `liquidity.py`, `mtf.py`, `ict.py`). Các mục trên được code đúng như mặc định `[~]`. Những chi tiết dưới đây luật chưa nói, Claude Code phải chọn:
- [~] Swing: hai đỉnh bằng nhau thì KHÔNG phải swing (so sánh nghiêm ngặt).
- [x] Xu hướng chỉ đổi khi có swing mới được xác nhận; giá đóng cửa phá swing low gần nhất trong xu hướng tăng CHƯA làm mất xu hướng ngay (chờ swing xác nhận). Nếu muốn "phá cấu trúc = hết xu hướng ngay" thì phải thêm luật.
- [~] Nhịp hồi (regime): tăng + swing xác nhận gần nhất là đỉnh → `pullback_up`; giảm ngược lại.
- [~] ATR = Wilder (làm mượt alpha = 1/14).
- [x] Mỗi vùng FVG/IFVG chỉ cho 1 setup: lần chạm ĐẦU TIÊN khi D1 và H4 cùng chiều với vùng. Chạm lúc xu hướng không khớp thì bỏ qua, chờ lần chạm sau.
- [~] Hủy setup nếu từ nến chạm đến nến xác nhận có nến M15 đóng cửa xuyên qua vùng, hoặc xu hướng D1/H4 không còn cùng chiều.
- [~] FVG M15 dùng để xác nhận cũng phải rộng ≥ 0.1 × ATR(14) M15, giống FVG H1/H4.
- [~] Nhiều vùng cho setup cùng một nến → giữ vùng gần giá nhất (long: đỉnh vùng cao nhất; short: đáy vùng thấp nhất).
- [~] Stop và TP tính từ giá đóng cửa nến tín hiệu (biết được lúc ra quyết định); lệnh khớp ở giá mở nến sau (Module 4 tính lại theo giá khớp thật).
- [~] R:R ròng = (khoảng cách TP − phí 2 chiều) / (khoảng cách SL + phí 2 chiều), phí = 0.05%/chiều (taker, CHƯA XÁC MINH). Biến thể (c) đặt TP sao cho R:R ròng = 2.
- [~] Liquidity cho TP: chỉ mức chưa bị quét tính đến hết nến tín hiệu. Mức "bị quét" = giá đi QUA mức (high > mức / low < mức).
- [~] Liquidity sweep (tín hiệu SPEC): nến đầu tiên quét qua mức và đóng cửa quay lại phía trong.
- [x] Lớp 2 (premium/discount): đã code theo định nghĩa mục 4. Lớp 3 và 4 cộng dồn lớp 2.
- [x] Tín hiệu funding: BỎ (chủ dự án không dùng). Funding vẫn tính là CHI PHÍ trong backtest.
- Lớp 3 trong code = thêm liquidity phiên làm mục tiêu TP (chưa dùng làm bộ lọc vào lệnh).
