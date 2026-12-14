"""Pre-session market summary for BTC, QQQUSDT and gold (NQ/ES archived, config kept) (SPEC section 11, live layer level 1): momentum on four horizons,
volatility regime, key liquidity levels, session times and data status. Descriptive only: it gives NO entry, stop or
target, because no setup has passed validation (articles 13-14). Every number comes from closed bars, and every block
carries a validation status (lab/live/checks.py): a block that fails is shown as its status and reason, not a number.

Run: python -m lab.live.presession   (or DesktopTrading.cmd, key 1) -> research/live/presession/*.html
Sources (full registry: research/asset_data_model_review.md section B):
- BTC, GOLD: Binance USD-M perps BTCUSDT / XAUUSDT, /fapi/v1/klines (last price), 1d and 15m, open-time UTC.
- NQ, ES momentum + volatility: Yahoo ^NDX / ^GSPC CASH INDEX daily closes (not futures).
- NQ, ES price, ATR, levels: ONE Yahoo micro futures contract (MNQ / MES, e.g. MNQZ26.CME), chosen by a volume
  crossover on closed sessions; never a stitched continuous series. Yahoo futures data lag ~10 min (measured).
Raw responses are saved under data/raw/live/presession/<run>/.
"""
from lab.live import mc_charts
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data import binance, cme_calendar, qqq
from lab.data.us_calendar import NYSE_HOLIDAYS
from lab.live import checks
from lab.live.checks import CLOSED, FAILED, INCOMPLETE, INSUFFICIENT, STALE, VALID, WARNING
from lab.signals import entry, momentum, structure, volatility

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "live" / "presession"
RAW = ROOT / "data" / "raw" / "live" / "presession"
NY, LONDON, VN = "America/New_York", "Europe/London", "Asia/Ho_Chi_Minh"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range={range}&interval={interval}"
BINANCE = {"BTC": "BTCUSDT", "QQQ": "QQQUSDT", "GOLD": "XAUUSDT"}          # USD-M perps, trade 24/7, UTC day bars
MARKETS = {"BTC": None, "QQQ": None, "GOLD": None, "NQ": ("%5ENDX", "MNQ", 2.0), "ES": ("%5EGSPC", "MES", 5.0)}
DISPLAYED = ("BTC", "QQQ", "GOLD")  # scope revision 2: NQ/ES archived; their config stays for re-activation
HORIZONS = {"long": 130, "mid": 65, "short": 14, "very_short": 2}       # article 13 defaults (SPEC 11, C1)
Z_SHOW = 0.5            # display threshold for the arrows only; not a validated rule (RQ-B1)
# research/momentum_lookback/report_20261209.md: no horizon predicted direction out of sample (T00299-T00304)
MOMENTUM_LABEL = "Descriptive, not validated"
# Article 13 bias A/B is a REJECTED rule (Holm p = 1.0 on 12 tests; holdout 2026-12-07 failed): still computed for the
# research tests, never shown as LONG / SHORT on the page (owner, 2026-12-14: no BUY/SELL from unvalidated rules).
BIAS_DISABLED = "DISABLED (rejected rule)"
PAST_MOVE = {"LONG": "UP", "SHORT": "DOWN", "NONE": "FLAT"}    # sign of the past mid-horizon return, not an order side
VOL_LOW, VOL_HIGH = 20, 80                                              # percentile bands of the asset's own history
STALE_MIN = {"BTC": 30, "QQQ": 30, "GOLD": 30, "NQ": 45, "ES": 45}
# Variance model per asset, chosen by article 15 (research/asset_data_model_review.md section F).
# clock "session": GOLD only -- Saturday and Sunday squared returns are added to Monday's session (method C).
# NQ/ES: GJR-GARCH(1,1), normal errors, the article 15 estimator itself (monthly refit, expanding window from 1999-01,
# same Yahoo daily history as the research): beats EWMA 0.94 on validation 2010-2025, Holm p < 0.001, and on the
# 2025-12 -> 2026-12 test year, which is the OPENED holdout.
VOL_MODEL = {"BTC": {"model": "EWMA", "lam": 0.94, "clock": "calendar"},
             "QQQ": {"model": "EWMA", "lam": 0.94, "clock": "calendar"},  # no model comparison on QQQUSDT (245 days)
             "GOLD": {"model": "EWMA", "lam": 0.94, "clock": "session"},
             "NQ": {"model": "GJR-N", "clock": "calendar"}, "ES": {"model": "GJR-N", "clock": "calendar"}}
MIN_SIGMA_OBS, MIN_PCT_OBS, PCT_WINDOW = 130, 250, 730
# Tail calibration of the model shown (observed / nominal frequency of |r| > 2.576 and > 3.291 sigma, validation period),
# written by research/article15/tail_risk.py --source v2. Used only if model, estimator and series match what runs here.
TAIL_CAL = ROOT / "research" / "article15" / "output" / "v2" / "tail_calibration.json"
DASH_MODEL = {"BTC": "EWMA94", "QQQ": "EWMA94", "GOLD": "EWMA94", "NQ": "GJR-N", "ES": "GJR-N"}
# Model comparison the page's choice rests on (article 15 re-run, estimator grid+pattern-v2, rule run.decide).
MODEL_SUMMARY = ROOT / "research" / "article15" / "output" / "v2" / "summary.json"
# Owner decisions on later comparisons (benchmark v3 picked EGARCH-N for NQ/ES, tied with GJR-N; the page keeps GJR-N).
MODEL_DECISION = ROOT / "research" / "article15" / "model_decision.json"
DASH_SERIES = {"BTC": "BTCUSDT-perp-1d-utc", "QQQ": "QQQUSDT-perp-1d-utc", "GOLD": "XAUUSDT-perp-session", "NQ": "NDX-yahoo-1d", "ES": "SPX-yahoo-1d"}
NOT_VALIDATED = "NOT VALIDATED"
GJR_MIN_DAYS = 750                       # article 15: first GJR fit after 750 returns
GJR_SPEC = ("GJR-GARCH(1,1), normal QML, variance targeting, estimator " + volatility.ESTIMATOR_VERSION +
            " (lab.signals.volatility.fit_garch_family); refit on the first trading day of each month, expanding window")
GJR_FALLBACK = "EWMA94"                  # article 15 incumbent, validated as the comparison baseline
NYSE_DAY = pd.offsets.CustomBusinessDay(holidays=sorted(NYSE_HOLIDAYS))   # 2026-2027 only; later years: weekdays
QUARTER_CODE = {3: "H", 6: "M", 9: "U", 12: "Z"}


# ---------------------------------------------------------------- volatility and momentum
def gold_sessions(close):
    """Map UTC calendar-day returns to trading sessions: Saturday and Sunday belong to the following Monday.
    Returns (session variance v_s = sum of r_d^2 over the session's days, session closes, sessions per return)."""
    r = np.log(close).diff().dropna()
    dow = r.index.day_of_week
    session = r.index + pd.to_timedelta(np.select([dow == 5, dow == 6], [2, 1], 0), unit="D")
    v = (r ** 2).groupby(session).sum()
    return v, pd.Series(session, index=r.index)


def sigma_path(close, market="BTC"):
    """EWMA sigma path; the last value is the forecast for the next observation (session), known now.
    Calendar clock: one observation per daily bar. Session clock (GOLD): one observation per Mon-Fri session."""
    cfg = VOL_MODEL.get(market, VOL_MODEL["BTC"])
    if cfg["clock"] == "session":
        x2, session = gold_sessions(close)
        if session.index[-1].day_of_week >= 5:           # last closed day is Sat/Sun: its Monday session is incomplete
            x2 = x2.iloc[:-1]                             # (article 15 E.3 scores complete sessions only)
    else:
        x2 = np.log(close).diff().dropna() ** 2
    nxt = x2.index[-1] + pd.Timedelta("3D" if cfg["clock"] == "session" and x2.index[-1].day_of_week == 4 else "1D")
    if cfg["model"] == "GJR-N":
        r = np.log(close).diff().dropna()
        nxt = r.index[-1] + NYSE_DAY
        try:
            h = gjr_path(r, nxt)
            out = np.sqrt(h)
            out.attrs.update(h.attrs)
            return out
        except ValueError as e:                  # failed fit: never reuse old parameters; validated fallback, labelled
            x2 = pd.concat([r ** 2, pd.Series([np.nan], index=[nxt])])
            out = np.sqrt(volatility.ewma_variance(x2, 0.94)).dropna()
            out.attrs.update(fallback=f"GJR fit failed ({e}); showing {GJR_FALLBACK} instead", forecast_for=str(nxt))
            return out
    x2 = pd.concat([x2, pd.Series([np.nan], index=[nxt])])          # slot for the next observation
    return np.sqrt(volatility.ewma_variance(x2, cfg["lam"])).dropna()


