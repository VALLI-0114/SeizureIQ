"""Reusable Siena timestamp parsing, annotation validation, and window labeling module.

Handles official Siena `hours.minutes.seconds` notation (including mixed `:`/`.`,
whitespace typos like `1 6.49.25`, midnight rollovers, dual clinical/electric onsets,
and Italian `opure` ambiguous timestamps). Never silently repairs ambiguous/malformed
timestamps and never assigns NEGATIVE labels to recordings without verified annotation
coverage.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

import numpy as np

LABEL_SEIZURE = 1
LABEL_NON_SEIZURE = 0
LABEL_UNCERTAIN_BOUNDARY = -1
LABEL_HELD_UNVERIFIED = -2

STATE_NAMES = {
    LABEL_SEIZURE: "SEIZURE",
    LABEL_NON_SEIZURE: "NON_SEIZURE",
    LABEL_UNCERTAIN_BOUNDARY: "UNCERTAIN_BOUNDARY",
    LABEL_HELD_UNVERIFIED: "HELD_UNVERIFIED",
}

# Strict clock pattern allowing `.` or `:` separators, optional whitespace before/after
_TIME_TOKEN_RE = re.compile(r"^\s*(\d{1,2})\s*[.:]\s*(\d{2})\s*[.:]\s*(\d{2})\s*$")
_SPACED_HOUR_RE = re.compile(r"^\s*(\d)\s+(\d)\s*[.:]\s*(\d{2})\s*[.:]\s*(\d{2})\s*$")


@dataclass(frozen=True)
class ParsedTimestamp:
    raw_text: str
    seconds_of_day: float | None
    status: str  # "OK", "AMBIGUOUS", "TYPO_NORMALIZED", "MALFORMED"
    note: str = ""
    candidates_sec: tuple[float, ...] = ()


def parse_hms_timestamp(raw_text: str) -> ParsedTimestamp:
    """Parse Siena `HH.MM.SS` (or mixed `:`/`.`) clock timestamp into seconds of day [0, 86400).

    NEVER interprets timestamps as decimal hours.
    Flags:
        - Multiple timestamps separated by `opure`/`oppure`/`;` -> AMBIGUOUS
        - Stray space inside 2-digit hour (`1 6.49.25`) -> TYPO_NORMALIZED (still reviewable)
        - Mixed `:` and `.` -> TYPO_NORMALIZED
        - Out-of-range h/m/s or unparseable -> MALFORMED
    """
    text = (raw_text or "").strip()
    if not text:
        return ParsedTimestamp(raw_text, None, "MALFORMED", "Empty timestamp")

    # Detect explicit ambiguity (e.g., "11.41.04 opure 11.40.43")
    if re.search(r"\bop+ure\b", text, re.IGNORECASE):
        parts = re.split(r"\bop+ure\b", text, flags=re.IGNORECASE)
        cands = []
        for p in parts:
            sub = parse_hms_timestamp(p)
            if sub.seconds_of_day is not None:
                cands.append(sub.seconds_of_day)
        return ParsedTimestamp(
            raw_text=text,
            seconds_of_day=None,
            status="AMBIGUOUS",
            note="Multiple alternative timestamps ('opure'/'oppure'); manual review required",
            candidates_sec=tuple(cands),
        )

    # Detect dual onset (e.g., "15.43.53 (CLINICAL ONSET); 15.43.59 (ELECTRIC ONSET)")
    if ";" in text or re.search(r"CLINICAL\s+ONSET.*ELECTRIC\s+ONSET", text, re.IGNORECASE):
        found = re.findall(r"\b\d{1,2}\s*[.:]\s*\d{2}\s*[.:]\s*\d{2}\b", text)
        cands = []
        for tok in found:
            sub = parse_hms_timestamp(tok)
            if sub.seconds_of_day is not None:
                cands.append(sub.seconds_of_day)
        if len(cands) >= 2:
            return ParsedTimestamp(
                raw_text=text,
                seconds_of_day=None,
                status="AMBIGUOUS",
                note="Multiple onset definitions (e.g., clinical vs electric); manual review required",
                candidates_sec=tuple(cands),
            )

    # Strip parenthetical notes like "(CLINICAL ONSET)"
    cleaned = re.sub(r"\([^)]*\)", "", text).strip()

    note = ""
    status = "OK"

    # Handle stray space inside 2-digit hour like "1 6.49.25"
    m_spaced = _SPACED_HOUR_RE.match(cleaned)
    if m_spaced:
        h, m, s = int(m_spaced.group(1) + m_spaced.group(2)), int(m_spaced.group(3)), int(m_spaced.group(4))
        status = "TYPO_NORMALIZED"
        note = "Removed stray whitespace inside hour digits"
    else:
        m_std = _TIME_TOKEN_RE.match(cleaned)
        if not m_std:
            return ParsedTimestamp(raw_text=text, seconds_of_day=None, status="MALFORMED", note=f"Unrecognized format: {cleaned!r}")
        h, m, s = int(m_std.group(1)), int(m_std.group(2)), int(m_std.group(3))
        if ":" in cleaned and "." in cleaned:
            status = "TYPO_NORMALIZED"
            note = "Mixed ':' and '.' separators in timestamp"
        elif ":" in cleaned:
            status = "TYPO_NORMALIZED"
            note = "Used ':' instead of '.' separator"

    if not (0 <= h <= 23 and 0 <= m <= 59 and 0 <= s <= 59):
        return ParsedTimestamp(
            raw_text=text,
            seconds_of_day=None,
            status="MALFORMED",
            note=f"Out-of-range HMS values: h={h}, m={m}, s={s}",
        )

    sec = float(h * 3600 + m * 60 + s)
    return ParsedTimestamp(raw_text=text, seconds_of_day=sec, status=status, note=note, candidates_sec=(sec,))


def clock_offset_from_start(event_sec: float, reg_start_sec: float, crosses_midnight: bool) -> float:
    """Convert a clock timestamp (seconds of day) to seconds elapsed since recording start.

    Handles single-midnight rollover (`reg_start > reg_end`).
    """
    delta = event_sec - reg_start_sec
    if delta < 0 and crosses_midnight:
        delta += 86400.0
    return delta


def compute_recording_duration_from_clock(reg_start_sec: float, reg_end_sec: float) -> tuple[float, bool]:
    """Return (duration_sec, crosses_midnight) from registration start/end clock times."""
    if reg_end_sec >= reg_start_sec:
        return reg_end_sec - reg_start_sec, False
    return (reg_end_sec + 86400.0) - reg_start_sec, True


def label_windows(
    window_starts_sec: np.ndarray,
    window_ends_sec: np.ndarray,
    seizure_intervals_sec: Iterable[tuple[float, float]],
    annotation_verified: bool,
    boundary_label: int = LABEL_UNCERTAIN_BOUNDARY,
    seizure_label: int = LABEL_SEIZURE,
    non_seizure_label: int = LABEL_NON_SEIZURE,
    held_label: int = LABEL_HELD_UNVERIFIED,
) -> tuple[np.ndarray, list[str], list[str]]:
    """Assign scientifically defensible labels to non-overlapping windows.

    Rules:
        - If `annotation_verified` is False: EVERY window receives `held_label` (-2).
          Never assigns negative labels without verified annotation coverage.
        - If window [w_start, w_end] is fully contained in a verified seizure interval: `seizure_label` (1).
        - If window partially overlaps any seizure interval: `boundary_label` (-1).
        - Otherwise (outside all verified intervals, and verified coverage): `non_seizure_label` (0).

    Returns:
        labels: int8 array of shape (N,)
        states: list of human-readable state strings
        relations: list describing window-to-seizure relationship
    """
    n = len(window_starts_sec)
    labels = np.full(n, held_label if not annotation_verified else non_seizure_label, dtype=np.int8)
    relations = ["UNVERIFIED_COVERAGE" if not annotation_verified else "OUTSIDE_ALL_SEIZURES"] * n

    intervals = [(float(s), float(e)) for s, e in seizure_intervals_sec]

    if annotation_verified and intervals:
        for i in range(n):
            ws = float(window_starts_sec[i])
            we = float(window_ends_sec[i])
            for idx, (ss, se) in enumerate(intervals, start=1):
                if ws >= ss and we <= se:
                    labels[i] = seizure_label
                    relations[i] = f"FULLY_CONTAINED_IN_SZ_{idx}[{ss:.1f},{se:.1f}]"
                    break
                if max(ws, ss) < min(we, se):
                    labels[i] = boundary_label
                    relations[i] = f"BOUNDARY_OVERLAP_SZ_{idx}[{ss:.1f},{se:.1f}]"
                    # Keep checking in case another interval fully contains it (rare)

    states = [STATE_NAMES.get(int(lbl), "UNKNOWN") for lbl in labels]
    return labels, states, relations
