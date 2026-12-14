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
- **2026-12-07 — ĐÃ MỞ (lần duy nhất)**, theo quyết định chủ dự án ("nghe phản khoa học nhưng dùng holdout đi"), cho các
  luật KHÔNG đạt ngoài mẫu. Giao thức khai báo trước: `research/holdout_opening.md`. Trial: T00167–T00178 (bài 13,
  BTC/NQ/ES), T00179 (lần chạy bài 14 lỗi, không in kết quả), T00180–T00197 (bài 14, BTC). Báo cáo:
  `research/article13/holdout_report.md`, `research/article14/holdout_report.md`.
- Kết quả: **không luật nào đạt** (đều < 100 lệnh/sự kiện theo tiêu chí gốc; Holm p = 1.0 trừ hai test có 3–5 lệnh
  nơi bootstrap suy biến cho p = 0, không có giá trị).
- **Từ nay khoảng 2025-12-03 → 2026-12-02 không còn là holdout** cho ý tưởng dựa trên giá/volume của BTC, NQ, ES.
  Ý tưởng mới cần holdout mới (ví dụ dữ liệu sau 2026-12-07, kể cả L2 tự ghi).
