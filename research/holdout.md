# Holdout — dữ liệu bị khóa

holdout_start: 2025-12-03T00:00:00Z

- Khóa ngày: 2026-12-03 (lần tải dữ liệu đầu tiên). Mốc = ngày khóa − 12 tháng.
- Mọi dữ liệu có thời điểm ≥ `holdout_start` bị loại khi đọc bằng `lab.data.store.load()`.
  Muốn đọc phải gọi rõ `include_holdout=True`.
- **Quy tắc (SPEC mục 3):** không vẽ, không thống kê, không backtest trên holdout cho đến khi chiến lược
  đã chốt. Mở **một lần duy nhất**, ghi vào `research/trials.csv`, không chỉnh chiến lược sau khi mở.
- **Miễn:** QQQUSDT (niêm yết 2026-04-06, toàn bộ lịch sử nằm trong holdout). Chỉ dùng để so sánh với
  QQQ ETF, không xây hay trade chiến lược trên nó, nên không khóa.

## Nhật ký mở holdout
(chưa mở)
