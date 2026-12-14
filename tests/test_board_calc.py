"""Layer L4 calculator (lab/live/board_calc.js), run with node against hand-computed cases."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "lab" / "live" / "board_calc.js"
CFG = {"data_ok": True, "taker": 0.0005, "maker": 0.0002, "slip_entry": 0.0001, "slip_stop_frac": 0.0002,
       "slip_stop_atr": 0.1, "atr15": 200.0, "funding_rate": 0.0001, "funding_interval_h": 8, "step": 0.001,
       "min_qty": 0.001, "min_notional": 50, "mmr": 0.004, "liq_buffer_atr": 1.0,
       "sigma_by_hours": [{"hours": 4, "sigma": 0.01}, {"hours": 24, "sigma": 0.02}]}
LONG = {"side": "LONG", "entry": 100000, "sl": 99000, "tp": 102000, "equity": 1000, "risk_pct": 1, "leverage": 10,
        "holding_hours": 10, "entry_type": "taker"}

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def run(inp, cfg=CFG):
    code = f"const m = require({json.dumps(str(JS))}); console.log(JSON.stringify(m.plan({json.dumps(inp)}, {json.dumps(cfg)})));"
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)


def test_long_plan_hand_computed():
    r = run(LONG)
    loss = (100010 - 98980) + 0.0005 * 100010 + 0.0005 * 98980 + 0.0001 * 100010 * 2     # ceil(10 h / 8 h) = 2 fundings
    gain = (102000 - 100010) - 0.0005 * 100010 - 0.0002 * 102000 - 0.0001 * 100010 * 2
    assert r["status"] == "OK" and r["fill"] == pytest.approx(100010) and r["stop_fill"] == pytest.approx(98980)
    assert r["loss_per_unit"] == pytest.approx(loss) and r["qty"] == pytest.approx(0.008)     # floor(10 / loss / 0.001)
    assert r["risk_usd"] == pytest.approx(0.008 * loss) and r["risk_usd"] <= 10
    assert r["rr_net"] == pytest.approx(gain / loss)
    assert r["liq"] == pytest.approx((100010 - 800.08 / 10 / 0.008) / 0.996)
    assert r["stop_sigma"] == pytest.approx(abs(__import__("math").log(99000 / 100000)) / 0.02)   # 10 h -> 24 h row


@pytest.mark.parametrize("change, reason", [
    ({"risk_pct": 0.1}, "below minimum quantity"),
    ({"leverage": 100}, "liquidation"),
    ({"side": ""}, "direction not chosen"),
    ({"side": "SHORT"}, "SHORT needs"),
    ({"sl": 101000}, "LONG needs"),
])
def test_rejections(change, reason):
    r = run({**LONG, **change})
    assert r["status"] == "REJECT" and any(reason in x for x in r["reasons"])


def test_invalid_data_blocks_every_plan():
    r = run(LONG, {**CFG, "data_ok": False, "data_note": "clock off by 16 s"})
    assert r["status"] == "REJECT" and "clock off" in r["reasons"][0]


def test_short_funding_not_charged_when_short_receives_and_probabilities_are_mirrored():
    grid = {"hours": 24, "down": [0.0, 0.02], "up": [0.0, 0.02],
            "p_down_first": [[0.5, 0.5], [0.1, 0.3]], "p_up_first": [[0.5, 0.1], [0.5, 0.3]],
            "p_neither": [[0, 0.4], [0.4, 0.4]]}
    short = {**LONG, "side": "SHORT", "sl": 101000, "tp": 99000}
    r = run(short, {**CFG, "grid_horizons": [grid]})
    assert r["funding_usd"] == 0                                  # positive rate: shorts receive, no cost counted
    long_view = run({**LONG, "sl": 99000, "tp": 101000}, {**CFG, "grid_horizons": [grid]})
    assert r["probs"]["sl_first"] == pytest.approx(long_view["probs"]["tp_first"], abs=0.01)
