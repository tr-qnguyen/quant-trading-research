# Quant trading — hướng dẫn cho Claude Code

## Bối cảnh
- Đây là hệ thống nghiên cứu + backtest, khung 15m–1d, giữ lệnh vài giờ đến vài ngày.
  - Trade chính: **BTCUSDT** perpetual (Binance USDⓈ-M).
  - Chỉ nghiên cứu: **Nasdaq-100** qua dữ liệu QQQ ETF; QQQUSDT perp chỉ để so sánh, chưa trade.
- Chủ dự án đang học quant (xác suất, thống kê, MIT 18.S096) và mới biết Python cơ bản.
  → Mỗi khi viết code mới: giải thích ngắn bằng tiếng Việt code làm gì và toán phía sau là gì.
- Mục tiêu: (1) kiểm chứng chiến lược có edge thật hay không, (2) portfolio cho CV. Độ ĐÚNG quan trọng hơn tốc độ và tính năng.
- Đặc tả chi tiết: `SPEC.md`. Đọc nó trước khi làm bất kỳ module nào.

## Quy tắc bất di bất dịch (không được vi phạm)
1. **Không look-ahead.** Tín hiệu tính từ dữ liệu đến hết nến t chỉ được khớp lệnh ở giá mở nến t+1. Mọi feature chỉ dùng dữ liệu ≤ t.
2. **Dữ liệu gốc bất biến.** File trong `data/raw/` không bao giờ bị sửa hay ghi đè. Mọi xử lý ghi ra `data/processed/`.
3. **Thời gian luôn là UTC**, kiểu `pandas.Timestamp` có timezone. Không dùng giờ địa phương.
4. **Luôn tính chi phí:** phí taker/maker, trượt giá, funding. Kết quả không có chi phí chỉ được in kèm nhãn "GROSS".
5. **Hàm tín hiệu dùng chung** cho backtest và live. Không viết hai bản.
6. **Mỗi lần chạy backtest được ghi vào `research/trials.csv`** (thời gian, chiến lược, tham số, khoảng dữ liệu, kết quả). Số lần thử là dữ liệu, không được giấu, và phải được dùng khi đánh giá kết quả (SPEC mục 6, Tầng B).
7. **Có test mới xong.** Logic mới phải có test trong `tests/`. Không sửa test cho khớp code sai.

## Quy ước code
- Python 3.11+, pandas, numpy, pyarrow (Parquet), pytest. Thêm thư viện mới phải hỏi trước.
- Kết nối sàn: `ccxt` (chỉ dùng ở module live).
- Hàm thuần (pure function) khi có thể: nhận DataFrame, trả DataFrame, không đổi input.
- Không tạo class/abstraction khi một hàm là đủ. Không làm tính năng chưa có trong SPEC.
- Cấu hình chiến lược bằng dict/YAML, không hard-code tham số trong logic.
- Không bao giờ commit API key. Key đọc từ `.env` (đã có trong `.gitignore`).

## Cách làm việc
- Làm **một module mỗi lần**, theo thứ tự trong `SPEC.md`. Lập kế hoạch trước, chờ duyệt, rồi mới code.
- Xong module: chạy `pytest`, báo kết quả thật (kể cả test fail), cập nhật mục "Trạng thái" trong SPEC.
- Gặp chỗ không chắc (ví dụ cách tính funding): hỏi, không đoán.

## Lệnh thường dùng
- Test: `pytest -q`
- Tải dữ liệu: `python -m lab.data.download --symbol BTCUSDT --interval 1h --start 2021-01-01`
