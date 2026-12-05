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
- Ưu tiên tên hàm, biến và cấu trúc code tự giải thích.
- Không viết comment lặp lại nội dung code.
- Không viết comment dài để giải thích logic hiển nhiên.
- Tuy nhiên, phải ghi chú ngắn cho công thức toán
  phức tạp, giả định tài chính và quy tắc xử lý
  không thể suy ra chỉ từ tên hàm.

## Cách làm việc
- Trước khi tiến hành là m hãy ghi "Nguyen,tôi sẽ bắt đầu làm"(bắt buộc không đổi)
- Làm **một module mỗi lần**, theo thứ tự trong `SPEC.md`. Lập kế hoạch trước, chờ duyệt, rồi mới code.
- Xong module: chạy `pytest`, báo kết quả thật (kể cả test fail), cập nhật mục "Trạng thái" trong SPEC.
- Gặp chỗ không chắc (ví dụ cách tính funding): hỏi, không đoán.

## Lệnh thường dùng
- Test: `pytest -q`
- Tải dữ liệu: `python -m lab.data.download --symbol BTCUSDT --interval 1h --start 2021-01-01`
- Chạy lại một bài nghiên cứu: `python -m research.articleN.run` (N = 1–6, 8, 9).

## Cấu trúc thư mục
- `lab/` code dùng chung (data, signals, backtest, validation); `tests/` test.
- `research/articleN/` mỗi bài một thư mục: `run.py`, `design.md` (khai báo trước), `report.md` (kết quả).
- `research/trials.csv` nhật ký mọi lần thử; `research/trades/` trade log theo trial; `research/data_quality/` báo cáo dữ liệu.
- `research/archive/` bài 7, 10, 11 đã bỏ: chỉ giữ trên máy, không đưa lên git (trial vẫn trong `trials.csv`).
- `data/` (không lên git): `raw/` bất biến, `processed/` đọc bằng `lab.data.store.load()`.

## 8. GIT SAFETY:
- Không tự commit hoặc push khi chưa có sự đồng ý rõ ràng.
- Không tự ý git reset, rebase, force push hoặc xóa lịch sử.
- Trước khi sửa code phải kiểm tra git status.
- Không ghi đè thay đổi chưa commit của chủ dự án.
- Chỉ commit khi chủ dự án yêu cầu.

## 9. HOLDOUT PROTECTION:
- Không dùng holdout để thiết kế tín hiệu, chọn tham số hoặc tối ưu chiến lược.
- Không được xem kết quả holdout nhiều lần để điều chỉnh chiến lược.
- Mọi báo cáo nghiên cứu phải ghi rõ khoảng dữ liệu được sử dụng.
- Không thay đổi holdout cutoff nếu chưa được chủ dự án phê duyệt.
- Chỉ sử dụng holdout cho đánh giá cuối cùng theo quy trình SPEC.

## EXECUTION REALISM:
- Phân biệt trigger price và execution price.
- Stop-loss kích hoạt theo Mark Price nếu SPEC quy định.
- Không mặc định giá khớp lệnh bằng giá kích hoạt stop.
- Mô hình hóa slippage khi thoát lệnh.
- Funding phải sử dụng fundingTime và fundingRate thực tế.
- Không hard-code funding interval 8 giờ.
- Nếu có leverage, phải xét margin và liquidation.
- Không tự đặt giá thay thế khi dữ liệu thiếu mà chưa được duyệt.

## RESEARCH TRACEABILITY:
Mỗi lần backtest cần lưu:
- UTC timestamp và trial_id.
- Strategy name và strategy version.
- Toàn bộ parameters.
- Timeframe và khoảng dữ liệu.
- Data version hoặc data hash.
- Fee, slippage, funding configuration.
- GROSS và NET performance.
- Kết quả và trạng thái chạy, kể cả thất bại.

Không xóa hoặc ghi đè trial cũ.
Mọi lần thử tham số đều phải được tính đến khi đánh giá multiple testing.
khác note hoặc tên trong code phải thực hiện bằng tiếng Anh , không bỏ tiếng Việt vào với bất kì hình thức nào

- Trước khi tiến hành là m hãy ghi "Nguyen,tôi sẽ bắt đầu làm"(bắt buộc không đổi)