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
- [ ] Giờ phiên: "trên mạng" có hai quy ước khác nhau — chủ dự án chọn một:
  - (A) Killzone kiểu ICT, theo giờ New York (tự tính giờ mùa hè): Asia 20:00–00:00, London 02:00–05:00, NY 07:00–10:00.
  - (B) Phiên giao dịch đầy đủ: Tokyo 09:00–15:00 giờ Tokyo, London 08:00–16:30 giờ London, NY 09:30–16:00 giờ New York.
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

## 5. Vào lệnh (M15)
- [x] Đợi giá chạm FVG/IFVG (H1/H4) và có phản ứng rồi mới vào.
- [~] "Phản ứng" = sau khi giá chạm vùng, xuất hiện FVG M15 cùng chiều xu hướng.
- [~] Chờ tối đa 8 nến M15 (2 giờ) kể từ lúc chạm vùng; quá thì bỏ.
- [~] Entry = giá mở nến M15 kế tiếp sau khi FVG M15 hình thành (market, phí taker).
- [~] Hủy setup nếu trước khi vào lệnh: giá đóng cửa xuyên qua vùng ngược chiều, hoặc xu hướng D1/H4 chuyển thành sideway.

## 6. Stop loss
- [x] Đặt sau thanh khoản gần nhất có nguy cơ bị quét, cộng thêm khoảng đệm để tránh bị quét rồi quay đầu.
- [~] "Thanh khoản gần nhất" = swing M15 gần nhất phía sau entry (N như mục 1).
- [~] Khoảng đệm = 0.2 × ATR(14) M15 (không dùng pip: BTC từ 16k lên 100k+, pip cố định sẽ sai).
- [ ] Trigger SL theo mark hay last (SPEC: stop_trigger) — xem lệnh của bạn đặt trên Binance đang chọn loại nào.

## 7. Take profit
- [x] TP tại thanh khoản phía đối diện; chỉ trade nếu R:R ≥ 2, tính SAU khi đã trừ phí ước lượng.
- [x] KHÔNG dời SL về hòa vốn, KHÔNG chốt một phần → lệnh chỉ kết thúc ở SL hoặc TP (hoặc liquidation/hết dữ liệu).
- [~] Chủ dự án chưa có luật chọn TP → test cả 3 biến thể khai báo trước:
  - (a) liquidity ĐẦU TIÊN cho R:R ≥ 2
  - (b) liquidity XA NHẤT ("gần cuối")
  - (c) cố định 2R

## 8. Quản lý
- [x] Rủi ro mỗi lệnh 3–4% vốn (khoảng cách SL × khối lượng = 3–4% tài khoản).
  - Cảnh báo toán: 10 lệnh thua liên tiếp ở 3.5% → còn 0.965^10 ≈ 70% vốn (DD ~30%). Module 7 phải đo chuỗi thua thực tế và DD bằng block bootstrap ở mức 3% và 4%.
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
