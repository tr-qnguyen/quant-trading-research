# Sổ luật ICT — bản nháp (chưa chốt)

Mục đích: biến cách trade bằng mắt thành luật máy tính tính được, trước Module 3.
Ô `[ ]` = chưa chốt. Chốt theo cách ĐANG trade thật, không theo cách nghĩ là tốt nhất.
Chốt xong thì KHÔNG đổi sau khi nhìn kết quả backtest (mỗi lần đổi = 1 dòng trials.csv).

## 1. Xu hướng (D1, H4)
- Mô tả: tăng mạnh / giảm mạnh → được trade theo chiều đó; sideway → đứng ngoài.
- [ ] "Mạnh" là gì: (a) giá > MA_N và MA_N dốc lên; (b) chuỗi BOS cùng chiều; (c) return N ngày > ngưỡng
- [ ] D1 và H4 phải cùng chiều? Hay D1 quyết định, H4 xác nhận?
- Lưu ý look-ahead: chỉ dùng nến D1/H4 ĐÃ ĐÓNG (SPEC mục 4).

## 2. Liquidity
- Mô tả: vẽ liquidity D1 + đỉnh/đáy phiên Asia, London, NY.
- [ ] Liquidity D1 = đỉnh/đáy ngày trước? swing D1 chưa bị quét? cả hai?
- [ ] Giờ phiên (UTC, tính giờ mùa hè): Asia ___, London ___, NY ___
- [ ] Swing xác định bằng N nến mỗi bên, N = ___ (swing chỉ được biết sau N nến → không dùng sớm hơn)

## 3. Vùng vào lệnh (H1, H4)
- Mô tả: tìm FVG hoặc IFVG cùng chiều xu hướng.
- FVG tăng: `low[t] > high[t-2]`; FVG giảm: `high[t] < low[t-2]`
- [ ] IFVG = FVG bị giá ĐÓNG CỬA xuyên qua rồi đổi vai trò — đúng ý chưa?
- [ ] FVG hết hiệu lực sau ___ nến hoặc khi bị lấp ___%
- [ ] Độ rộng FVG tối thiểu ___ (theo ATR, không theo pip)
- [ ] Nhiều FVG thì chọn: gần giá nhất / lớn nhất / nằm sâu nhất trong discount

## 4. Premium / Discount
- Mô tả: dùng equilibrium (50% range); long ở discount, short ở premium.
- [ ] Range đo từ: swing của cú đẩy gần nhất? range D1? range H4?

## 5. Xác nhận M15
- Mô tả: vào M15 tìm FVG cùng chiều để xác nhận.
- [ ] Xác nhận = FVG M15 cùng chiều hình thành khi giá đang trong vùng H1/H4
- [ ] Chờ tối đa ___ nến M15, quá thì bỏ setup
- [ ] Entry: open nến M15 kế tiếp (market) / limit ở mép FVG M15 / limit giữa FVG

## 6. Stop loss
- Mô tả: đặt sau thanh khoản gần nhất có nguy cơ bị quét, cộng thêm khoảng đệm để tránh bị quét rồi quay đầu.
- [ ] "Thanh khoản gần nhất" = swing gần nhất phía sau entry (N nến như mục 2)
- [ ] Khoảng đệm = ___ × ATR (không dùng pip: BTC từ 16k lên 100k+, pip cố định sẽ sai)
- [ ] Trigger SL theo mark hay last (SPEC: stop_trigger)

## 7. Take profit
- Mô tả: TP tại thanh khoản phía đối diện; chỉ trade nếu R:R ≥ 2.
- Luật lọc: (khoảng cách TP) / (khoảng cách SL) ≥ 2, tính SAU khi đã cộng phí ước lượng.
- [ ] Chọn liquidity nào làm TP (hiện "khá tùm lum" → nguồn gây kết quả không đều):
  - (a) liquidity ĐẦU TIÊN cho R:R ≥ 2
  - (b) liquidity XA NHẤT ("gần cuối")
  - (c) cố định 2R
  → Khai báo trước cả 3 biến thể, test cả 3, ghi 3 dòng trials.csv. Không thêm biến thể sau khi xem kết quả.
- [x] KHÔNG dời SL về hòa vốn, KHÔNG chốt một phần → lệnh chỉ kết thúc ở SL hoặc TP (hoặc liquidation/hết dữ liệu)

## 8. Quản lý
- [x] Rủi ro mỗi lệnh 3–4% vốn (khoảng cách SL × khối lượng = 3–4% tài khoản)
  - Cảnh báo toán: 10 lệnh thua liên tiếp ở 3.5% → còn 0.965^10 ≈ 70% vốn (DD ~30%). Module 7 phải đo chuỗi thua thực tế và DD bằng block bootstrap ở mức 3% và 4%.
- [ ] Tối đa ___ lệnh mở cùng lúc
- [ ] Hủy setup khi: ___

## 9. Thứ tự test (cộng dần từng lớp, so EV ngoài mẫu)
0. Chỉ xu hướng + SL/TP như trên
1. + FVG/IFVG H1/H4
2. + premium/discount
3. + liquidity phiên
4. + xác nhận M15
Lớp nào không tăng EV ngoài mẫu → bỏ.
