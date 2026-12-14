# Giao thức mở holdout — khai báo 2026-12-07, TRƯỚC khi xem bất kỳ số liệu nào của holdout

## Quyết định
Chủ dự án (2026-12-07): "nghe phản khoa học nhưng dùng holdout đi". Lý do: muốn có kết quả cuối dù chưa có ứng viên
nào đạt tiêu chí ngoài mẫu. Ghi rõ: **đây là mở holdout cho các luật KHÔNG đạt**, khác quy trình SPEC mục 3 (chỉ mở
cho ứng viên đã đạt). Hệ quả đã chấp nhận: sau lần này, khoảng 2025-12-03 → 2026-12-02 **không còn là holdout** cho
mọi ý tưởng dựa trên giá/volume của BTC, NQ, ES. (Nghiên cứu L2 tương lai dùng dữ liệu tự ghi từ 2026-12-07, nằm ngoài
khoảng này, nên không bị ảnh hưởng.)

## Cái được chấm — luật đóng băng, không sửa
| Họ | Luật | Số test | Code |
|---|---|---|---|
| A13 | Bài 13 lớp 1: 4 biến thể (B+L, B, A+L, A) × BTC, NQ, ES, tham số mặc định | 12 | `research/article13/run.py`, `lab/signals/momentum.py`, engine 0.3.0, `futures_d1.py` |
| A14 | Bài 14 bước 1: LB0–2, AR0–2 × M5, M15, H1, lọc bias B+L, cửa sổ 09:00–12:00 NY, 1 sự kiện/ngày | 18 | `research/article14/run.py`, `lab/signals/entry.py` |

Không thêm biến thể, không đổi tham số, không chạy độ nhạy trên holdout.

## Dữ liệu và cách tính
- Khoảng holdout: lệnh / sự kiện có thời điểm vào **từ 2025-12-03 00:00 UTC đến hết 2026-12-02**. Tín hiệu được tính
  trên toàn bộ chuỗi (cần lịch sử khởi động: momentum 130 ngày, phân vị 96 nến), nhưng chỉ lệnh/sự kiện vào lệnh
  trong khoảng holdout được tính. Lệnh vào trước 2025-12-03 không tính, kể cả khi thoát trong holdout.
- A13: R NET mỗi lệnh; p = block bootstrap (khối 5/10/20, lấy p lớn nhất), H0: EV ≤ 0; Holm trên 12.
- A14: lợi nhuận GROSS 4h (bps); p như trên với H0: mean ≤ 12 bps; Holm trên 18.
- Ghi mỗi test một dòng `trials.csv` với `"period": "holdout"`.

## Tiêu chí (giống khai báo gốc, bỏ phần train/validation)
- Một luật **đạt holdout** khi Holm p < 0.05 và trung bình vượt ngưỡng (A13: > 0R; A14: > 12 bps).
- **Nói trước về độ mạnh:** 12 tháng chỉ cho khoảng 10–20 lệnh mỗi biến thể A13 (BTC), ~8 lệnh NQ/ES, và 5–30
  sự kiện mỗi test A14. Gần như chắc chắn không đủ để đạt Holm, kể cả khi có edge nhỏ. Một kết quả dương trên holdout
  với ít lệnh **không** được coi là bằng chứng edge, và không được dùng để chọn hay chỉnh luật sau đó.

## Phiên bản code đóng băng (SHA-256, 16 ký tự đầu, trước khi thêm chế độ holdout vào run.py)
| File | Hash |
|---|---|
| `lab/signals/momentum.py` | `86f33447a70e62b9` |
| `lab/signals/structure.py` | `b18eab297a1b2b10` |
| `lab/signals/entry.py` | `d6f5e950e2c728fe` |
| `lab/signals/liquidity.py` | `8dbf7d80afc5bcc0` |
| `lab/signals/mtf.py` | `b113e64bf3330112` |
| `lab/backtest/engine.py` | `a0b3cf83e56f6f88` |
| `lab/backtest/futures_d1.py` | `3afef503d9401d45` |
| `lab/data/us_calendar.py` | `310bdcb62fa59973` |
| `research/article13/run.py` | `d7b4a0153953eb0b` |
| `research/article14/run.py` | `b273d0b9c4031671` |
| `research/article13/design.md` | `dc1a3a12cb4731aa` |
| `research/article14/design.md` | `a8c0bfa6e2d03a7f` |

Thay đổi duy nhất được phép trong run.py: thêm tham số đọc dữ liệu holdout và lọc theo khoảng thời gian; tín hiệu,
engine và thống kê giữ nguyên. Kiểm tra: chạy lại chế độ cũ phải ra đúng số lệnh/sự kiện như các trial đã ghi.
