"""Thống kê mô tả cho Module 2 (khám phá dữ liệu). Hàm thuần: không sửa input."""
import math

import numpy as np
import pandas as pd

RULE_BARS = {"4h": 4, "1D": 24}  # số nến 1h trong một nến khung lớn


def log_returns(close):
    """r_t = ln(P_t / P_{t-1})."""
    return np.log(close).diff().dropna()


def resample_ohlc(df, rule):
    """Gộp nến 1h thành khung lớn (nhãn = giờ mở). Bỏ nến khung lớn thiếu nến 1h, không bù."""
    g = df.resample(rule, label="left", closed="left")
    out = g.agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    return out[g.size() == RULE_BARS[rule]]


def hill_alpha(r, tail_frac=0.05):
    """Chỉ số đuôi Hill trên |r|: đuôi P(|r|>x) ~ x^-alpha. alpha nhỏ = đuôi càng dày (chuẩn: alpha = vô cùng)."""
    x = np.sort(np.abs(np.asarray(r)))[::-1]
    k = int(len(x) * tail_frac)
    return 1.0 / np.mean(np.log(x[:k] / x[k]))


def describe_returns(r, periods_per_year):
    """Mô tả phân phối return, kèm so sánh với phân phối chuẩn cùng mean/std."""
    n, s = len(r), r.std()
    skew, kurt = r.skew(), r.kurt()  # kurt = excess kurtosis (chuẩn = 0)
    jb = n / 6 * (skew**2 + kurt**2 / 4)
    z = ((r - r.mean()) / s).abs()
    out = {
        "n": n, "mean": r.mean(), "std": s, "ann_vol": s * math.sqrt(periods_per_year),
        "skew": skew, "excess_kurt": kurt, "jarque_bera": jb,
        # χ² với 2 bậc tự do có CDF đóng: p = e^(-JB/2)
        "jb_pvalue": math.exp(-jb / 2), "hill_alpha": hill_alpha(r),
        "min": r.min(), "q0.1%": r.quantile(0.001), "q1%": r.quantile(0.01),
        "q99%": r.quantile(0.99), "q99.9%": r.quantile(0.999), "max": r.max(),
    }
    for k in (3, 4, 5):
        out[f">{k}sd_obs"] = int((z > k).sum())
        out[f">{k}sd_normal"] = n * math.erfc(k / math.sqrt(2))  # P(|Z|>k) nếu chuẩn
    return out


def acf(x, lags):
    """rho_k = sum (x_t - m)(x_{t-k} - m) / sum (x_t - m)^2, k = 1..lags."""
    e = np.asarray(x, dtype=float) - np.mean(x)
    d = np.sum(e**2)
    return pd.Series([np.sum(e[k:] * e[:-k]) / d for k in range(1, lags + 1)], index=range(1, lags + 1))


def acf_bands(x, lags, z=1.96):
    """Dải tin cậy 95% cho rho_k khi giả thuyết 'không tự tương quan' đúng.
    standard: z/sqrt(n) — chỉ đúng khi return i.i.d.
    robust:   z*sqrt(sum e_t^2 e_{t-k}^2)/sum e_t^2 — vẫn đúng khi phương sai thay đổi (volatility clustering).
    """
    e = np.asarray(x, dtype=float) - np.mean(x)
    d = np.sum(e**2)
    robust = [z * math.sqrt(np.sum(e[k:] ** 2 * e[:-k] ** 2)) / d for k in range(1, lags + 1)]
    return pd.DataFrame({"standard": z / math.sqrt(len(e)), "robust": robust}, index=range(1, lags + 1))


def regime_ma(close, cfg):
    """Trạng thái theo MA (định nghĩa TẠM, Module 3 mới chốt). Chỉ dùng dữ liệu <= t.
    up/down: close so với MA dài và độ dốc MA dài (% thay đổi trong slope_n nến) vượt ngưỡng.
    pullback_up: đang up nhưng close < MA trung; pullback_down: đang down nhưng close > MA trung.
    range: còn lại. NaN trong giai đoạn khởi động MA.
    """
    ma_long = close.rolling(cfg["ma_long"]).mean()
    ma_mid = close.rolling(cfg["ma_mid"]).mean()
    slope = ma_long.pct_change(cfg["slope_n"], fill_method=None)
    up = (close > ma_long) & (slope > cfg["slope_min"])
    down = (close < ma_long) & (slope < -cfg["slope_min"])
    lab = pd.Series("range", index=close.index, dtype=object)
    lab[up] = np.where(close[up] < ma_mid[up], "pullback_up", "up")
    lab[down] = np.where(close[down] > ma_mid[down], "pullback_down", "down")
    lab[slope.isna() | ma_mid.isna()] = np.nan
    return lab


