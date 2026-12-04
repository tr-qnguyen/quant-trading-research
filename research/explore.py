"""Module 2 — khám phá thống kê ngoài holdout. Chạy: python -m research.explore
Xuất research/module2_report.md + research/fig/*.png. Chạy lại ra cùng kết quả (không có ngẫu nhiên)."""
from pathlib import Path
from statistics import NormalDist

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from lab.data.store import holdout_start, load
from lab.validation import stats

OUT = Path(__file__).parent
FIG = OUT / "fig"
CONFIG = {
    "acf_lags": 48,
    "vol_window_days": 30,
    # Định nghĩa trạng thái TẠM (Module 3 chốt). Ngưỡng chọn trước khi xem kết quả, không tối ưu.
    "regime_ma": {"ma_long": 200, "ma_mid": 50, "slope_n": 20, "slope_min": 0.01},
    "regime_momentum": {"n": 60, "thr": 0.10},
}


def fmt_table(df, floatfmt="{:.4g}"):
    cols = [str(c) for c in df.columns]
    lines = ["| | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for i, row in df.iterrows():
        cells = [floatfmt.format(v) if isinstance(v, (float, np.floating)) else str(v) for v in row]
        lines.append(f"| {i} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def plot_dist(r, name):
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4))
    z = (r - r.mean()) / r.std()
    a.hist(z, bins=200, density=True, alpha=0.6, label="thực tế")
    x = np.linspace(-6, 6, 400)
    a.plot(x, np.exp(-x**2 / 2) / np.sqrt(2 * np.pi), "r", label="chuẩn N(0,1)")
    a.set(xlim=(-6, 6), yscale="log", ylim=(1e-5, 1), title=f"{name}: mật độ (trục log)", xlabel="z-score")
    a.legend()
    zs = np.sort(z.values)
    q = [NormalDist().inv_cdf((i + 0.5) / len(zs)) for i in range(len(zs))]
    b.plot(q, zs, ".", ms=2)
    b.plot([-5, 5], [-5, 5], "r")
    b.set(title=f"{name}: QQ-plot vs chuẩn", xlabel="phân vị chuẩn", ylabel="phân vị thực tế")
    fig.tight_layout()
    fig.savefig(FIG / f"dist_{name}.png", dpi=110)
    plt.close(fig)


def plot_acf(r, name, lags):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.5))
    for ax, x, t in ((axes[0], r, "r"), (axes[1], r.abs(), "|r|")):
        b = stats.acf_bands(x, lags)
        ax.bar(range(1, lags + 1), stats.acf(x, lags), width=0.6)
        for col, style in (("standard", "k--"), ("robust", "r-")):
            ax.plot(b.index, b[col], style, lw=1, label=f"dải 95% {col}")
            ax.plot(b.index, -b[col], style, lw=1)
        ax.set(title=f"{name}: ACF của {t}", xlabel="lag")
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG / f"acf_{name}.png", dpi=110)
    plt.close(fig)


