"""Light, resumable provider-latency probe for 15m candles (research/asset_data_model_review.md section G.3).
Stdlib only, read-only HTTP GETs, a few KB per poll; independent of the dashboard.

What is measured (and what is NOT):
- data age      = retrieval time - provider data time (Yahoo meta.regularMarketTime). Age of the newest quote.
- candle delay  = when a 15m candle FIRST appears as closed - its scheduled close (open + 15 min). It lies between
                  (previous poll - close) and (this poll - close): both bounds are stored. "Closed" means the provider
                  data time has passed the candle's close, i.e. the provider itself treats it as finished.
- now - last candle timestamp is NOT a provider delay and is not computed here.
Yahoo publishes no delay field for these tickers (exchangeDataDelayedBy absent), so the delay is measured, never assumed.

Raw records: data/raw/live/latency/candles_<start>.jsonl, append-only, one line per poll per ticker and one line per
newly closed candle. Checkpoint: data/raw/live/latency/candles_state.json (derived state; lets a restart know the
previous poll, so the lower bound is never invented across a gap).
Run:  python -m research.article15.candle_latency --hours 24 --every 60 [--tickers MNQH27.CME,MESH27.CME,...]
A restart resumes from the checkpoint and writes a NEW jsonl file; old files are never touched.

Binance USD-M mode (separate process, raw binance_candles_<start>.jsonl, checkpoint binance_candles_state.json):
  python -m research.article15.candle_latency --binance BTCUSDT --hours 24
- Polls GET /fapi/v1/klines (limit 5, weight 1) in a burst around each 15m close (BURST offsets) instead of once a
  minute, because the expected delay is far below a minute; the polling interval sets the width of each interval.
- A candle counts as available-as-closed at the first response that also holds the NEXT candle (provider rolled over).
- All delays are on Binance's clock: GET /fapi/v1/time once per burst gives offset = serverTime - (sent + recv)/2 and
  the round trip; clock_uncertainty_s = rtt/2 is stored with every candle.
- Each poll stores the verbatim body, its SHA256, HTTP status, x-mbx-used-weight-1m and all closed rows (revisions).
"""
import hashlib
import argparse
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "raw" / "live" / "latency"
STATE = OUT / "candles_state.json"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{t}?range=1d&interval=15m"
TICKERS = ["MNQZ26.CME", "MESZ26.CME", "MNQH27.CME", "MESH27.CME", "%5ENDX", "%5EGSPC"]   # Z26 + H27: roll week
BAR_S = 900
MAX_GAP_POLLS = 3          # a previous poll older than this many intervals is not used as a lower bound


def utc_s():
    return datetime.now(timezone.utc).timestamp()


def fetch(ticker):
    """(http_status, parsed json or None, error text or None, sent, received)."""
    sent = utc_s()
    req = urllib.request.Request(YAHOO.format(t=ticker), headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
            return r.status, json.loads(body), None, sent, utc_s()
    except urllib.error.HTTPError as e:
        return e.code, None, repr(e)[:200], sent, utc_s()
    except Exception as e:                           # network failure: recorded, never skipped silently
        return None, None, repr(e)[:200], sent, utc_s()


def closed_candles(payload):
    """Candles the provider treats as closed: open on the 15m grid and open + 15 min <= provider data time."""
    r = payload["chart"]["result"][0]
    data_time = r["meta"].get("regularMarketTime")
    q = r["indicators"]["quote"][0]
    out = []
    for i, t in enumerate(r.get("timestamp") or []):
        if t % BAR_S == 0 and data_time is not None and t + BAR_S <= data_time and q["close"][i] is not None:
            out.append({"open_s": t, "o": q["open"][i], "h": q["high"][i], "l": q["low"][i], "c": q["close"][i],
                        "v": q["volume"][i]})
    return data_time, r["meta"], out


def observe(ticker, prev_poll, last_seen, payload, status, err, sent, recv, interval):
    """Records for one poll: the poll itself and every candle closed for the first time. Pure (no I/O)."""
    poll = {"kind": "poll", "ticker": ticker, "sent_utc_s": sent, "recv_utc_s": recv, "http_status": status,
            "error": err}
    events = []
    if payload is not None:
        data_time, meta, closed = closed_candles(payload)
        poll.update(provider_data_time_s=data_time, data_age_s=None if data_time is None else recv - data_time,
                    delay_field=meta.get("exchangeDataDelayedBy"), n_closed=len(closed),
                    last_closed_open_s=closed[-1]["open_s"] if closed else None,
                    last_two_closed=closed[-2:])       # kept to detect later revisions of a "closed" candle
        lower_ok = prev_poll is not None and recv - prev_poll <= MAX_GAP_POLLS * interval + 30
        for c in closed:
            if last_seen is not None and c["open_s"] <= last_seen:
                continue
            close = c["open_s"] + BAR_S
            events.append({"kind": "candle_first_closed", "ticker": ticker, "candle_open_s": c["open_s"],
                           "expected_close_s": close, "first_seen_recv_s": recv, "provider_data_time_s": data_time,
                           "delay_upper_s": recv - close,
                           "delay_lower_s": max(prev_poll - close, 0) if lower_ok else None,
                           "first_poll_after_gap": not lower_ok, "candle": c})
    return poll, events


def load_state():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(state):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state), encoding="utf-8")
    os.replace(tmp, STATE)