def regime_momentum(close, cfg):
    """Trạng thái theo lợi nhuận n nến: > +thr up, < -thr down, còn lại range."""
    ret = close / close.shift(cfg["n"]) - 1
    lab = pd.Series(np.where(ret > cfg["thr"], "up", np.where(ret < -cfg["thr"], "down", "range")),
                    index=close.index, dtype=object)
    lab[ret.isna()] = np.nan
    return lab


def spell_lengths(labels):
    """Độ dài mỗi đợt trạng thái liên tiếp: DataFrame(label, length)."""
    s = labels.dropna()
    spell_id = (s != s.shift()).cumsum()
    g = s.groupby(spell_id)
    return pd.DataFrame({"label": g.first().values, "length": g.size().values})


def markov_counts(labels, order=1, step=pd.Timedelta("1D")):
    """Đếm số lần chuyển trạng thái. Hàng = trạng thái `order` bước trước (bậc 2: (hôm kia, hôm qua)), cột = hôm nay.
    Chỉ đếm khi các ngày liền nhau đúng `step` — chỗ hổng dữ liệu không bị tính thành một lần chuyển.
    """
    s = labels.dropna()
    t = s.index.to_series()
    ok = pd.Series(True, index=s.index)
    for k in range(1, order + 1):
        ok &= (t - t.shift(k)) == k * step
    lags = [s.shift(k)[ok].rename(f"t-{k}") for k in range(order, 0, -1)]
    return pd.crosstab(lags, s[ok].rename("t"))


def transition_probs(counts):
    """P(hôm nay = k | hàng) = số lần chuyển / tổng số lần ở trạng thái gốc."""
    return counts.div(counts.sum(axis=1), axis=0)


def dwell_time(P):
    """Thời gian ở lại kỳ vọng = 1/(1 - P_ii): số ngày ở lại ~ phân phối hình học với xác suất rời đi 1 - P_ii."""
    P = P.reindex(columns=P.index, fill_value=0.0)
    return pd.Series(1.0 / (1.0 - np.diag(P.values)), index=P.index)


def chi2_sf(x, df):
    """P(χ²_df > x) cho df nguyên, dạng đóng (không cần scipy).
    df chẵn: e^(-y) Σ_{m<df/2} y^m/m!;  df lẻ: erfc(√y) + e^(-y) Σ_{m=1}^{(df-1)/2} y^(m-1/2)/Γ(m+1/2), với y = x/2.
    """
    y = x / 2.0
    if df % 2 == 0:
        term, total = 1.0, 1.0
        for m in range(1, df // 2):
            term *= y / m
            total += term
        return math.exp(-y) * total
    term, total = math.sqrt(y) / math.gamma(1.5), 0.0
    for m in range(1, (df - 1) // 2 + 1):
        total += term
        term *= y / (m + 0.5)
    return math.erfc(math.sqrt(y)) + math.exp(-y) * total


def markov_order_test(labels, step=pd.Timedelta("1D")):
    """Kiểm định tỉ số hợp lý H0: chuỗi Markov bậc 1 (trạng thái hôm kia không đổi xác suất ngày mai).
    G² = 2 Σ n_ijk ln( P̂(k|i,j) / P̂(k|j) ), i = hôm kia, j = hôm qua, k = hôm nay; cả hai P̂ ước lượng trên cùng bộ ba.
    Dưới H0, G² ~ χ²(df), df = Σ_j (số i có mẫu − 1)(số k có mẫu − 1) (bỏ ô cấu trúc bằng 0).
    """
    n = markov_counts(labels, order=2, step=step)
    p2 = transition_probs(n)
    n_jk = n.groupby(level="t-1").sum()
    p1 = transition_probs(n_jk).reindex(n.index.get_level_values("t-1"))
    p1.index = n.index
    mask = n.values > 0
    g2 = 2.0 * float(np.sum(n.values[mask] * np.log(p2.values[mask] / p1.values[mask])))
    df = 0
    for j, sub in n.groupby(level="t-1"):
        df += max((sub.sum(axis=1) > 0).sum() - 1, 0) * max((sub.sum(axis=0) > 0).sum() - 1, 0)
    return {"G2": g2, "df": int(df), "p_value": chi2_sf(g2, df) if df > 0 else float("nan"), "n": int(n.values.sum())}
