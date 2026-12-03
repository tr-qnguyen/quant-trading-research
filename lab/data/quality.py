"""Kiểm tra chất lượng dữ liệu (SPEC mục 3). Chỉ BÁO CÁO, không bao giờ sửa dữ liệu.

Mỗi hàm trả DataFrame cột check, time, detail — rỗng nghĩa là không có vấn đề.
"""
import numpy as np
import pandas as pd

COLUMNS = ["check", "time", "detail"]
STANDARD_INTERVALS_H = {1.0, 2.0, 4.0, 8.0}


def _issues(rows):
    return pd.DataFrame(rows, columns=COLUMNS)


def _rows(check, times, detail=""):
    return [(check, t, detail) for t in times]


def check_candles(df, freq=None, outlier_z=10.0):
    """Kiểm tra nến. freq (ví dụ '1h', '4h', '1D') bật kiểm tra gap và lệch lưới; None cho dữ liệu ngày có lịch nghỉ (QQQ)."""
    idx, rows = df.index, []
    if not isinstance(idx, pd.DatetimeIndex) or idx.tz is None or str(idx.tz) != "UTC":
        rows += _rows("mui_gio", [None], f"index phải là DatetimeIndex UTC, đang là tz={getattr(idx, 'tz', None)}")
    rows += _rows("trung_timestamp", idx[idx.duplicated()])
    rows += _rows("nguoc_thu_tu", idx[1:][np.diff(idx.asi8) < 0])
    if freq and isinstance(idx, pd.DatetimeIndex) and len(idx):
        rows += _rows("lech_luoi", idx[idx != idx.floor(freq)], f"không khớp lưới {freq} — nghi lệch múi giờ")
        full = pd.date_range(idx.min().floor(freq), idx.max(), freq=freq)
        rows += _rows("gap", full.difference(idx), f"thiếu nến {freq}")

    o, h, l, c = (df[k] for k in ["open", "high", "low", "close"])
    rows += _rows("thieu_gia_tri", idx[df[["open", "high", "low", "close"]].isna().any(axis=1)])
    rows += _rows("gia_khong_duong", idx[(df[["open", "high", "low", "close"]] <= 0).any(axis=1)])
    bad = (h < np.maximum(o, c)) | (l > np.minimum(o, c))
    rows += _rows("ohlc_sai", idx[bad], "high < max(open, close) hoặc low > min(open, close)")

    # Ngoại lai: |log return - trung vị| / (1.4826·MAD) > ngưỡng. MAD bền với chính các điểm ngoại lai.
    r = np.log(c.where(c > 0)).diff()
    med = r.median()
    mad = (r - med).abs().median()
    if mad and mad > 0:
        score = (r - med).abs() / (1.4826 * mad)
        flagged = score > outlier_z
        rows += [("ngoai_lai", t, f"log return {r[t]:+.4f}, điểm {score[t]:.1f}") for t in idx[flagged.to_numpy()]]
    return _issues(rows)


def check_funding(df):
    """Kiểm tra funding: trùng, thiếu giá trị, khoảng cách bất thường, và liệt kê lần đổi chu kỳ (8h->4h là hợp lệ)."""
    idx, rows = df.index, []
    rows += _rows("trung_timestamp", idx[idx.duplicated()])
    rows += _rows("nguoc_thu_tu", idx[1:][np.diff(idx.asi8) < 0])
    for col in ["rate", "mark_price"]:
        if col in df:
            rows += _rows("thieu_gia_tri", idx[df[col].isna().to_numpy()], f"{col} trống")
    # Binance ghi funding_time lệch vài mili giây -> làm tròn khoảng cách về phút trước khi so.
    hours = (idx.to_series().diff().iloc[1:] / pd.Timedelta(hours=1)).round(2)
    rows += [("chu_ky_bat_thuong", t, f"cách lần trước {v} giờ") for t, v in hours.items()
             if v not in STANDARD_INTERVALS_H]
    std = hours[hours.isin(STANDARD_INTERVALS_H)]
    changed = std[std != std.shift()].iloc[1:]
    rows += [("doi_chu_ky", t, f"chu kỳ đổi sang {v} giờ") for t, v in changed.items()]
    return _issues(rows)


