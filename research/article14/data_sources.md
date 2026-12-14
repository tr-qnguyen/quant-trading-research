# Bài 14 — nguồn dữ liệu cho tầng 2 (Entry Timing) — kiểm tra 2026-12-07

Chưa mua, chưa đăng ký, chưa tải gì. VERIFIED = đã kiểm tra trực tiếp (tải file / dữ liệu đang có);
"theo tài liệu" = chỉ đọc trang của nhà cung cấp; UNVERIFIED = chưa xác nhận được.
Holdout (≥ 2025-12-03) áp dụng cho **mọi** dữ liệu mới, kể cả NQ/ES.

## NQ / ES (CME Globex) — không dùng CFD (XM US100/US500, Dukascopy) thay cho CME

| Nguồn | Phí | OHLCV intraday | Trades có phía chủ động (CVD, footprint) | L2 / L3 (heatmap, add/cancel/fill) | Lịch sử | Quyền sử dụng | Đánh giá |
|---|---|---|---|---|---|---|---|
| Yahoo `NQ=F`, `ES=F` | Miễn phí | 1m: 7 ngày (trong 30 ngày gần nhất); 2m–90m: 60 ngày; 1h: 730 ngày (theo tài liệu yfinance) | Không | Không | Rất ngắn | Điều khoản Yahoo (cá nhân) | **Không đủ** cho nghiên cứu nhiều năm M5/M15; H1 chỉ 2 năm; chuỗi nối front-month, không có thông tin roll |
| **Databento** GLBX.MDP3 | Trả theo dung lượng, từ $0.50/GB (theo tài liệu); tài khoản mới **$125 credit**, hết hạn sau 6 tháng | `ohlcv-1m/1h/1d` (từ trades) | `trades` từng giao dịch | `mbp-10` (10 mức giá) và `mbo` (từng lệnh: thêm / hủy / sửa / khớp — **phân biệt được lệnh bị rút và lệnh bị khớp**) | Từ 2010 | Điều khoản sử dụng **chưa đọc → UNVERIFIED** | Nguồn duy nhất đủ cho Absorption / Breakout trên NQ/ES. Giá chính xác lấy bằng `metadata.get_cost` (miễn phí) **trước khi tải**. Ước tính bên thứ ba: MBO ES ~50 GB/tháng → nhiều năm L2 vượt xa credit |
| QuantConnect (AlgoSeek) | Miễn phí **trong cloud của họ**; tải về máy cần đăng ký trả phí | Tick → ngày | Trades + quotes (L1) + open interest | Không | Từ 2009 (theo tài liệu; có báo cáo trái chiều) | Không được tải về khi chưa trả phí | Chỉ chạy được trong nền tảng LEAN của họ → không dùng chung hàm tín hiệu với repo (vi phạm quy tắc 5), khó truy vết trial. Chỉ phù hợp để **đối chiếu**. Có báo cáo không tải được NQ |
| FirstRate Data | Trả phí một lần (~$299 gói 130 futures, theo bên thứ ba, UNVERIFIED) | 1m / 5m / 30m / 1h, cả hợp đồng riêng và chuỗi nối đã điều chỉnh roll | Không (chỉ volume) | Không | Từ 2008 | Giấy phép vĩnh viễn (theo trang bán) | Đủ cho tầng 1 + liquidity theo giá trên NQ/ES; **không** đủ cho order flow. Cách roll chưa xác minh |
| Broker futures (Rithmic / CQG qua NinjaTrader, Tradovate, …) + tự ghi | Phí broker + phí dữ liệu CME (UNVERIFIED) | Có | Có | L2 realtime → **tự ghi từ nay** | Chỉ từ ngày bắt đầu ghi | Theo hợp đồng broker / CME | Bạn chưa có broker futures; cần vài tháng mới đủ mẫu |

## BTCUSDT perpetual (Binance USDⓈ-M)