def gjr_path(r, nxt, keep=PCT_WINDOW + 40):
    """The article 15 estimator, unchanged (volatility.garch_family_forecast): GJR-GARCH(1,1), Gaussian QML, variance
    targeting, re-fitted on the first trading day of each month on ALL returns before that day (expanding window from
    the first return given), variance filtered from the first return. Value at t = variance forecast for t made with
    returns before t; the last value is the forecast for `nxt` (next NYSE session). Only refits of the last `keep` days
    are run, which leaves those values identical to a full run. h.attrs["fits"]: one record per refit used."""
    x = pd.concat([r, pd.Series([0.0], index=[nxt])])      # placeholder: the forecast for nxt never reads its return
    months = x.index.strftime("%Y-%m")
    starts = np.flatnonzero(np.r_[True, months[1:] != months[:-1]])
    first = starts[starts >= max(GJR_MIN_DAYS, len(x) - keep)]
    if not len(first):
        raise ValueError(f"GJR needs more than {GJR_MIN_DAYS} returns before a month start, got {len(r)}")
    h, params = volatility.garch_family_forecast(x, asym=True, dist="normal", min_days=int(first[0]))
    h = h.dropna()
    if not len(h) or not np.isfinite(h.to_numpy()).all() or (h <= 0).any() or h.index[-1] != nxt:
        raise ValueError("GJR forecast path not finite, not positive or missing the next session")
    fitted_at = pd.Timestamp.now(tz="UTC")
    h.attrs["fits"] = [{"refit_day": str(d), "fit_utc": str(fitted_at), "train_start": str(r.index[0]),
                        "train_end": str(r.index[r.index < d][-1]), "n_obs": int((r.index < d).sum()),
                        "alpha": float(p_.alpha), "beta": float(p_.beta), "gamma": float(p_.gamma), "var": float(p_["var"]),
                        "persistence": float(p_.alpha + p_.beta + p_.gamma / 2), "active_bounds": fit_bounds(p_),
                        "estimator": volatility.ESTIMATOR_VERSION, "spec": GJR_SPEC} for d, p_ in params.iterrows()]
    h.attrs["forecast_for"] = str(nxt)
    return h


def fit_bounds(p_):
    """Constraints the estimate lies on. alpha = 0 is a legitimate constrained optimum for equity indices (positive
    returns add no variance; research/asset_data_model_review.md F.3); recorded, shown, not treated as a failure."""
    pers = p_.alpha + p_.beta + p_.gamma / 2
    return [name for name, hit in (("alpha=0", p_.alpha <= 1e-12), ("alpha=0.3", p_.alpha >= 0.3 - 1e-12),
                                   ("beta=0.5", p_.beta <= 0.5 + 1e-12), ("gamma=0.3", p_.gamma >= 0.3 - 1e-12),
                                   ("persistence>=0.997", pers >= 0.997)) if hit]