def main():
    FIG.mkdir(exist_ok=True)
    cut = holdout_start()
    h1 = load("BTCUSDT_last_1h")
    qqq = load("QQQ_1d")
    bars = {"BTC_1h": h1, "BTC_4h": stats.resample_ohlc(h1, "4h"), "BTC_1d": stats.resample_ohlc(h1, "1D")}
    rets = {k: stats.log_returns(v.close) for k, v in bars.items()}
    rets["QQQ_1d"] = stats.log_returns(qqq.close_adj)
    ppy = {"BTC_1h": 24 * 365, "BTC_4h": 6 * 365, "BTC_1d": 365, "QQQ_1d": 252}
    lags = CONFIG["acf_lags"]
    rep = [f"# Module 2 — Khám phá thống kê\n",
           f"- Dữ liệu: BTCUSDT {h1.index[0]:%Y-%m-%d} → {h1.index[-1]:%Y-%m-%d}; QQQ {qqq.index[0]:%Y-%m-%d} → "
           f"{qqq.index[-1]:%Y-%m-%d}. Holdout (≥ {cut:%Y-%m-%d}) đã cắt bởi `load()`.",
           "- BTC 4h/1d gộp từ 1h (nến thiếu giờ bị bỏ: "
           + ", ".join(f"{k} {len(v)} nến" for k, v in bars.items()) + "). QQQ dùng `close_adj` (split + cổ tức).",
           "- Return = log return. Chỉ là thống kê mô tả, **không** phải kết quả chiến lược; không ghi `trials.csv`.",
           f"- Cấu hình: `{CONFIG}`\n"]

    # 1. Phân phối
    desc = pd.DataFrame({k: stats.describe_returns(r, ppy[k]) for k, r in rets.items()})
    rep += ["## 1. Phân phối return\n", fmt_table(desc),
            "\n`>ksd_obs` = số lần |r − mean| > k·std thực tế; `>ksd_normal` = số lần kỳ vọng nếu return là phân phối "
            "chuẩn. `hill_alpha` = chỉ số đuôi Hill (5% đuôi |r|): đuôi P(|r|>x) ~ x^−α, α càng nhỏ đuôi càng dày; "
            "α < 4 nghĩa là kurtosis lý thuyết không hữu hạn → con số kurtosis mẫu không ổn định.\n"]
    for k, r in rets.items():
        plot_dist(r, k)
        rep.append(f"![{k}](fig/dist_{k}.png)")

    # 2–3. Autocorrelation và volatility clustering
    rows = {}
    for k, r in rets.items():
        rho, rho_abs, b = stats.acf(r, lags), stats.acf(r.abs(), lags), stats.acf_bands(r, lags)
        rows[k] = {"acf_r_lag1": rho[1], "dải_chuẩn": b.standard.iloc[0], "dải_robust_lag1": b.robust.iloc[0],
                   f"số lag ngoài dải chuẩn (/{lags})": int((rho.abs() > b.standard).sum()),
                   f"số lag ngoài dải robust (/{lags})": int((rho.abs() > b.robust).sum()),
                   "acf_abs_r_lag1": rho_abs[1], f"acf_abs_r_lag{lags}": rho_abs[lags]}
        plot_acf(r, k, lags)
    rep += ["\n## 2. Autocorrelation của return và 3. Volatility clustering\n", fmt_table(pd.DataFrame(rows)),
            f"\nKỳ vọng ngẫu nhiên: ~5% số lag ({lags * 0.05:.1f}/{lags}) nằm ngoài dải 95% dù không có tự tương quan thật. "
            "Dải chuẩn ±1.96/√n giả định i.i.d.; khi có volatility clustering dải robust mới đúng. "
            "ACF của |r| dương và giảm chậm = volatility clustering.\n"]
    rep += [f"![{k}](fig/acf_{k}.png)" for k in rets]
    vol = rets["BTC_1d"].rolling(CONFIG["vol_window_days"]).std() * np.sqrt(365)
    vq = rets["QQQ_1d"].rolling(21).std() * np.sqrt(252)
    fig, ax = plt.subplots(figsize=(11, 3.5))
    ax.plot(vol, label=f"BTC ({CONFIG['vol_window_days']} ngày)")
    ax.plot(vq[vq.index >= vol.index[0]], label="QQQ (21 phiên)")
    ax.set(title="Volatility năm hóa (rolling)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG / "rolling_vol.png", dpi=110)
    plt.close(fig)
    rep.append("\n![rolling vol](fig/rolling_vol.png)\n")

    # 4. Trạng thái thị trường BTC D1
    close = bars["BTC_1d"].close
    regimes = {"MA": stats.regime_ma(close, CONFIG["regime_ma"]),
               "Momentum": stats.regime_momentum(close, CONFIG["regime_momentum"])}
    next_r = rets["BTC_1d"].shift(-1)  # return ngày t+1 theo trạng thái ngày t (trạng thái chỉ dùng dữ liệu ≤ t)
    rep.append("## 4. Trạng thái thị trường BTC (D1) — định nghĩa TẠM\n")
    for name, lab in regimes.items():
        valid = lab.dropna()
        sp = stats.spell_lengths(lab).groupby("label").length
        t = pd.DataFrame({"% thời gian": valid.value_counts(normalize=True) * 100,
                          "số đợt": sp.size(), "độ dài TB (ngày)": sp.mean(), "dài nhất": sp.max(),
                          "r(t+1) TB %": next_r.groupby(valid).mean() * 100,
                          "r(t+1) std %": next_r.groupby(valid).std() * 100})
        counts = stats.markov_counts(lab)
        P = stats.transition_probs(counts)
        dwell = pd.DataFrame({"P(ở lại)": pd.Series(np.diag(P.reindex(columns=P.index, fill_value=0)), index=P.index),
                              "1/(1−P) ngày": stats.dwell_time(P), "đợt thực tế TB (ngày)": sp.mean()})
        mt = stats.markov_order_test(lab)
        rep += [f"### {name} ({valid.index[0]:%Y-%m-%d} → {valid.index[-1]:%Y-%m-%d}, {len(valid)} ngày)\n",
                fmt_table(t),
                "\n**Markov chain (nhãn TẠM — tính lại khi Module 3 chốt regime)**\n",
                "Số lần chuyển (hàng = hôm qua, cột = hôm nay):\n", fmt_table(counts),
                "\nP(hôm nay | hôm qua) %:\n", fmt_table(P * 100, "{:.1f}"),
                "\nThời gian ở lại kỳ vọng 1/(1−P_ii):\n",
                fmt_table(dwell, "{:.2f}"),
                "\nHai cột cuối khớp **theo cấu tạo**, không phải bằng chứng Markov: P_ii ước lượng từ chính các đợt "
                "đó nên 1/(1−P̂) = số ngày / số lần rời đi ≈ độ dài đợt TB (lệch nhỏ do đợt cuối chưa kết thúc). "
                "Kiểm tra thật là G² dưới đây.\n",
                f"\nKiểm tra tính Markov (H0: bậc 1 đủ, hôm kia không thêm thông tin): "
                f"G² = {mt['G2']:.1f}, df = {mt['df']}, p = {mt['p_value']:.3g}, n = {mt['n']} bộ ba.\n"]
    both = pd.concat(regimes, axis=1).dropna()
    rep += ["### Hai định nghĩa đồng ý đến đâu (% số ngày, hàng = MA, cột = Momentum)\n",
            fmt_table(pd.crosstab(both.MA, both.Momentum, normalize="all") * 100, "{:.1f}"),
            "\n`r(t+1)` chỉ để mô tả: ước lượng từ ít đợt, các ngày phụ thuộc nhau, không có kiểm định — "
            "**không** dùng làm bằng chứng edge.\n"]
    colors = {"up": "#2a9d8f", "pullback_up": "#a8dadc", "down": "#e63946", "pullback_down": "#f4a3a8", "range": "#cccccc"}
    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    for ax, (name, lab) in zip(axes, regimes.items()):
        ax.plot(close, "k", lw=0.8)
        ax.set(yscale="log", title=f"BTC D1 — trạng thái {name}")
        for state, c in colors.items():
            ax.fill_between(close.index, 0, 1, where=(lab == state).values, color=c, alpha=0.6,
                            transform=ax.get_xaxis_transform(), label=state, lw=0)
        ax.legend(fontsize=7, ncol=5)
    fig.tight_layout()
    fig.savefig(FIG / "regimes.png", dpi=110)
    plt.close(fig)
    rep.append("![regimes](fig/regimes.png)\n")

    (OUT / "module2_report.md").write_text("\n".join(rep), encoding="utf-8")
    print("Wrote", OUT / "module2_report.md")


if __name__ == "__main__":
    main()