| Nguồn | Phí | Dữ liệu | Lịch sử | Đánh giá |
|---|---|---|---|---|
| Binance Vision klines | Miễn phí | OHLCV last + mark 1m→1d | 2019→ | **VERIFIED** (đang dùng) |
| Binance Vision aggTrades / trades | Miễn phí | Từng giao dịch, có cờ `is_buyer_maker` → phía chủ động, CVD, footprint | 2019–2020→ | **VERIFIED** (bài 6 đã dùng; đã xóa bản thô, tải lại được) |
| Binance Vision `bookDepth` | Miễn phí | Tổng khối lượng trong dải ±1…5% quanh giá, mỗi ~30–60 giây | 2023-01→ | **PARTIAL** (đã tải thử 2025-06-02): không thấy từng mức giá → không đo được lệnh tồn tại / replenish |
| Binance Vision `bookTicker` | Miễn phí | Bid/ask tốt nhất (L1) | 2023-05→ (danh sách có thể dừng 2024-03, UNVERIFIED) | Chỉ spread, không phải heatmap |
| Binance lịch sử sổ lệnh (T_Depth, S_Depth) | Miễn phí nhưng **chỉ tài khoản VIP 1+** | L2 tick-level | 2020→ | Không dùng được với tài khoản hiện tại |
| Tardis.dev | Trả phí; miễn phí **ngày 1 mỗi tháng** | `incremental_book_L2`, trades | BTCUSDT perp 2020-02→ | Đủ chất lượng; 12 ngày miễn phí/năm chỉ đủ viết và kiểm code, không đủ thống kê |
| **Tự ghi websocket Binance** | Miễn phí | Diff depth (L2 từng mức giá) + trades realtime | Chỉ từ ngày bắt đầu ghi | L2 thật, không có look-ahead. Cần máy chạy liên tục; dung lượng chưa đo |

## Phần nào test được với từng lựa chọn dữ liệu

| Phần | Chỉ miễn phí | + Databento (trong $125 credit, nếu giá cho phép) | + L2 trả phí / tự ghi |
|---|---|---|---|
| Tầng 1 bias | BTC; NQ/ES bằng chỉ số tiền mặt (proxy) | NQ/ES bằng futures thật | — |
| Liquidity theo giá, Sweep, Micro structure break (RQ-E2, E5) | BTC M5/M15/H1 | + NQ/ES M5/M15/H1 | — |
| Volume chủ động, CVD, footprint, Volume Profile từ trades (một phần RQ-E3, E6) | BTC | + NQ/ES (`trades`) | — |
| Limit order tồn tại / replenish / bị rút vs bị khớp (RQ-E3, E4) | **UNVERIFIED** | Chỉ vài tuần–vài tháng MBO (không đủ thống kê) | BTC: Tardis hoặc tự ghi; NQ/ES: Databento MBO nhiều năm (giá cần báo trước) |

## Quyết định cần chủ dự án (chưa làm gì)
1. Có tạo tài khoản Databento (miễn phí, $125 credit) để **chỉ hỏi giá** (`metadata.get_cost`) cho NQ/ES `ohlcv-1m` và
   `trades` 2010 → 2025-12-02 không? Không tải gì khi chưa duyệt con số.
2. BTC L2: bắt đầu tự ghi websocket ngay (miễn phí, chậm) hay hỏi giá Tardis?

## Nguồn
- Databento GLBX.MDP3: https://databento.com/docs/datasets/glbx-mdp3 , https://databento.com/historical ,
  credit: https://databento.com/docs/quickstart/set-up
- QuantConnect US Futures: https://www.quantconnect.com/docs/v2/writing-algorithms/datasets/algoseek/us-futures ,
  tải về: https://www.quantconnect.com/docs/v2/lean-cli/datasets/quantconnect/futures
- FirstRate Data NQ: https://firstratedata.com/i/futures/NQ ; giá theo NexusFi: https://nexusfi.com/d/data-providers/firstrate-data/
- yfinance giới hạn intraday: https://github-redirect.dependabot.com/ranaroussi/yfinance/wiki/Ticker
- Binance lịch sử sổ lệnh (VIP 1+): https://www.binance.com/en-BH/support/faq/how-to-download-historical-market-data-on-binance-5810ae42176b4770b880ce1f14932262
- Tardis Binance futures: https://docs.tardis.dev/historical-data-details/binance-futures

## Cập nhật 2026-12-07
Chủ dự án không có phương thức thanh toán quốc tế. Databento yêu cầu thẻ khi đăng ký (https://databento.com/blog/why-payment-information-required)
→ **NQ/ES intraday: UNAVAILABLE.** Còn lại không cần thẻ: Yahoo (quá ngắn), QuantConnect bản miễn phí (cloud, khoảng 1 năm
nến phút theo tài liệu, chưa xác minh, không có L2).