def tail_warning(market, cal=None):
    """(status, text) for the tail line of the volatility block, from the versioned calibration artifact (TAIL_CAL).
    NOT VALIDATED when the artifact is missing, or was measured for another model, estimator or series."""
    tail = " Sigma is not a maximum move or a risk limit."
    if cal is None:
        try:
            cal = json.loads(TAIL_CAL.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return NOT_VALIDATED, "no tail calibration available (" + str(TAIL_CAL.name) + " missing)." + tail
    e = cal.get("assets", {}).get(market)
    if e is None:
        return NOT_VALIDATED, f"no tail calibration for {market}." + tail
    model = DASH_MODEL[market]
    if e.get("model") != model:
        return NOT_VALIDATED, f"calibration is for {e.get('model')}, the page runs {model}." + tail
    if model.startswith(("GJR", "GARCH")) and e.get("estimator") != volatility.ESTIMATOR_VERSION:
        return NOT_VALIDATED, (f"calibration made with estimator {e.get('estimator')}, the page fits with "
                               f"{volatility.ESTIMATOR_VERSION}: stale." + tail)
    if e.get("uses_test_year", True):
        return NOT_VALIDATED, "calibration includes the test year (holdout): not used." + tail
    ratios = (f"moves beyond 2.58 sigma happened {e['ratio 1%']}x, beyond 3.29 sigma {e['ratio 0.1%']}x as often as "
              f"a normal distribution implies ({model}, {e['period'][0]} to {e['period'][1]}, {e['days']} days)")
    if e.get("series") != DASH_SERIES[market]:
        return NOT_VALIDATED, (f"measured on {e.get('series')}, not on this series ({DASH_SERIES[market]}): "
                               f"proxy only, {ratios}." + tail)
    return VALID, ratios + "." + tail


def model_evidence(market, summary=None, decision=None):
    """(status, text) for the "model comparison" line: VALID only when the comparison on file chose the model this page
    runs, with the estimator it runs, and no owner decision on file names another model. GOLD: chosen on GLD (proxy),
    never VALID for XAUUSDT. The decision text (challengers, date) is appended."""
    if decision is None:
        try:
            decision = json.loads(MODEL_DECISION.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            decision = {}
    if summary is None:
        try:
            summary = json.loads(MODEL_SUMMARY.read_text(encoding="utf-8"))
            written = f"; comparison file written {pd.Timestamp(MODEL_SUMMARY.stat().st_mtime, unit='s', tz='UTC'):%Y-%m-%d %H:%M} UTC"
        except (OSError, ValueError):
            return NOT_VALIDATED, f"no model comparison on file ({MODEL_SUMMARY.name} missing)"
    else:
        written = ""
    e = summary.get(market)
    if e is None:
        return NOT_VALIDATED, f"no model comparison for {market}"
    model = DASH_MODEL[market]
    if e.get("choice") != model:
        return NOT_VALIDATED, f"comparison chose {e.get('choice')}, the page runs {model}"
    if e.get("estimator") != volatility.ESTIMATOR_VERSION:
        return NOT_VALIDATED, f"comparison used estimator {e.get('estimator')}, the page {volatility.ESTIMATOR_VERSION}"
    text = f"article 15: {e.get('reason')}{written}"
    d = decision.get(market)
    if d is not None:
        if d.get("model") != model:
            return NOT_VALIDATED, f"owner decision {d.get('decided')} names {d.get('model')}, the page runs {model}"
        text += f"; challengers: {d.get('challengers')}; {d.get('by')} decision {d.get('decided')}: keep {model}"
    if market == "GOLD":
        return NOT_VALIDATED, f"measured on GLD (proxy), not on XAUUSDT; {text}"
    return VALID, text


def momentum_panel(close, market="BTC", sig=None):
    """ROC and volatility-normalised ROC z = log(C_t / C_t-n) / (sigma * sqrt(k)) per horizon, k = number of variance
    observations in the window (= n on the calendar clock; GOLD: sessions spanned by the n daily returns), plus the
    article 13 conditions (method A agreement, method B pullback-then-resume, long filter)."""
    sigma = (sigma_path(close, market) if sig is None else sig).iloc[-1]
    session = gold_sessions(close)[1] if VOL_MODEL.get(market, VOL_MODEL["BTC"])["clock"] == "session" else None
    rows = {}
    for name, n in HORIZONS.items():
        roc = close.iloc[-1] / close.iloc[-1 - n] - 1
        k = n if session is None else session.iloc[-n:].nunique()
        z = np.log(1 + roc) / (sigma * np.sqrt(k))
        rows[name] = {"bars": n, "k": k, "roc": roc, "z": z, "arrow": "UP" if z > Z_SHOW else "DOWN" if z < -Z_SHOW else "FLAT"}
    cfg = dict(momentum.MTF_CFG, **HORIZONS)
    s = {k: np.sign(momentum.roc(close, n).iloc[-1]) for k, n in HORIZONS.items()}
    d = s["mid"]
    was_against = d != 0 and any(np.sign(momentum.roc(close, HORIZONS["short"]).iloc[-1 - k]) == -d
                                 for k in range(cfg["turn_window"] + 1))
    checks_ = {"mid sets direction": d != 0, "A: short agrees": s["short"] == d, "A: very short agrees":
               s["very_short"] == d, "B: short pulled back (now or last 3 bars)": was_against,
               "B: very short resumed": s["very_short"] == d, "long agrees (filter)": s["long"] == d}
    side = {1: "LONG", -1: "SHORT", 0: "NONE"}
    bias = {m: side[int(momentum.mtf_direction(close, dict(cfg, method=m, long_filter=True)).iloc[-1])]
            for m in ("A", "B")}
    return {"rows": rows, "direction": side[int(d)], "checks": checks_, "bias": bias}


def vol_panel(close, market="BTC", history_bars=PCT_WINDOW, sig=None):
    """Sigma forecast for the next observation and its percentile within the asset's own last history_bars forecasts."""
    sig = sigma_path(close, market) if sig is None else sig
    hist = sig.iloc[-history_bars:]
    pct = float((hist < sig.iloc[-1]).mean() * 100)
    regime = "LOW" if pct < VOL_LOW else "HIGH" if pct > VOL_HIGH else "NORMAL"
    unit = "session" if VOL_MODEL.get(market, VOL_MODEL["BTC"])["clock"] == "session" else (
        "UTC day" if market in BINANCE else "NYSE session")
    fallback = sig.attrs.get("fallback")
    return {"sigma_day": float(sig.iloc[-1]), "percentile": pct, "regime": regime, "days": len(hist),
            "obs": len(sig), "unit": unit, "model": f"{GJR_FALLBACK} FALLBACK" if fallback else _model_label(market),
            "fits": sig.attrs.get("fits", []), "forecast_for": sig.attrs.get("forecast_for"), "fallback": fallback,
            "tail": (NOT_VALIDATED, "tail calibration not for the fallback model.") if fallback else tail_warning(market),
            "evidence": (NOT_VALIDATED, "fallback model, not the one chosen by the comparison") if fallback
            else model_evidence(market)}


def _model_label(market):
    cfg = VOL_MODEL.get(market, VOL_MODEL["BTC"])
    return f"EWMA λ {cfg['lam']}" if cfg["model"] == "EWMA" else "GJR-GARCH(1,1) normal"


# ---------------------------------------------------------------- calendars
def _bar_dates(index, market):
    """Session date of each daily bar: UTC date (Binance day bars); Yahoo: New York time + 6 h, the session_date rule.
    Yahoo stamps closed bars 00:00 or 09:30 New York (same date), but the running bar with its data time, e.g. 21:00
    New York for the CME session that opened at 18:00 and belongs to the next date."""
    if market in BINANCE:
        return index.tz_convert("UTC").tz_localize(None).normalize()
    return (index.tz_convert(NY) + pd.Timedelta(hours=6)).tz_localize(None).normalize()


def session_date(now, market):
    """Date of the daily bar still trading. A CME session opens 18:00 New York and carries the next date."""
    t = now.tz_convert("UTC") if market in BINANCE else now.tz_convert(NY) + pd.Timedelta(hours=6)
    return t.tz_localize(None).normalize()


def closed_daily(d1, now, market):
    """Drop the daily bar still trading: keep bars dated before the current session date."""
    return d1[_bar_dates(d1.index, market) < session_date(now, market)]


def third_friday(year, month):
    first = pd.Timestamp(year, month, 1)
    return first + pd.Timedelta(days=(4 - first.day_of_week) % 7 + 14)


def last_trade_day(year, month):
    """(date, source): CME product calendar when listed (lab/data/cme_calendar.py), else the third-Friday rule of the
    contract specs, which does NOT move a last trading day that falls on a holiday (e.g. M27: 17 Jun, not 18 Jun)."""
    listed = cme_calendar.LAST_TRADE.get(f"{QUARTER_CODE[month]}{year % 100:02d}")
    if listed is not None:
        return listed, "CME product calendar (read 2026-12-08)"
    return third_friday(year, month), "third-Friday rule, holidays not checked: NOT_VALIDATED"


def quarterly_contracts(session_day, root, n=2):
    """The next n quarterly contracts whose last trading day is AFTER the current session date: on the last trading
    day itself (trading stops 09:30 New York) the expiring contract is no longer used."""
    out, y, m = [], session_day.year, session_day.month
    while len(out) < n:
        if m in QUARTER_CODE and last_trade_day(y, m)[0] > session_day:
            expiry, source = last_trade_day(y, m)
            out.append({"code": f"{root}{QUARTER_CODE[m]}{y % 100:02d}", "ticker": f"{root}{QUARTER_CODE[m]}{y % 100:02d}.CME",
                        "expiry": expiry, "expiry_source": source})
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def session_volumes(m15, data_time):
    """Volume per CME session (date of the session's 17:00 New York close), from CLOSED 15m bars of sessions that have
    ended by data_time. Built from 15m bars because Yahoo's daily volume was found duplicated (2026-12-04 = 12-03)."""
    m = m15[m15.index + pd.Timedelta("15min") <= data_time]
    key = (m.index.tz_convert(NY) + pd.Timedelta(hours=6)).tz_localize(None).normalize()
    vol = m.volume.groupby(key).sum(min_count=1)
    ends = (vol.index + pd.Timedelta(hours=17)).tz_localize(NY)
    return vol[ends <= data_time]


def session_completeness(m15, data_time):
    """Per ended CME session (same key as session_volumes): True when every bar the CME schedule expects
    (checks.expected_opens) is present with a close and a volume. Yahoo also returns NaN rows inside the daily halt and at
    weekends; those are not expected bars and are ignored."""
    m = m15[(m15.index + pd.Timedelta("15min") <= data_time) & m15.close.notna() & m15.volume.notna()]
    key = (m.index.tz_convert(NY) + pd.Timedelta(hours=6)).tz_localize(None).normalize()
    out = {}
    for d in pd.DatetimeIndex(key.unique()):
        start, end = (d - pd.Timedelta(hours=6)).tz_localize(NY), (d + pd.Timedelta(hours=17)).tz_localize(NY)
        if end > data_time:
            continue
        exp = checks.expected_opens(start.tz_convert("UTC"), end.tz_convert("UTC"), "15min", "cme")
        out[d] = bool(len(exp)) and exp.isin(m.index).all()
    return pd.Series(out, dtype=bool)


def choose_contract(front, nxt, vol_front, vol_next, session_day, front_complete=None):
    """Roll rule (no look-ahead): use `nxt` from the session after the first CLOSED session in which its volume exceeded
    the front contract's; otherwise `front`. Insufficient when the last 5 sessions lack volume data for either.
    front_complete (session -> bool, from session_completeness of the FRONT contract): only sessions where the front
    contract has every expected bar may decide; a missing front bar lowers its volume and could fake a crossover. If the
    newest sessions are incomplete and one of them shows the next contract ahead, the contract is unknown (INSUFFICIENT)
    until a complete session settles it. Missing next-contract bars can only delay a roll, never cause one."""
    both = pd.DataFrame({"front": vol_front, "next": vol_next}).dropna()
    both = both[both.index < session_day]
    complete = (pd.Series(True, index=both.index) if front_complete is None
                else front_complete.reindex(both.index).fillna(False).astype(bool))
    usable, skipped = both[complete], both[~complete]
    recent = pd.bdate_range(end=session_day - pd.Timedelta(days=1), periods=5)
    if not usable.index.isin(recent).any():
        why = "no closed session with complete front-contract bars and volume for both contracts in the last 5 business days"
        if len(skipped[skipped.index.isin(recent)]):
            why += f" (incomplete: {', '.join(f'{d:%Y-%m-%d}' for d in skipped.index[skipped.index.isin(recent)])})"
        return {"contract": None, "status": INSUFFICIENT, "roll_session": None, "volumes": both, "reason": why}
    cross = usable.index[usable["next"] > usable["front"]]
    if len(cross):
        return {"contract": nxt, "status": VALID, "roll_session": cross[0], "volumes": both,
                "reason": f"{nxt['code']} volume exceeded {front['code']} on the session of {cross[0]:%Y-%m-%d}"}
    open_q = skipped[(skipped.index > usable.index[-1]) & (skipped["next"] > skipped["front"])]
    if len(open_q):
        return {"contract": None, "status": INSUFFICIENT, "roll_session": None, "volumes": both,
                "reason": f"{nxt['code']} volume above {front['code']} on the session of {open_q.index[0]:%Y-%m-%d}, but "
                          f"{front['code']} bars of that session are incomplete: crossover not confirmed, no automatic roll"}
    note = f"; incomplete sessions not used: {', '.join(f'{d:%Y-%m-%d}' for d in skipped.index[-3:])}" if len(skipped) else ""
    return {"contract": front, "status": VALID, "roll_session": None, "volumes": both,
            "reason": f"{front['code']} still has more volume than {nxt['code']} (last complete session "
                      f"{usable.index[-1]:%Y-%m-%d}: {usable['front'].iloc[-1]:,.0f} vs {usable['next'].iloc[-1]:,.0f}){note}"}


# ---------------------------------------------------------------- levels (each with its own validation)
def _session_windows(name, hours, data_time):
    """Scheduled (start, end) of the most recent killzone session `name` that ended by data_time, newest first."""
    start_h, end_h = hours
    day = data_time.tz_convert(NY).tz_localize(None).normalize()
    out = []
    for back in range(0, 8):
        d = day - pd.Timedelta(days=back)
        # US DST start day: 02:00 New York does not exist; the session starts 03:00 EDT, as in liquidity.session_levels
        start = (d + pd.Timedelta(hours=start_h)).tz_localize(NY, nonexistent="shift_forward")
        end = ((d if start_h < end_h else d + pd.Timedelta(days=1)) + pd.Timedelta(hours=end_h)).tz_localize(
            NY, nonexistent="shift_forward")
        if end <= data_time:
            out.append((start.tz_convert("UTC"), end.tz_convert("UTC")))
    return sorted(out, reverse=True)


def _bars_complete(m15, start, end, venue):
    exp = checks.expected_opens(start, end, "15min", venue)
    have = m15.index[(m15.index >= start) & (m15.index < end)]
    return len(exp), len(exp.intersection(have))


def levels(d1, m15, now, atr_d1, market, data_time=None, roll_session=None):
    """Previous day / week high-low, last completed Asia and London session high-low, last confirmed H4 swings.
    d1 and m15 hold CLOSED bars only. Every row has a status: a level whose bars are missing is INSUFFICIENT DATA, never
    silently replaced by an older one. Rows built partly from bars before a contract roll are WARNING (thin trading)."""
    data_time = now if data_time is None else data_time
    venue = "binance" if market in BINANCE else "cme"
    rows = []

    def add(name, price, status, note, first_bar=None):
        if roll_session is not None and first_bar is not None and status == VALID and \
                first_bar < (roll_session + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert("UTC"):
            status, note = WARNING, (note + "; " if note else "") + "uses bars from before the roll (thin trading)"
        rows.append({"level": name, "price": price, "status": status, "note": note})

    # PDH / PDL: the last closed daily bar must be the expected previous session
    dates = _bar_dates(d1.index, market)
    want = checks.expected_last_daily(session_date(now, market), "binance" if market in BINANCE else "nyse")
    incomplete = d1[["open", "high", "low", "close"]].isna().any(axis=1)
    if len(d1) and dates[-1] == want and incomplete.iloc[-1]:
        for nm in ("PDH", "PDL"):
            add(nm, np.nan, INSUFFICIENT, f"daily bar {dates[-1]:%Y-%m-%d} has a missing OHLC value (provider)")
    elif len(d1) and dates[-1] == want:
        for nm, col in (("PDH", "high"), ("PDL", "low")):
            add(nm, float(d1[col].iloc[-1]), VALID, f"day {dates[-1]:%Y-%m-%d}", d1.index[-1])
    else:
        got = f"{dates[-1]:%Y-%m-%d}" if len(d1) else "none"
        for nm in ("PDH", "PDL"):
            add(nm, np.nan, INSUFFICIENT, f"last closed daily bar {got}, expected {want:%Y-%m-%d}")
    # PWH / PWL: Monday-start week before the week of the current session, all its sessions present
    week = dates - pd.to_timedelta(dates.day_of_week, unit="D")
    today = session_date(now, market)
    this_monday = today - pd.Timedelta(days=today.day_of_week)
    prev_monday = this_monday - pd.Timedelta(days=7)
    pw = d1[week == prev_monday]
    if market in BINANCE:
        expected, note = pd.date_range(prev_monday, periods=7, freq="D"), ""
    else:
        try:
            expected, note = checks.nyse_sessions(prev_monday, prev_monday + pd.Timedelta(days=4)), \
                "sessions from the NYSE calendar (CME trade dates are the same in 2026-2027 except Good Friday 2026)"
        except ValueError as e:
            expected, note = None, str(e)
    # every expected session date must be present: a bar on a holiday must not stand in for a missing session
    missing = None if expected is None else expected.difference(dates[week == prev_monday])
    if len(pw) and incomplete[week == prev_monday].any():
        for nm in ("PWH", "PWL"):
            add(nm, np.nan, INSUFFICIENT, f"week of {prev_monday:%Y-%m-%d}: a daily bar has a missing OHLC value")
    elif len(pw) and missing is not None and not len(missing):
        add("PWH", float(pw.high.max()), VALID, f"week of {prev_monday:%Y-%m-%d}, {len(pw)} bars. {note}".strip(), pw.index[0])
        add("PWL", float(pw.low.min()), VALID, f"week of {prev_monday:%Y-%m-%d}, {len(pw)} bars. {note}".strip(), pw.index[0])
    else:
        for nm in ("PWH", "PWL"):
            add(nm, np.nan, INSUFFICIENT, f"week of {prev_monday:%Y-%m-%d}: {len(pw)} bars, " + (
                note if missing is None else f"missing sessions {', '.join(f'{d:%Y-%m-%d}' for d in missing)}"))
    # killzone sessions: the most recent one that ended and had trading hours; all its 15m bars must be present
    for name, hours in entry.CFG["sessions"].items():
        label = name.capitalize()
        for start, end in _session_windows(name, hours, data_time):
            n_exp, n_have = _bars_complete(m15, start, end, venue)
            if n_exp == 0:
                continue                                  # venue closed during that window (CME Friday evening)
            part = m15[(m15.index >= start) & (m15.index < end)]
            when = f"{start.tz_convert(NY):%Y-%m-%d %H:%M}-{end.tz_convert(NY):%H:%M} New York"
            if n_have == n_exp:
                add(f"{label} H", float(part.high.max()), VALID, when, start)
                add(f"{label} L", float(part.low.min()), VALID, when, start)
            else:
                for s in ("H", "L"):
                    add(f"{label} {s}", np.nan, INSUFFICIENT, f"{when}: {n_have} of {n_exp} 15m bars")
            break
    # H4 swings: the 7 H4 bars around the swing must be complete
    h4 = m15.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    sw = structure.swings(h4, 3)
    sw = sw[sw.confirmed + pd.Timedelta("4h") <= data_time]
    for kind, name in (("high", "H4 swing H"), ("low", "H4 swing L")):
        k = sw[sw.kind == kind]
        if not len(k):
            add(name, np.nan, INSUFFICIENT, "no confirmed swing in the fetched 15m window")
            continue
        t = k.time.iloc[-1]
        pos = h4.index.get_loc(t)
        window = h4.index[max(pos - 3, 0):pos + 4]
        bad = [b for b in window if _bars_complete(m15, b, b + pd.Timedelta("4h"), venue)[1]
               < _bars_complete(m15, b, b + pd.Timedelta("4h"), venue)[0]]
        if bad:
            add(name, np.nan, INSUFFICIENT, f"swing at {t:%Y-%m-%d %H:%M} UTC: {len(bad)} incomplete H4 bars around it")
        else:
            add(name, float(k.price.iloc[-1]), VALID, f"swing bar {t:%Y-%m-%d %H:%M} UTC", window[0])
    price = float(m15.close.iloc[-1]) if len(m15) else np.nan
    out = pd.DataFrame(rows)
    out["distance %"] = (out.price / price - 1) * 100
    out["distance ATR"] = (out.price - price) / atr_d1
    return out.sort_values("price", ascending=False, ignore_index=True, na_position="last"), price


def version_check(lv, m15c, lv2, m15c2):
    """Yahoo serves two versions of the same closed 15m bars (alternating between requests; median difference 1-2 ticks,
    rarely a different high/low; research/asset_data_model_review.md C.4). Compare the displayed numbers built from a
    second response: a session level that differs becomes WARNING with both values; the last closed bar's close is
    compared on the same bar. H4 swings are not compared (the second response is shorter). Returns (lv, price note)."""
    other = lv2[lv2.status == VALID].set_index("level").price
    lv = lv.copy()
    for i, row in lv.iterrows():
        if row.status == VALID and not row.level.startswith("H4") and row.level in other.index                 and other[row.level] != row.price:
            lv.loc[i, "status"] = WARNING
            lv.loc[i, "note"] = f"{row.note}; a second Yahoo response gave {other[row.level]:,.2f} (provider versions differ)"
    why = ""
    if len(m15c) and m15c.index[-1] in m15c2.index and m15c2.close.loc[m15c.index[-1]] != m15c.close.iloc[-1]:
        why = (f"bar {m15c.index[-1]:%H:%M} UTC close {m15c.close.iloc[-1]:,.2f}, a second Yahoo response gave "
               f"{m15c2.close.loc[m15c.index[-1]]:,.2f} (provider versions differ)")
    return lv, why


def daily_intraday_check(lv, d1, m15, data_time, market, now=None):
    """Yahoo's daily futures bar and its 15m bars of the same contract disagree on some sessions (high/low up to 1.3 %,
    research/asset_data_model_review.md C.5) and neither can be verified without CME data. PDH / PDL and PWH / PWL
    (from the daily bars) are compared with the max high / min low of the same CME sessions' 15m bars when every one of
    those sessions is complete: a difference becomes WARNING with both values; the displayed value is never replaced.
    now: the clock `levels` used to pick the previous week (default data_time)."""
    if not len(d1):
        return lv
    dates = _bar_dates(d1.index, market)
    today = session_date(data_time if now is None else now, market)
    prev_monday = today - pd.Timedelta(days=today.day_of_week + 7)
    week = pd.DatetimeIndex(dates[(dates - pd.to_timedelta(dates.day_of_week, unit="D")) == prev_monday])
    days = {"PDH": dates[-1:], "PDL": dates[-1:], "PWH": week, "PWL": week}
    complete = session_completeness(m15, data_time)
    lv = lv.copy()
    key = (m15.index.tz_convert(NY) + pd.Timedelta(hours=6)).tz_localize(None).normalize()
    for i, row in lv.iterrows():
        if row.level not in days or row.status != VALID:
            continue
        if not len(days[row.level]) or not all(complete.get(d, False) for d in days[row.level]):
            lv.loc[i, "note"] = f"{row.note}; not cross-checked (15m session incomplete)"
            continue
        bars = m15[key.isin(days[row.level])]
        other = float(bars.high.max() if row.level in ("PDH", "PWH") else bars.low.min())
        if other != row.price:
            lv.loc[i, "status"] = WARNING
            lv.loc[i, "note"] = f"{row.note}; the same session's 15m bars give {other:,.2f} (Yahoo daily vs 15m differ)"
    return lv


def session_times(now):
    """Today's key times in Vietnam time (Daylight Saving Time handled by the time zones)."""
    vn_day = now.tz_convert(VN).date()

    def at(tz, hh, mm):
        return pd.Timestamp(f"{vn_day} {hh:02d}:{mm:02d}", tz=tz).tz_convert(VN).strftime("%H:%M")

    return {"London open 08:00 London": at(LONDON, 8, 0), "NY cash open 09:30 New York": at(NY, 9, 30),
            "CME daily break 17:00-18:00 New York": at(NY, 17, 0)}


# ---------------------------------------------------------------- data access with provenance
def _yahoo(ticker, rng, interval, raw_dir):
    """(bars incl. volume with Yahoo's NaN placeholder rows removed, meta, provenance). rng "since1999": the daily
    history URL of the research data (lab.data.qqq.YAHOO, 1999-01-01 to now)."""
    url = (qqq.YAHOO.format(ticker=ticker, end=int(pd.Timestamp.now(tz="UTC").timestamp())) if rng == "since1999"
           else YAHOO.format(ticker=ticker, range=rng, interval=interval))
    path = raw_dir / f"{ticker.replace('%', '')}_{rng}_{interval}.json"
    fetched = pd.Timestamp.now(tz="UTC")
    raw = qqq.fetch_raw(url, path)
    r = raw["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close", "volume")}, dtype="float64")
    df.index = pd.to_datetime(r["timestamp"], unit="s", utc=True)
    placeholders = int(df[["open", "high", "low", "close"]].isna().all(axis=1).sum())
    partial_nan = int(df[["open", "high", "low", "close"]].isna().any(axis=1).sum()) - placeholders
    df = df.dropna(subset=["open", "high", "low", "close"], how="all")
    meta = r["meta"]
    prov = {"provider": "Yahoo Finance chart API (unofficial, no SLA)", "ticker": ticker.replace("%5E", "^"),
            "endpoint": url, "raw_file": str(path), "fetched_utc": fetched,
            "data_time_utc": pd.Timestamp(meta["regularMarketTime"], unit="s", tz="UTC"),
            "nan_placeholder_rows": placeholders, "rows_with_partial_nan": partial_nan,
            "provider_delay_field": meta.get("exchangeDataDelayedBy")}
    return df, meta, prov


def _binance(symbol, interval, start, now, raw_dir):
    fetched = pd.Timestamp.now(tz="UTC")
    df = binance.fetch_klines_api(symbol, interval, start, now, "last", raw_dir)
    prov = {"provider": "Binance USD-M futures API", "ticker": symbol, "endpoint": "https://fapi.binance.com/fapi/v1/klines",
            "raw_file": str(raw_dir), "fetched_utc": fetched, "data_time_utc": now,
            "nan_placeholder_rows": 0, "rows_with_partial_nan": int(df.isna().any(axis=1).sum())}
    return df, prov


def fetch(market, now, raw_dir):
    """Everything one market panel needs, with provenance and the raw validation facts."""
    out = {"market": market, "sources": {}}
    if market in BINANCE:
        sym = BINANCE[market]
        d1, p1 = _binance(sym, "1d", now - pd.Timedelta("1100D"), now, raw_dir)
        m15, p15 = _binance(sym, "15m", now - pd.Timedelta("10D"), now, raw_dir)
        out["sources"] = {"momentum + volatility": dict(p1, kind="perpetual, last price, 1d, open time UTC"),
                          "price, ATR, levels": dict(p15, kind="perpetual, last price, 15m + 1d, open time UTC")}
        out.update(signal_daily=d1, level_daily=d1, m15=m15, data_time=now, contract=None, venue="binance")
        return out
    index_t, root, point_value = MARKETS[market]
    idx, _, p_idx = _yahoo(index_t, "since1999", "1d", raw_dir)   # range=max is silently down-sampled by Yahoo;
    # the period1/period2 URL returns every daily bar (same as research/article15). GJR needs the history from 1999.
    day = session_date(now, market)
    front, nxt = quarterly_contracts(day, root)
    m_front, meta_f, p_front = _yahoo(front["ticker"], "60d", "15m", raw_dir)
    m_next, meta_n, p_next = _yahoo(nxt["ticker"], "60d", "15m", raw_dir)
    data_time = min(p_front["data_time_utc"], p_next["data_time_utc"])
    roll = choose_contract(front, nxt, session_volumes(m_front, p_front["data_time_utc"]),
                           session_volumes(m_next, p_next["data_time_utc"]), day,
                           front_complete=session_completeness(m_front, p_front["data_time_utc"]))
    out.update(signal_daily=idx, venue="cme", roll=roll, point_value=point_value)
    if roll["contract"] is None:
        out.update(level_daily=None, m15=None, data_time=data_time, contract=None)
        out["sources"] = {"momentum + volatility": dict(p_idx, kind="cash index, daily, dated by NYSE session (09:30 New York stamp)")}
        return out
    c = roll["contract"]
    d1, _, p_d1 = _yahoo(c["ticker"], "6mo", "1d", raw_dir)
    m15, prov15 = (m_front, p_front) if c is front else (m_next, p_next)
    out.update(level_daily=d1, m15=m15, data_time=prov15["data_time_utc"], contract=c)
    out["sources"] = {"momentum + volatility": dict(p_idx, kind="cash index, daily, dated by NYSE session (09:30 New York stamp)"),
                      "price, levels": dict(prov15, kind=f"single futures contract {c['code']}, 15m, open time"),
                      "ATR, PDH/PWH": dict(p_d1, kind=f"single futures contract {c['code']}, daily, dated by CME session (00:00 New York stamp)")}
    return out


# ---------------------------------------------------------------- validation per block
def _daily_block(close_bars, now, market, need):
    """Status for a block computed from daily closes: enough bars, up to date, no session missing in the window."""
    venue = "binance" if market in BINANCE else "nyse"
    fatal, warn = checks.frame_problems(close_bars, warn_since=close_bars.index[-need] if len(close_bars) >= need else None)
    dates = _bar_dates(close_bars.index, market)
    notes = list(warn)
    if fatal:
        return INSUFFICIENT, "; ".join(fatal)
    if len(close_bars) < need:
        return INSUFFICIENT, f"{len(close_bars)} closed daily bars, need {need}"
    want = checks.expected_last_daily(session_date(now, market), venue)
    if dates[-1] != want:
        return STALE, f"last closed daily bar {dates[-1]:%Y-%m-%d}, expected {want:%Y-%m-%d}"
    gaps, note = checks.daily_window_gaps(dates, need, venue)
    if len(gaps):
        return INSUFFICIENT, f"{len(gaps)} session(s) missing in the last {need} bars: " + ", ".join(f"{g:%Y-%m-%d}" for g in gaps[:5])
    if note:
        return WARNING, note
    return (WARNING if notes else VALID), "; ".join(notes) or f"{len(close_bars)} closed bars, last {dates[-1]:%Y-%m-%d}"


def summarize(market, now, raw_dir):
    f = fetch(market, now, raw_dir)
    blocks = {}
    # ---- momentum / volatility (daily series of the signal source)
    sig = closed_daily(f["signal_daily"], now, market)
    st, why = _daily_block(sig, now, market, HORIZONS["long"] + 1)
    st_v, why_v = _daily_block(sig, now, market, MIN_SIGMA_OBS + 1)
    path = sigma_path(sig.close, market) if (st not in FAILED or st_v not in FAILED) else None
    mom = momentum_panel(sig.close, market, path) if st not in FAILED else None
    blocks["momentum"] = (st, why)
    vol = vol_panel(sig.close, market, sig=path) if st_v not in FAILED else None
    if vol is not None and (vol["fits"] or vol["fallback"]):  # audit trail of every GJR fit used, one file per run
        (Path(raw_dir) / f"gjr_fits_{market}.json").write_text(json.dumps(
            {"computed_utc": str(now), "forecast_for": vol["forecast_for"], "estimator": volatility.ESTIMATOR_VERSION,
             "fallback": vol["fallback"], "sigma_next": vol["sigma_day"], "fits": vol["fits"]}, indent=1), encoding="utf-8")
    if vol is not None and vol["obs"] < MIN_PCT_OBS:
        st_v, why_v = WARNING, f"percentile from only {vol['obs']} forecasts (< {MIN_PCT_OBS}): not shown"
        vol["percentile"], vol["regime"] = np.nan, INSUFFICIENT
    if vol is not None and vol["fallback"]:
        st_v, why_v = checks.worst([st_v, WARNING]), vol["fallback"]
        if st not in FAILED:                         # z divides by this sigma
            blocks["momentum"] = (checks.worst([st, WARNING]), (why + "; " if why else "") + "z uses " + vol["fallback"])
    if vol is not None and vol["fits"] and vol["fits"][-1]["active_bounds"]:
        why_v = (why_v + "; " if why_v else "") + "latest GJR fit on a constraint: " + ", ".join(vol["fits"][-1]["active_bounds"])
    blocks["volatility"] = (st_v, why_v)
    # ---- price, ATR, levels (perp or the chosen futures contract)
    if f["m15"] is None:
        for b in ("price", "atr", "levels"):
            blocks[b] = (INSUFFICIENT, f["roll"]["reason"])
        return {"market": market, "blocks": blocks, "momentum": mom, "vol": vol, "levels": None, "price": np.nan,
                "atr_d1": np.nan, "sources": f["sources"], "roll": f.get("roll"), "contract": None,
                "last_daily": sig.index[-1] if len(sig) else None}
    data_time = f["data_time"]
    m15, n_live = checks.drop_live_row(f["m15"], data_time, "15min")
    m15c, dropped = checks.closed_bars(m15, "15min", data_time)
    fatal, warn = checks.frame_problems(m15[["open", "high", "low", "close"]], "15min",
                                        warn_since=m15c.index[-1] if len(m15c) else None)
    market_open = True if f["venue"] == "binance" else bool(checks.cme_open(data_time)[0])
    if fatal or not len(m15c):
        blocks["price"] = (INSUFFICIENT, "; ".join(fatal) or "no closed 15m bar")
    else:
        st_p, why_p = checks.freshness(now, data_time, m15c.index[-1] + pd.Timedelta("15min"), market_open, STALE_MIN[market])
        if st_p == STALE and f["venue"] == "cme":
            why_p += " (" + (cme_calendar.coverage_note(now) or "CME holiday table covers today: not a published closure") + ")"
        if len(dropped):
            why_p += f"; {len(dropped)} incomplete bar(s) excluded (open {dropped.index[-1]:%H:%M} UTC, not closed at data time)"
        if n_live:
            why_p += "; Yahoo live partial row removed"
        if warn and st_p == VALID:
            st_p = WARNING
            why_p += "; " + "; ".join(warn)
        blocks["price"] = (st_p, why_p)
    d1 = closed_daily(f["level_daily"], now, market)
    roll_session = f["roll"]["roll_session"] if f.get("roll") else None      # set only when the next contract is used
    st_a, why_a = _daily_block(d1, now, market, 30)
    atr = float(structure.atr(d1).iloc[-1]) if st_a not in FAILED else np.nan
    if roll_session is not None and st_a == VALID and len(d1) and \
            _bar_dates(d1.index, market)[-14] <= roll_session:
        st_a, why_a = WARNING, "ATR window includes sessions before the roll (thin trading)"
    blocks["atr"] = (st_a, why_a)
    if f["venue"] == "cme" and len(d1) and len(sig):
        st_b, why_b = checks.basis_check(pd.Series(d1.close.to_numpy(), index=_bar_dates(d1.index, market)),
                                         pd.Series(sig.close.to_numpy(), index=_bar_dates(sig.index, market)))
        if st_b != VALID and blocks["price"][0] == VALID:
            blocks["price"] = (WARNING, blocks["price"][1] + "; " + why_b)
        elif st_b == VALID:
            blocks["price"] = (blocks["price"][0], blocks["price"][1] + "; " + why_b)
    lv, price = levels(d1, m15c, now, atr, market, data_time, roll_session)
    if f["venue"] == "cme":
        lv = daily_intraday_check(lv, d1, m15c, data_time, market, now)
    if f["venue"] == "cme":                       # second response of the same contract: provider version check
        m2, _, p2 = _yahoo(f["contract"]["ticker"], "5d", "15m", raw_dir)
        dt2 = min(data_time, p2["data_time_utc"])
        m2c = checks.closed_bars(checks.drop_live_row(m2, p2["data_time_utc"], "15min")[0], "15min", dt2)[0]
        lv2, _ = levels(d1, m2c, now, atr, market, data_time, roll_session)
        lv, why_ver = version_check(lv, m15c, lv2, m2c)
        if why_ver:
            blocks["price"] = (checks.worst([blocks["price"][0], WARNING]) if blocks["price"][0] not in FAILED
                               else blocks["price"][0], blocks["price"][1] + "; " + why_ver)
    if blocks["price"][0] in FAILED:
        lv["distance %"], lv["distance ATR"] = np.nan, np.nan
    if st_a in FAILED:
        lv["distance ATR"] = np.nan
    blocks["levels"] = (checks.worst(list(lv.status)), f"{int((lv.status == VALID).sum())} of {len(lv)} levels valid")
    return {"market": market, "blocks": blocks, "momentum": mom, "vol": vol, "levels": lv, "price": price,
            "atr_d1": atr, "sources": f["sources"], "roll": f.get("roll"), "contract": f.get("contract"),
            "point_value": f.get("point_value"), "last_bar_utc": m15c.index[-1] if len(m15c) else None,
            "data_time": data_time, "last_daily": sig.index[-1] if len(sig) else None}


CSS = """
:root{--bg:#0e1115;--panel:#151a20;--line:#252c35;--text:#d6dbe1;--muted:#7f8995;--up:#3fb27f;--down:#e5534b;
--warn:#d4a72c;--accent:#4c8dff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:13px/1.45 "Segoe UI",system-ui,sans-serif}
.num,td{font-family:Consolas,"Cascadia Mono",monospace;font-variant-numeric:tabular-nums}
header{display:flex;flex-wrap:wrap;gap:8px 20px;align-items:baseline;padding:10px 16px;border-bottom:1px solid var(--line)}
header h1{font-size:15px;margin:0;font-weight:600;letter-spacing:.3px}
header .meta{color:var(--muted)}
main{padding:12px 16px;max-width:1500px;margin:auto}
.status{border:1px solid var(--warn);border-left-width:4px;padding:8px 12px;margin-bottom:12px}
.status b{color:var(--warn)}
section{background:var(--panel);border:1px solid var(--line);margin-bottom:12px}
section>h2{font-size:12px;text-transform:uppercase;letter-spacing:.8px;color:var(--muted);margin:0;padding:7px 10px;
border-bottom:1px solid var(--line);font-weight:600}
section>.body{padding:8px 10px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(360px,100%),1fr));gap:12px}
.grid>section{margin:0}
table{border-collapse:collapse;width:100%}
th,td{padding:3px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th{color:var(--muted);font-weight:500;text-align:left}
thead th{font-size:11px;text-transform:uppercase;letter-spacing:.5px;text-align:right}
thead th:first-child{text-align:left}
tr:last-child td,tr:last-child th{border-bottom:0}
.wrap{overflow-x:auto}
.UP,.yes{color:var(--up)}.DOWN,.no{color:var(--down)}.FLAT{color:var(--muted)}
.LONG{color:var(--up);font-weight:600}.SHORT{color:var(--down);font-weight:600}.NONE{color:var(--muted)}
.HIGH{color:var(--down);font-weight:600}.LOW{color:var(--accent);font-weight:600}.NORMAL{color:var(--text)}
.ok{color:var(--up)}.stale{color:var(--down);font-weight:600}.tag{color:var(--warn);font-size:11px}
.now td,.now th{color:#fff;background:#1d2a3f;font-weight:600}
.bar{display:inline-block;width:90px;height:6px;background:var(--line);vertical-align:middle;margin-left:6px}
.bar i{display:block;height:100%;background:var(--muted)}
.kv{display:grid;grid-template-columns:auto 1fr;gap:2px 14px}.kv span:nth-child(odd){color:var(--muted)}
.note{color:var(--muted);font-size:12px;margin:6px 0 0}.meta{color:var(--muted)}
.mkt-head{display:flex;justify-content:space-between;align-items:baseline;gap:10px;flex-wrap:wrap}
.mkt-head .px{font-size:16px;color:#fff}
.err{border-color:var(--down)}
.chk{display:flex;gap:8px;align-items:baseline;padding:2px 0;cursor:pointer}
.chk input{width:auto}
.calc{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:end}
.calc label{display:flex;flex-direction:column;color:var(--muted);font-size:11px;gap:2px}
input,select,button{background:var(--bg);color:var(--text);border:1px solid var(--line);padding:4px 6px;font:inherit;width:110px}
button{width:auto;cursor:pointer;border-color:var(--accent);color:var(--accent);padding:4px 14px}
pre{margin:8px 0 0;white-space:pre-wrap;font-family:Consolas,monospace}
section,.grid>section{min-width:0}.status{overflow-wrap:anywhere}
@media (max-width:640px){main{padding:8px}.grid{grid-template-columns:1fr}th,td{padding:3px 5px}th{white-space:normal}header{padding:8px}}
"""


def _fmt_price(x):
    return "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:,.2f}"


def _badge(status, why=""):
    cls = {VALID: "ok", WARNING: "tag", CLOSED: "FLAT"}.get(status, "stale")
    return f"<span class='{cls}' title='{_esc(why)}'>{status}</span>" + (f" <span class='meta'>{_esc(why)}</span>" if why and status != VALID else "")


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&#39;")


def _sources(r):
    rows = "".join(f"<tr><th>{_esc(k)}</th><td style='text-align:left'>{_esc(v['provider'])}: <b>{_esc(v['ticker'])}</b> "
                   f"({_esc(v['kind'])}); data time {v['data_time_utc']:%Y-%m-%d %H:%M} UTC</td></tr>"
                   for k, v in r["sources"].items())
    return f"<div class='wrap'><table>{rows}</table></div>"


def momentum_heading(m, status):
    """Momentum section title; the label says the arrows describe past moves and are not a forecast."""
    d = PAST_MOVE[m["direction"]] if m else "FLAT"
    return (f"<h3 class='note'>MOMENTUM — past move (mid horizon): <span class='{d}'>{d if m else status}"
            f"</span> <span class='tag'>{MOMENTUM_LABEL}</span></h3>")


def _market(r):
    """One market panel: data sources, momentum, volatility, ATR, liquidity levels, each with its validation status."""
    if "error" in r:
        return (f"<section class='err'><h2>{r['market']}</h2><div class='body'><span class='stale'>Data error: "
                f"{_esc(r['error'])}.</span> Do not use this market today.</div></section>")
    b, m, v = r["blocks"], r["momentum"], r["vol"]
    st_p, why_p = b["price"]
    price = _fmt_price(r["price"]) if st_p not in FAILED else st_p
    head = f"<div class='mkt-head'><span class='px num'>{price}</span><span>{_badge(st_p, why_p)}</span></div>"
    roll = ""
    if r.get("roll"):
        c = r["contract"]
        roll = (f"<p class='note'>Futures contract: <b>{c['code'] if c else 'NONE'}</b>"
                + (f" (last trading day {c['expiry']:%Y-%m-%d}, source: {c['expiry_source']})" if c else "")
                + f". Roll rule: volume crossover on closed sessions. {_esc(r['roll']['reason'])}. "
                  f"Momentum and volatility use the CASH INDEX, not this contract.</p>")
    st_m, why_m = b["momentum"]
    if m is None:
        mom = f"<p>{_badge(st_m, why_m)}</p>"
    else:
        rows = "".join(f"<tr><th>{k} <span class='FLAT'>{x['bars']} bars{'' if x['k'] == x['bars'] else ', ' + str(x['k']) + ' sessions'}</span></th>"
                       f"<td>{x['roc']:+.1%}</td><td>{x['z']:+.2f}</td><td class='{x['arrow']}'>{x['arrow']}</td></tr>"
                       for k, x in m["rows"].items())
        chk = "".join(f"<tr><th>{k}</th><td class='{'yes' if ok else 'no'}'>{'yes' if ok else 'no'}</td></tr>" for k, ok in m["checks"].items())
        mom = (f"<p class='note'>{_badge(st_m, why_m)}</p><div class='kv'><span>Article 13 bias A / B</span>"
               f"<span class='NONE'>{BIAS_DISABLED}</span></div>"
               f"<div class='wrap'><table><thead><tr><th>horizon</th><th>ROC</th><th title='ln(1+ROC) / (sigma x sqrt(k)): a volatility-normalised return, NOT a z-score of a fitted distribution'>ln(1+ROC) / (sigma &radic;k)</th><th>arrow</th></tr></thead>"
               f"{rows}</table></div><div class='wrap'><table>{chk}</table></div>")
    st_v, why_v = b["volatility"]
    st_a, why_a = b["atr"]
    if v is None:
        vol = f"<p>{_badge(st_v, why_v)}</p>"
    else:
        pct = "—" if np.isnan(v["percentile"]) else f"{v['percentile']:.0f}"
        bar = "" if np.isnan(v["percentile"]) else f"<span class='bar'><i style='width:{v['percentile']:.0f}%'></i></span>"
        vol = (f"<p class='note'>{_badge(st_v, why_v)}</p><div class='kv'><span>sigma / {v['unit']} ({v['model']})</span>"
               f"<span class='num'>{v['sigma_day']:.2%}</span><span>Percentile (own last {v['days']} forecasts)</span>"
               f"<span class='num'>{pct}{bar}</span>")
        if v["fits"]:
            f_ = v["fits"][-1]
            vol += (f"<span>Model fit</span><span class='no'>refit {f_['refit_day'][:10]} on {f_['n_obs']} returns "
                    f"{f_['train_start'][:10]} to {f_['train_end'][:10]}: alpha {f_['alpha']:.4f}, beta {f_['beta']:.4f}, "
                    f"gamma {f_['gamma']:.4f}{' (on constraint ' + ', '.join(f_['active_bounds']) + ')' if f_['active_bounds'] else ''}; "
                    f"forecast for {str(v['forecast_for'])[:10]}</span>")
        st_e, txt_e = v["evidence"]
        vol += f"<span>Model comparison</span><span class='no'>{'' if st_e == VALID else st_e + ': '}{_esc(txt_e)}</span>"
        st_t, txt_t = v["tail"]
        vol += f"<span>Tail warning</span><span class='no'>{'' if st_t == VALID else st_t + ': '}{_esc(txt_t)}</span>"
        vol += (f"<span>ATR(14, D1)</span><span class='num'>{_fmt_price(r['atr_d1']) if st_a not in FAILED else st_a} "
                f"{_badge(st_a, why_a) if st_a != VALID else ''}</span></div>")
    regime = v["regime"] if v is not None else st_v
    lv_html = f"<p>{_badge(*b['levels'])}</p>"
    if r["levels"] is not None:
        lv = r["levels"]
        rows = []
        for _, x in lv.iterrows():
            ok = x.status not in FAILED
            dist = "" if not ok or np.isnan(x["distance %"]) else f"{x['distance %']:+.2f}%"
            datr = "" if not ok or np.isnan(x["distance ATR"]) else f"{x['distance ATR']:+.2f}"
            rows.append(f"<tr><th>{x.level}</th><td>{_fmt_price(x.price) if ok else ''}</td><td>{dist}</td><td>{datr}</td>"
                        f"<td style='text-align:left'>{_badge(x.status, x.note) if x.status != VALID else '<span class=ok>VALID</span>'}</td></tr>")
        now_row = (f"<tr class=now><th>PRICE NOW</th><td>{_fmt_price(r['price'])}</td><td></td><td></td><td></td></tr>"
                   if st_p not in FAILED else "")
        lv_html = (f"<div class='wrap'><table><thead><tr><th>level</th><th>price</th><th>distance</th><th>in ATR(D1)</th>"
                   f"<th>status</th></tr></thead>{now_row}{''.join(rows)}</table></div>")
    contract = (f"Contract value: ${r['point_value']:g} per index point, tick 0.25." if r.get("point_value")
                else f"{BINANCE[r['market']]} perpetual (Binance). Funding is a cost of holding (not computed on this page)."
                + (" Gold perp listed 2025-12-11: short history. XAUUSD spot (Dukascopy) is the research history only; this page uses the XAUUSDT perp, a separate instrument." if r["market"] == "GOLD" else ""))
    return f"""<section><h2>{r['market']}</h2><div class='body'>
{head}{roll}
<h3 class='note'>DATA SOURCES</h3>{_sources(r)}
{momentum_heading(m, st_m)}
{mom}
<p class='note'>No direction rule has passed validation (articles 13-14, holdout included): no bias is shown.</p>
<h3 class='note'>VOLATILITY — <span class='{regime}'>{regime}</span></h3>
{vol}
<h3 class='note'>LIQUIDITY LEVELS</h3>
{lv_html}
<p class='note'>{contract}</p></div></section>"""


def render(results, now):
    times = session_times(now)
    vn = now.tz_convert(VN)

    def cell(r, block):
        st, why = r["blocks"][block]
        return f"<td class='{'ok' if st == VALID else 'tag' if st in (WARNING, CLOSED) else 'stale'}' title='{_esc(why)}'>{st}</td>"

    overview = "".join(
        f"<tr><th>{r['market']}</th><td colspan=8 class='stale'>data error</td></tr>" if "error" in r else
        f"<tr><th>{r['market']}</th><td>{_fmt_price(r['price']) if r['blocks']['price'][0] not in FAILED else '—'}</td>"
        + cell(r, "price")
        + (f"<td class='{PAST_MOVE[r['momentum']['direction']]}'>{PAST_MOVE[r['momentum']['direction']]}</td>" if r['momentum'] else "<td>—</td>")
        + f"<td class='NONE'>{BIAS_DISABLED}</td>"
        + cell(r, "momentum")
        + f"<td class='{r['vol']['regime'] if r['vol'] else ''}'>{r['vol']['regime'] if r['vol'] else '—'}</td>"
        + cell(r, "volatility") + cell(r, "levels") + "</tr>"
        for r in results)
    return f"""<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'>
<title>Pre-session {vn:%Y-%m-%d %H:%M}</title><style>{CSS}</style></head><body>
<header><h1>PRE-SESSION SUMMARY</h1><span class='meta'>Generated {vn:%Y-%m-%d %H:%M} Vietnam time
({now:%Y-%m-%d %H:%M} UTC). Snapshot: run it again for fresh data.</span></header>
<main>
<div class='status'><b>SETUP STATUS: WAIT.</b> No entry rule has passed validation (articles 13-14, holdout included).
This page describes the market; it does not tell you to trade. Any trade is discretionary: log it in
research/journal/trade_journal.csv BEFORE entering. A block marked INSUFFICIENT DATA, STALE DATA or INCOMPLETE CANDLE
shows no number on purpose.</div>
<section><h2>Overview</h2><div class='body wrap'><table><thead><tr><th>market</th><th>price</th><th>price data</th>
<th>momentum (mid) <span class='tag'>{MOMENTUM_LABEL}</span></th><th>bias A / B</th><th>momentum data</th><th>volatility</th><th>vol data</th><th>levels</th></tr></thead>{overview}</table>
<p class='note'>Momentum: {MOMENTUM_LABEL} (no horizon predicted direction out of sample,
research/momentum_lookback/report_20261209.md). Bias A / B: article 13 rules, rejected, not shown. Volatility model per asset: article 15
(research/asset_data_model_review.md).</p></div></section>
<div class='grid'>{''.join(_market(r) for r in results if r['market'] in BINANCE)}</div>
<div class='grid' style='margin-top:12px'>{''.join(_market(r) for r in results if r['market'] not in BINANCE)}</div>
<div class='grid' style='margin-top:12px'>
<section><h2>Times today (Vietnam)</h2><div class='body'><div class='kv'>
{''.join(f"<span>{k}</span><span class='num'>{v}</span>" for k, v in times.items())}</div></div></section>
{CHECKLIST}
</div>
{mc_charts.section({r['market']: r.get('price') for r in results if r.get('price') == r.get('price')})}
{CALCULATOR}
</main></body></html>"""


CHECK_ITEMS = {
    "Before the trade": ["Data OK for this market (not STALE)", "Direction written: LONG / SHORT / no trade",
                         "Volatility HIGH -> risk <= 0.25% or stay out", "Fewer than 2 trades on this market today"],
    "Setup": ["Direction is my own written plan (no validated bias exists)", "Setup named: LB / AR / other (fixed names)",
              "Price at, or just swept, a level in the table", "Stop where the setup is wrong, not where the money is",
              "TP at the next liquidity level; R:R after costs >= 1.5",
              "Size from the calculator; 'Not even 1 contract fits' -> no trade"],
    "In the trade": ["SL and TP placed on the exchange right after the fill", "Stop never moved further away",
                     "No adding to the same market", "Holding overnight: funding (BTC, gold) / swap (XM CFD)"],
}
# Tick-only: plain checkboxes, nothing saved; reload or closing the page clears them.
CHECKLIST = ("<section><h2>Trade checklist</h2><div class='body'>" + "".join(
    f"<h3 class='note'>{group.upper()}</h3>" + "".join(f"<label class='chk'><input type=checkbox> {item}</label>"
                                                       for item in items)
    for group, items in CHECK_ITEMS.items()) + "</div></section>")

CALCULATOR = """<section style='margin-top:12px'><h2>Position size calculator</h2><div class='body'>
<p class='note' style='margin-top:0'>Risk is what you lose at the stop INCLUDING fees and slippage. BTC / gold: quantity in
BTC / ounces. MNQ / MES: whole contracts.</p>
<div class='calc'>
<label>Equity (USD)<input id=eq value=200></label><label>Risk %<input id=rp value=0.5></label>
<label>Entry<input id=en></label><label>Stop<input id=st></label>
<label>Market<select id=mk><option value=btc>BTC</option><option value=xau>GOLD (XAUUSDT)</option><option value=2>MNQ ($2/pt)</option>
<option value=5>MES ($5/pt)</option></select></label>
<label>Fee / side % (BTC, gold)<input id=fe value=0.05></label><label>Commission / side USD (MNQ/MES)<input id=cm value=0.62></label>
<button onclick=calc()>Calculate</button></div><pre id=out></pre>
<script>
function calc(){
 const eq=+eq_.value, rp=+rp_.value/100, en=+en_.value, st=+st_.value, mk=mk_.value, d=Math.abs(en-st);
 if(!eq||!en||!st||!d){out.textContent='Fill equity, entry and stop.';return}
 const risk=eq*rp; let s='';
 if(mk==='btc'||mk==='xau'){ const f=+fe.value/100; const q=risk/(d+2*f*en+0.0002*en), u=mk==='btc'?' BTC':' oz';
   s='Quantity: '+q.toFixed(mk==='btc'?4:2)+u+' (notional '+(q*en).toFixed(0)+' USD)\\nLoss at stop incl. fees+slippage: '+risk.toFixed(2)+' USD\\nCheck the Binance minimum order size before sending.'}
 else { const pv=+mk, c=+cm.value; const per=d*pv+2*c+0.25*pv; const n=Math.floor(risk/per);
   s=n<1?'Not even 1 contract fits: 1 contract would lose '+per.toFixed(2)+' USD = '+(100*per/eq).toFixed(2)+'% of equity. Do not trade.'
   :'Contracts: '+n+'\\nLoss at stop incl. commissions + 1 tick: '+(n*per).toFixed(2)+' USD ('+(100*n*per/eq).toFixed(2)+'%)'}
 out.textContent=s+'\\nR:R must be at least 1.5 after costs (rule C7).'}
const eq_=document.getElementById('eq'),rp_=document.getElementById('rp'),en_=document.getElementById('en'),st_=document.getElementById('st'),mk_=document.getElementById('mk');
</script></div></section>"""


def _jsonable(x):
    if isinstance(x, pd.DataFrame):
        return x.to_dict("records")
    if isinstance(x, pd.Series):
        return {str(k): v for k, v in x.items()}
    if isinstance(x, (np.floating, np.integer, np.bool_)):
        return x.item()
    return str(x)


def main():
    now = pd.Timestamp.now(tz="UTC")
    raw_dir = RAW / now.strftime("%Y%m%d_%H%M")
    results = []
    for market in DISPLAYED:
        try:
            results.append(summarize(market, now, raw_dir))
        except Exception as e:                   # one bad source must not hide the other markets
            results.append({"market": market, "error": repr(e)})
    OUT.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "results.json").write_text(json.dumps({"now_utc": str(now), "results": results}, indent=1, default=_jsonable),
                                          encoding="utf-8")       # every displayed number, for independent re-computation
    path = OUT / f"{now.tz_convert(VN):%Y-%m-%d_%H%M}.html"
    path.write_text(render(results, now), encoding="utf-8")
    print("Report:", path)
    for r in results:
        print(r["market"], "ERROR " + r["error"] if "error" in r else
              ", ".join(f"{k} {s}" for k, (s, _) in r["blocks"].items()))
    if hasattr(os, "startfile"):
        os.startfile(path)


if __name__ == "__main__":
    main()
