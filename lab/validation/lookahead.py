"""Look-ahead detector (SPEC Tier A #3): a signal function must give the same decisions on truncated data."""
import pandas as pd


class LookAheadError(AssertionError):
    pass


def assert_no_lookahead(signal_fn, bars, cuts, time_col="signal_time"):
    """signal_fn(bars) -> DataFrame with `time_col`. For each cut, rerun on data before the cut: every decision
    taken on a bar before the cut must be identical to the full-data run. The last bar before the cut matters most:
    a function that peeks one bar ahead only differs there, so the signal function must not drop that bar."""
    full = signal_fn(bars)
    for cut in cuts:
        part = signal_fn({k: v[v.index < cut] for k, v in bars.items()})
        expected = full[full[time_col] < cut].reset_index(drop=True)
        got = part.reset_index(drop=True)
        try:
            pd.testing.assert_frame_equal(expected, got)
        except AssertionError as e:
            raise LookAheadError(f"decisions before {cut} change when later data is removed") from e