def compare_sources(a, b, tol=1e-9, names=("A", "B")):
    """So hai nguồn trên cùng khoảng thời gian (ví dụ vision vs API): thời điểm chỉ có ở một bên, chênh giá tương đối > tol."""
    rows = _rows(f"chi_co_o_{names[0]}", a.index.difference(b.index))
    rows += _rows(f"chi_co_o_{names[1]}", b.index.difference(a.index))
    common = a.index.intersection(b.index)
    for col in a.columns.intersection(b.columns):
        x, y = a.loc[common, col], b.loc[common, col]
        rel = ((x - y).abs() / y.abs()).fillna(0)
        rows += [("lech_gia", t, f"{col}: {x[t]} vs {y[t]}") for t in common[(rel > tol).to_numpy()]]
    return _issues(rows)


def compare_returns(a_close, b_close, tol=0.01, names=("A", "B")):
    """So lợi nhuận ngày của hai chuỗi giá cùng theo một tài sản (ví dụ QQQ vs chỉ số NDX).

    Mức giá khác nhau (QQQ ≈ NDX/40) nên không so giá trực tiếp; so r = close_t/close_{t−1} − 1 trên các
    phiên chung. Lệch tuyệt đối > tol ở một ngày -> nghi một bên sai số liệu ngày đó.
    """
    common = a_close.index.intersection(b_close.index)
    ra, rb = a_close.loc[common].pct_change(), b_close.loc[common].pct_change()
    diff = (ra - rb).abs()
    return _issues([("lech_loi_nhuan", t, f"{names[0]} {ra[t]:+.2%} vs {names[1]} {rb[t]:+.2%}")
                    for t in common[(diff > tol).to_numpy()]])


def compare_last_mark(last, mark, tol=0.01):
    """Close của last price lệch mark price quá tol (mặc định 1%)."""
    common = last.index.intersection(mark.index)
    rel = (last.loc[common, "close"] / mark.loc[common, "close"] - 1).abs()
    return _issues([("last_mark_lech", t, f"lệch {rel[t]:.2%}") for t in common[(rel > tol).to_numpy()]])


def write_report(sections, path, notes=(), max_detail=20):
    """sections: {tên: (DataFrame dữ liệu hoặc None, DataFrame vấn đề)} -> file Markdown."""
    lines = ["# Báo cáo chất lượng dữ liệu", "",
             "Sinh tự động bởi `python -m lab.data.download`. Chỉ báo cáo, dữ liệu KHÔNG bị sửa.", "",
             "| Dataset | Số dòng | Từ | Đến | Vấn đề |", "|---|---|---|---|---|"]
    for name, (data, issues) in sections.items():
        counts = ", ".join(f"{k}: {v}" for k, v in issues["check"].value_counts().items()) or "không có"
        if data is None or data.empty:
            lines.append(f"| {name} | — | — | — | {counts} |")
        else:
            lines.append(f"| {name} | {len(data)} | {data.index.min()} | {data.index.max()} | {counts} |")
    if notes:
        lines += ["", "## Ghi chú", ""] + [f"- {n}" for n in notes]
    lines += ["", "## Chi tiết (tối đa %d dòng mỗi loại)" % max_detail]
    for name, (_, issues) in sections.items():
        if issues.empty:
            continue
        lines += ["", f"### {name}", "", "| check | time | detail |", "|---|---|---|"]
        for _, grp in issues.groupby("check", sort=False):
            lines += [f"| {r.check} | {r.time} | {r.detail} |" for r in grp.head(max_detail).itertuples()]
            if len(grp) > max_detail:
                lines.append(f"| {grp['check'].iloc[0]} | … | còn {len(grp) - max_detail} dòng nữa |")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
