import csv
import io

import numpy as np
import pandas as pd


def parse_table(content: bytes, max_samples: int = 2_000_000) -> pd.DataFrame:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Use a UTF-8 CSV or TXT file.") from exc
    if not text.strip() or "\x00" in text:
        raise ValueError("The file is empty or is not a text recording.")
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) > max_samples + 1:
        raise ValueError(f"Recording exceeds the {max_samples:,} sample limit.")
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:20]), delimiters=",;\t")
        sep = dialect.delimiter
        rows = list(csv.reader(lines, delimiter=sep))
    except csv.Error:
        sep = r"\s+"
        rows = [line.split() for line in lines]
    if not rows or len(rows[0]) > 32 or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("Malformed table: each row must have the same number of columns (maximum 32).")
    first = rows[0]

    def numeric(value: str) -> bool:
        try:
            float(value)
            return True
        except ValueError:
            return False

    header = None if all(numeric(x) or x.strip().lower() in ("", "na", "n/a", "null") for x in first) else 0
    if header == 0 and len({x.strip() for x in first}) != len(first):
        raise ValueError("Column headers must be unique. Rename duplicate headers before importing.")
    try:
        frame = pd.read_csv(
            io.StringIO(text), sep=sep, header=header, engine="python", skip_blank_lines=False
        )
    except (ValueError, pd.errors.ParserError) as exc:
        raise ValueError("Could not read the CSV/TXT table. Check delimiters and row lengths.") from exc
    frame.columns = [
        str(c).strip() if header == 0 else f"Column {i + 1}" for i, c in enumerate(frame.columns)
    ]
    if frame.empty or len(frame) > max_samples:
        raise ValueError("Recording has no samples or exceeds the sample limit.")
    if not any(pd.to_numeric(frame[c], errors="coerce").notna().mean() >= 0.5 for c in frame.columns):
        raise ValueError("No usable numeric columns were found.")
    # Retain lexical missing markers before pandas collapses them with NaN.
    # The public numeric table and import acceptance rules remain unchanged.
    lexical = pd.read_csv(
        io.StringIO(text),
        sep=sep,
        header=header,
        engine="python",
        skip_blank_lines=False,
        keep_default_na=False,
    )
    frame.attrs["missing_markers"] = {
        name: [
            str(v).strip().lower() in ("", "na", "n/a", "null", "none") or v is None
            for v in lexical.iloc[:, i]
        ]
        for i, name in enumerate(frame.columns)
    }
    return frame


def sampling_rate(time: np.ndarray) -> tuple[float, float]:
    if len(time) < 3 or not np.all(np.isfinite(time)):
        raise ValueError("Time column must contain at least three finite numeric timestamps.")
    intervals = np.diff(time)
    if np.any(intervals <= 0):
        raise ValueError("Timestamps must increase strictly. Remove duplicate or reversed timestamps.")
    median = float(np.median(intervals))
    irregularity = float(np.max(np.abs(intervals - median)) / median)
    return 1 / median, irregularity


def prepare_signal(values: np.ndarray, fs: float) -> tuple[np.ndarray, list[str]]:
    values = np.asarray(values, dtype=float).copy()
    if len(values) < fs * 3:
        raise ValueError("At least 3 seconds of ECG are required.")
    invalid = ~np.isfinite(values)
    if invalid.mean() > 0.02:
        raise ValueError("More than 2% of samples are missing or nonnumeric. Clean the source file first.")
    warnings: list[str] = []
    if invalid.any():
        runs = np.diff(np.flatnonzero(np.r_[True, np.diff(invalid) != 0, True]))
        longest = max(runs[invalid[np.r_[0, np.cumsum(runs)[:-1]]]], default=0)
        if longest > fs * 0.1 or invalid[0] or invalid[-1]:
            raise ValueError(
                "Missing-data gaps exceed 100 ms or touch a recording edge. Trim or repair the source."
            )
        locations = np.arange(len(values))
        values[invalid] = np.interp(locations[invalid], locations[~invalid], values[~invalid])
        warnings.append(f"Interpolated {int(invalid.sum())} missing samples; original samples are preserved.")
    if np.max(np.abs(values)) > 1e12:
        raise ValueError("Amplitude exceeds the supported numeric range. Check the channel and units.")
    return values, warnings
