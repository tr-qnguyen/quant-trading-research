"""Lưu/đọc dữ liệu đã xử lý và khóa holdout (SPEC mục 3).

load() là hàm đọc DUY NHẤT cho các module sau — mặc định cắt bỏ khoảng holdout.
"""
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
HOLDOUT_FILE = ROOT / "research" / "holdout.md"
# QQQUSDT chỉ để so sánh, không xây chiến lược -> không khóa (quyết định của chủ dự án, ghi trong holdout.md).
HOLDOUT_EXEMPT = ("QQQUSDT",)


def save_processed(df, name, processed_dir=PROCESSED):
    Path(processed_dir).mkdir(parents=True, exist_ok=True)
    path = Path(processed_dir) / f"{name}.parquet"
    df.to_parquet(path)
    return path


def holdout_start(path=HOLDOUT_FILE):
    m = re.search(r"^holdout_start:\s*(\S+)", Path(path).read_text(encoding="utf-8"), re.M)
    if not m:
        raise ValueError(f"Không tìm thấy dòng 'holdout_start:' trong {path}")
    return pd.Timestamp(m.group(1)).tz_convert("UTC")


def lock_holdout(now, path=HOLDOUT_FILE):
    """Ghi mốc holdout = now − 12 tháng (làm tròn về 00:00 UTC). Chỉ làm một lần: file đã có thì báo lỗi."""
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"{path} đã tồn tại — mốc holdout chỉ được khóa một lần")
    start = (pd.Timestamp(now).tz_convert("UTC") - pd.DateOffset(months=12)).floor("D")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"""# Holdout — dữ liệu bị khóa

holdout_start: {start.strftime('%Y-%m-%dT%H:%M:%SZ')}

- Khóa ngày: {pd.Timestamp(now).tz_convert('UTC'):%Y-%m-%d} (lần tải dữ liệu đầu tiên). Mốc = ngày khóa − 12 tháng.
- Mọi dữ liệu có thời điểm ≥ `holdout_start` bị loại khi đọc bằng `lab.data.store.load()`.
  Muốn đọc phải gọi rõ `include_holdout=True`.
- **Quy tắc (SPEC mục 3):** không vẽ, không thống kê, không backtest trên holdout cho đến khi chiến lược
  đã chốt. Mở **một lần duy nhất**, ghi vào `research/trials.csv`, không chỉnh chiến lược sau khi mở.
- **Miễn:** QQQUSDT (niêm yết 2026-04-06, toàn bộ lịch sử nằm trong holdout). Chỉ dùng để so sánh với
  QQQ ETF, không xây hay trade chiến lược trên nó, nên không khóa.

## Nhật ký mở holdout
(chưa mở)
""", encoding="utf-8")
    return start


def load(name, include_holdout=False, processed_dir=PROCESSED, holdout_path=HOLDOUT_FILE):
    """Đọc data/processed/{name}.parquet. Mặc định bỏ mọi dòng có thời điểm ≥ holdout_start."""
    df = pd.read_parquet(Path(processed_dir) / f"{name}.parquet")
    if include_holdout or name.startswith(HOLDOUT_EXEMPT):
        return df
    return df[df.index < holdout_start(holdout_path)]
