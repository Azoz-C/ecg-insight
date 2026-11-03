"""Bounded-memory read-only slices of the raw NPY member in saved NPZ revisions.

ZIP deflate is not randomly seekable: seeking a late sample can decompress earlier
bytes internally, but only the selected samples and a small stream buffer remain
in memory. This reader never opens other NPZ members and never rewrites archives.
"""

from pathlib import Path
from zipfile import BadZipFile, ZipFile

import numpy as np
from numpy.lib import format as npy_format

MAX_CONTEXT_BYTES = 16 * 1024 * 1024


class RawSampleView:
    """Expose a loaded bounded slice through original recording coordinates."""

    _quality_sample_view = True
    ndim = 1

    def __init__(self, values: np.ndarray, offset: int, total: int):
        self._values = values
        self._offset = offset
        self._total = total
        self.dtype = values.dtype

    def __len__(self):
        return self._total

    def __getitem__(self, item):
        if not isinstance(item, slice) or item.step not in (None, 1):
            raise ValueError("Only contiguous source-coordinate sample slices are supported.")
        start = 0 if item.start is None else item.start
        end = self._total if item.stop is None else item.stop
        if not self._offset <= start <= end <= self._offset + len(self._values):
            raise ValueError("Requested samples lie outside the loaded assessment context.")
        return self._values[start - self._offset : end - self._offset]


def load_raw_context(path: Path, fs: float, start: int, end: int | None):
    """Load complete intersecting ten-second windows plus one-second edge context."""
    if not np.isfinite(fs) or fs <= 0:
        raise ValueError("Invalid sampling rate.")
    try:
        with ZipFile(path, "r") as archive:
            entries = [info for info in archive.infolist() if info.filename == "raw.npy"]
            if len(entries) != 1:
                raise ValueError("The saved recording must contain exactly one raw signal member.")
            entry = entries[0]
            with archive.open(entry, "r") as stream:
                version = npy_format.read_magic(stream)
                if version == (1, 0):
                    shape, fortran, dtype = npy_format.read_array_header_1_0(stream)
                elif version in ((2, 0), (3, 0)):
                    shape, fortran, dtype = npy_format.read_array_header_2_0(stream)
                else:
                    raise ValueError("Unsupported saved signal format version.")
                dtype = np.dtype(dtype)
                if len(shape) != 1 or dtype.kind not in "iuf" or dtype.itemsize > 8:
                    raise ValueError("Saved raw signal must be a one-dimensional real numeric vector.")
                # Fortran and C ordering coincide for one-dimensional arrays.
                del fortran
                count = shape[0]
                data_start = stream.tell()
                if data_start + count * dtype.itemsize != entry.file_size:
                    raise ValueError("Saved raw signal length does not match its NPY header.")
                selected_end = count if end is None else end
                if not 0 <= start < selected_end <= count:
                    raise ValueError("Sample interval must be nonempty and lie within the recording.")
                width = max(1, round(10 * fs))
                if (selected_end - 1) // width - start // width + 1 > 1000:
                    raise ValueError(
                        "Requested interval is too large; request at most 1000 ten-second windows at a time."
                    )
                pad = round(fs)
                context_start = max(0, (start // width) * width - pad)
                context_end = min(count, ((selected_end - 1) // width + 1) * width + pad)
                byte_count = (context_end - context_start) * dtype.itemsize
                if byte_count > MAX_CONTEXT_BYTES:
                    raise ValueError("Requested interval is too large; request a smaller sample interval.")
                stream.seek(data_start + context_start * dtype.itemsize)
                data = stream.read(byte_count)
                if len(data) != byte_count:
                    raise ValueError("Saved raw signal is truncated.")
                return RawSampleView(np.frombuffer(data, dtype=dtype), context_start, count)
    except (BadZipFile, EOFError, OSError) as exc:
        raise ValueError("Saved raw signal archive is malformed or unavailable.") from exc