# ---------------------------------------------------------------- Binance USD-M
BINANCE_KLINES = "https://fapi.binance.com/fapi/v1/klines?symbol={s}&interval=15m&limit=5"
BINANCE_TIME = "https://fapi.binance.com/fapi/v1/time"
BURST = [-3, 0.5, 1, 1.5, 2, 3, 5, 8, 13, 20, 30, 60, 120, 300, 600]     # seconds from each 15m close
B_STATE = OUT / "binance_candles_state.json"
MAX_GAP_S = 120            # a previous poll more than this before the close leaves the lower bound unknown


def binance_rows(body):
    """Parsed klines: open_s, close_s = open + 15 min (Binance closeTime = open + 15 min - 1 ms, checked), floats."""
    out = []
    for k in body:
        o, ct = int(k[0]), int(k[6])
        if ct != o + BAR_S * 1000 - 1:
            raise ValueError(f"unexpected closeTime {ct} for open {o}")
        out.append({"open_s": o // 1000, "close_s": o // 1000 + BAR_S, "o": float(k[1]), "h": float(k[2]),
                    "l": float(k[3]), "c": float(k[4]), "v": float(k[5]), "trades": int(k[8])})
    return out


def binance_observe(symbol, prev_poll_srv, last_seen, rows, status, err, sent, recv, offset, rtt):
    """Records for one klines poll. Times *_srv are on Binance's clock (local + offset). Pure (no I/O)."""
    recv_srv = recv + offset if offset is not None else None
    poll = {"kind": "poll", "provider": "binance", "ticker": f"BINANCE:{symbol}", "sent_utc_s": sent,
            "recv_utc_s": recv, "recv_server_s": recv_srv, "clock_offset_s": offset, "rtt_s": rtt,
            "http_status": status, "error": err}
    if rows is None:
        return poll, []
    opens = {r["open_s"] for r in rows}
    closed = [r for r in rows if r["close_s"] in opens]
    poll.update(n_rows=len(rows), closed_rows=closed, last_closed_open_s=closed[-1]["open_s"] if closed else None)
    events = []
    new = [c for c in closed if last_seen is None or c["open_s"] > last_seen]
    if last_seen is not None and new:
        gap = list(range(last_seen + BAR_S, new[0]["open_s"], BAR_S))
        if gap:
            events.append({"kind": "candles_not_observed", "ticker": poll["ticker"], "candle_opens_s": gap,
                           "reason": "closed and rolled out of the 5-row window between two polls"})
    for c in new:
        close = c["close_s"]
        skipped = last_seen is not None and c["open_s"] > last_seen + BAR_S      # candles in between never observed
        lower_ok = (prev_poll_srv is not None and recv_srv is not None and not skipped
                    and prev_poll_srv >= close - MAX_GAP_S)
        events.append({"kind": "candle_first_closed", "ticker": poll["ticker"], "candle_open_s": c["open_s"],
                       "expected_close_s": close, "first_seen_recv_s": recv, "first_seen_server_s": recv_srv,
                       "last_unavailable_server_s": prev_poll_srv if lower_ok else None,
                       "delay_upper_s": None if recv_srv is None else recv_srv - close,
                       "delay_lower_s": max(prev_poll_srv - close, 0.0) if lower_ok else None,
                       "clock_uncertainty_s": None if rtt is None else rtt / 2,
                       "first_poll_after_gap": not lower_ok, "candle": c})
    return poll, events


def _get(url):
    sent = utc_s()
    req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read(), dict(r.headers), None, sent, utc_s()
    except urllib.error.HTTPError as e:
        return e.code, e.read() if hasattr(e, "read") else b"", dict(e.headers or {}), repr(e)[:200], sent, utc_s()
    except Exception as e:
        return None, b"", {}, repr(e)[:200], sent, utc_s()


