"""The ONE function that maps higher-timeframe values onto a lower timeframe (SPEC section 4)."""
import pandas as pd


def align_closed(htf, htf_freq, ltf_index, ltf_freq):
    """Value of the latest CLOSED higher-timeframe bar, as seen at the close of each lower-timeframe bar.
    Bars are indexed by open time; a bar is closed at open + freq. Example: at the 09:00 1h bar (closes 10:00)
    the 4h bar opened 04:00 (closed 08:00) is visible, the 08:00 bar is not.
    """
    src = htf.copy()
    src.index = htf.index + pd.Timedelta(htf_freq)
    out = src.reindex(ltf_index + pd.Timedelta(ltf_freq), method="ffill")
    out.index = ltf_index
    return out
