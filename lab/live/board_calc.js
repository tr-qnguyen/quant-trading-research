// Trade plan calculator of the Market State Board (layer L4). One implementation: embedded in the page and tested
// with node (tests/test_board_calc.py). The trader chooses the direction; this code never proposes one.
// Costs: taker/maker fees, entry slippage, stop slippage max(frac x stop, atr_mult x ATR15m) (SPEC section 4), funding
// charged on ceil(holding / interval) events when the side pays (conservative). Isolated tier-1 liquidation as engine.py.

function lerp(a, b, t) { return a + (b - a) * t; }

// Bilinear lookup on a grid of log distances; null outside the grid.
function gridProb(g, down, up) {
  const xs = g.down, ys = g.up;
  if (down < xs[0] || down > xs[xs.length - 1] || up < ys[0] || up > ys[ys.length - 1]) return null;
  let i = 0; while (i < xs.length - 2 && down > xs[i + 1]) i++;
  let j = 0; while (j < ys.length - 2 && up > ys[j + 1]) j++;
  const tx = (down - xs[i]) / (xs[i + 1] - xs[i]), ty = (up - ys[j]) / (ys[j + 1] - ys[j]);
  const at = (m) => lerp(lerp(m[i][j], m[i + 1][j], tx), lerp(m[i][j + 1], m[i + 1][j + 1], tx), ty);
  return { sl_first: at(g.p_down_first), tp_first: at(g.p_up_first), neither: at(g.p_neither) };
}

// sigma (log units) of the first board horizon at or beyond the holding time; null beyond the last horizon.
function sigmaAt(rows, hours) {
  for (const r of rows || []) { if (r.hours >= hours) return r.sigma; }
  return null;
}

function plan(inp, cfg) {
  const reasons = [];
  const s = inp.side === "LONG" ? 1 : inp.side === "SHORT" ? -1 : 0;
  if (!cfg.data_ok) reasons.push("data not valid: " + (cfg.data_note || "see layer L0"));
  if (s === 0) reasons.push("direction not chosen (the board never chooses it)");
  const { entry, sl, tp, equity, risk_pct, leverage, holding_hours } = inp;
  if (!(entry > 0 && sl > 0 && tp > 0 && equity > 0 && risk_pct > 0 && leverage > 0 && holding_hours > 0))
    reasons.push("missing or non-positive input");
  if (s === 1 && !(sl < entry && entry < tp)) reasons.push("LONG needs stop < entry < target");
  if (s === -1 && !(tp < entry && entry < sl)) reasons.push("SHORT needs target < entry < stop");
  if (reasons.length) return { status: "REJECT", reasons };

  const feeIn = inp.entry_type === "maker" ? cfg.maker : cfg.taker;
  const fill = inp.entry_type === "maker" ? entry : entry * (1 + s * cfg.slip_entry);
  const stopSlip = Math.max(cfg.slip_stop_frac * sl, cfg.slip_stop_atr * cfg.atr15);
  const stopFill = sl - s * stopSlip;
  const events = Math.ceil(holding_hours / cfg.funding_interval_h);
  const fundingUnit = Math.max(0, s * cfg.funding_rate) * fill * events;
  const lossUnit = s * (fill - stopFill) + feeIn * fill + cfg.taker * stopFill + fundingUnit;
  const gainUnit = s * (tp - fill) - feeIn * fill - cfg.maker * tp - fundingUnit;
  const riskUsd = equity * risk_pct / 100;
  const qty = Math.floor(riskUsd / lossUnit / cfg.step + 1e-9) * cfg.step;
  const notional = qty * fill;
  if (qty < cfg.min_qty) reasons.push(`size ${qty.toFixed(3)} below minimum quantity ${cfg.min_qty}`);
  if (notional < cfg.min_notional) reasons.push(`notional ${notional.toFixed(2)} USDT below minimum ${cfg.min_notional}`);
  const margin = notional / leverage;
  const liq = qty > 0 ? (s === 1 ? (fill - margin / qty) / (1 - cfg.mmr) : (fill + margin / qty) / (1 + cfg.mmr)) : NaN;
  const buffer = cfg.liq_buffer_atr * cfg.atr15;
  if (qty > 0 && s * (sl - liq) < buffer) reasons.push(`liquidation ${liq.toFixed(1)} is not ${buffer.toFixed(1)} (1 ATR15m) beyond the stop: lower the leverage`);
  if (margin > equity) reasons.push("margin above equity");
  const rr = gainUnit / lossUnit;
  const down = s === 1 ? Math.log(entry / sl) : Math.log(entry / tp);     // log distance of the price falling to the level below
  const up = s === 1 ? Math.log(tp / entry) : Math.log(sl / entry);
  let horizon = null, probs = null;
  for (const h of cfg.grid_horizons || []) { if (h.hours >= holding_hours) { horizon = h; break; } }
  if (horizon) {
    const p = gridProb(horizon, down, up);
    if (p) probs = s === 1 ? p : { sl_first: p.tp_first, tp_first: p.sl_first, neither: p.neither };
  }
  return {
    status: reasons.length ? "REJECT" : "OK", reasons, qty, notional, margin, liq, fill, stop_fill: stopFill,
    loss_per_unit: lossUnit, gain_per_unit: gainUnit, risk_usd: qty * lossUnit, reward_usd: qty * gainUnit,
    rr_net: rr, breakeven_win_rate: 1 / (1 + rr), funding_events: events, funding_usd: qty * fundingUnit,
    fees_usd: qty * (feeIn * fill + cfg.taker * stopFill), stop_sigma: sigmaAt(cfg.sigma_by_hours, holding_hours) ? Math.abs(Math.log(sl / entry)) / sigmaAt(cfg.sigma_by_hours, holding_hours) : null,
    horizon_hours: horizon ? horizon.hours : null, probs,
  };
}

if (typeof module !== "undefined") module.exports = { plan, gridProb, sigmaAt };
