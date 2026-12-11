"""
Lock against observed outcomes of the test week (AGENTS.md, BACKCAST.md "Outside data").

The test week is 15 to 21 September 2025, local time (Europe/Berlin, CEST = UTC+2),
that is [2025-09-14 22:00 UTC, 2025-09-21 22:00 UTC). Every fetch script asks
`check_request` before a request and runs `drop_test_week` / `assert_clean` on the
result before anything is written to disk.
"""

import pandas as pd

TEST_START = pd.Timestamp("2025-09-14 22:00", tz="UTC")
TEST_END = pd.Timestamp("2025-09-21 22:00", tz="UTC")  # exclusive


def _utc(t) -> pd.Timestamp:
    t = pd.Timestamp(t)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def overlaps(start, end) -> bool:
    """True if the closed interval [start, end] touches the test week."""
    return _utc(start) < TEST_END and _utc(end) >= TEST_START


def check_request(start, end) -> None:
    """Refuse a request whose time range touches the test week."""
    if overlaps(start, end):
        raise RuntimeError(f"Request {start} .. {end} touches the test week; refused.")


def safe_chunks(year_start="2025-01-01 00:00", year_end="2026-01-01 00:00", freq="MS"):
    """
    Monthly UTC request windows covering the year, split around the test week.

    Returned ends are inclusive and stop one second before the next window, and
    the window before the test week ends one second before TEST_START.
    """
    edges = list(pd.date_range(_utc(year_start), _utc(year_end), freq=freq, tz="UTC"))
    if edges[-1] != _utc(year_end):
        edges.append(_utc(year_end))
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        b = b - pd.Timedelta(seconds=1)
        if not overlaps(a, b):
            out.append((a, b))
            continue
        if a < TEST_START:
            out.append((a, TEST_START - pd.Timedelta(seconds=1)))
        if b >= TEST_END:
            out.append((TEST_END, b))
    for a, b in out:
        check_request(a, b)
    return out


def drop_test_week(index: pd.DatetimeIndex) -> pd.Series:
    """Boolean mask, True for timestamps outside the test week."""
    idx = index.tz_localize("UTC") if index.tz is None else index.tz_convert("UTC")
    return ~((idx >= TEST_START) & (idx < TEST_END))


def assert_clean(index: pd.DatetimeIndex) -> None:
    if not drop_test_week(pd.DatetimeIndex(index)).all():
        raise RuntimeError("Data contains timestamps of the test week; not written.")
