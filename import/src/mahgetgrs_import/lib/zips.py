"""The dataset's month zips (SPEC.md §5.4): members' byte ranges, and zips written the same way every time."""

from __future__ import annotations

import os
import struct
import zipfile
from dataclasses import dataclass
from pathlib import Path

FIXED_TIME = (1980, 1, 1, 0, 0, 0)
LOCAL_HEADER = struct.Struct("<4sHHHHHIIIHH")  # 30 bytes
LOCAL_SIGNATURE = b"PK\x03\x04"


@dataclass(frozen=True)
class Member:
    name: str
    start: int        # first byte of the member's data in the zip
    end: int          # last byte (inclusive): `Range: bytes=start-end`
    size: int         # the file's size
    stored: bool      # not compressed: the bytes at start..end are the file itself


def members(path: Path) -> list[Member]:
    """Every member of a zip with the byte range of its data, read from the local headers."""
    found = []
    with zipfile.ZipFile(path) as archive, path.open("rb") as raw:
        for info in archive.infolist():
            if info.is_dir():
                continue
            raw.seek(info.header_offset)
            header = LOCAL_HEADER.unpack(raw.read(LOCAL_HEADER.size))
            if header[0] != LOCAL_SIGNATURE:
                raise ValueError(f"{path}: no local header for {info.filename}")
            name_length, extra_length = header[9], header[10]
            start = info.header_offset + LOCAL_HEADER.size + name_length + extra_length
            found.append(Member(info.filename, start, start + info.compress_size - 1, info.file_size,
                                info.compress_type == zipfile.ZIP_STORED))
    return found


def write_stored(path: Path, files: dict[str, bytes]) -> None:
    """A zip of `files`, stored (not compressed), names sorted, times fixed: the same files give the same bytes."""
    part = path.with_name(path.name + ".part")
    with zipfile.ZipFile(part, "w", compression=zipfile.ZIP_STORED) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            archive.writestr(info, files[name])
    os.replace(part, path)