def clock_offset():
    """(offset s, rtt s, record): Binance serverTime minus the local midpoint of the request."""
    status, body, _, err, sent, recv = _get(BINANCE_TIME)
    rec = {"kind": "clock", "provider": "binance", "sent_utc_s": sent, "recv_utc_s": recv, "http_status": status,
           "error": err, "body": body.decode("utf-8", "replace")[:200]}
    if status != 200:
        return None, None, rec
    off = json.loads(body)["serverTime"] / 1000 - (sent + recv) / 2
    rec.update(offset_s=off, rtt_s=recv - sent)
    return off, recv - sent, rec


def burst_schedule(local_now, offset):
    """(next 15m close on Binance's clock, local send times of the BURST polls). Without an offset (clock check failed)
    the local clock is used; the delays are then unknown on the server clock (binance_observe stores None)."""
    off = offset or 0.0
    close_srv = ((local_now + off) // BAR_S + 1) * BAR_S
    return close_srv, [close_srv + k - off for k in BURST]


def run_binance(symbol, hours):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"binance_candles_{datetime.now(timezone.utc):%Y%m%d_%H%M}.jsonl"
    state = json.loads(B_STATE.read_text(encoding="utf-8")) if B_STATE.exists() else {}
    url = BINANCE_KLINES.format(s=symbol)
    end = time.time() + hours * 3600

    def write(recs):
        with path.open("a", encoding="utf-8") as f:
            for rec in recs:
                f.write(json.dumps(rec) + "\n")

    while time.time() < end:
        off, rtt, rec = clock_offset()
        write([rec])
        _, sends = burst_schedule(time.time(), off)
        for t_send in sends:
            wait = t_send - time.time()
            if wait > 0:
                time.sleep(wait)
            status, body, headers, err, sent, recv = _get(url)
            rows = None
            if status == 200:
                try:
                    rows = binance_rows(json.loads(body))
                except (ValueError, KeyError, IndexError) as e:
                    err = f"parse: {e!r}"[:200]
            poll, events = binance_observe(symbol, state.get("last_poll_server_s"), state.get("last_closed_open_s"),
                                           rows, status, err, sent, recv, off, rtt)
            poll.update(endpoint=url, body=body.decode("utf-8", "replace"), body_sha256=hashlib.sha256(body).hexdigest(),
                        used_weight_1m=headers.get("x-mbx-used-weight-1m") or headers.get("X-MBX-USED-WEIGHT-1M"))
            write([poll] + events)
            if rows is not None and off is not None:
                state["last_poll_server_s"] = recv + off
                if poll["last_closed_open_s"] is not None:
                    state["last_closed_open_s"] = max(poll["last_closed_open_s"], state.get("last_closed_open_s") or 0)
            tmp = B_STATE.with_suffix(".tmp")
            tmp.write_text(json.dumps(state), encoding="utf-8")
            os.replace(tmp, B_STATE)
            if status in (418, 429):                 # rate-limit / ban signal: stop, never retry harder
                write([{"kind": "stopped", "reason": f"HTTP {status}", "retry_after": headers.get("Retry-After")}])
                return path
    print("done", path)
    return path


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--hours", type=float, default=24)
    a.add_argument("--every", type=int, default=60)
    a.add_argument("--tickers", default=",".join(TICKERS), help="comma-separated Yahoo tickers (%%5E for ^)")
    a.add_argument("--binance", help="Binance USD-M symbol, e.g. BTCUSDT: run the Binance burst probe instead")
    args = a.parse_args()
    if args.binance:
        run_binance(args.binance, args.hours)
        return
    tickers = args.tickers.split(",")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"candles_{datetime.now(timezone.utc):%Y%m%d_%H%M}.jsonl"
    state = load_state()
    end = time.time() + args.hours * 3600
    while time.time() < end:
        for t in tickers:
            s = state.get(t, {})
            status, payload, err, sent, recv = fetch(t)
            poll, events = observe(t, s.get("last_poll_recv_s"), s.get("last_closed_open_s"), payload, status, err,
                                   sent, recv, args.every)
            with path.open("a", encoding="utf-8") as f:
                for rec in [poll] + events:
                    f.write(json.dumps(rec) + "\n")
            if payload is not None:
                s["last_poll_recv_s"] = recv
                if poll.get("last_closed_open_s") is not None:
                    s["last_closed_open_s"] = max(poll["last_closed_open_s"], s.get("last_closed_open_s") or 0)
            state[t] = s
        save_state(state)
        time.sleep(max(args.every - (time.time() % args.every), 1))
    print("done", path)


if __name__ == "__main__":
    main()
