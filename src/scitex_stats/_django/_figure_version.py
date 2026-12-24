"""A figure of the page says which version of scitex-stats made it.

A PNG file is a signature, the block ``IHDR`` and further blocks. The version is
a text block directly behind ``IHDR``; programs that show the picture ignore it.
"""

from __future__ import annotations

import struct
import zlib
from typing import Optional

#: The signature (8 bytes) and ``IHDR`` (length, name, 13 bytes, checksum).
_HEAD = 33
_KEY = b"scitex-stats\0"
#: So many bytes from the start of a file are enough to find the version.
ENOUGH = 256


def with_version(png: bytes, version: str) -> bytes:
    """The same picture with the version in it."""
    text = b"tEXt" + _KEY + version.encode("ascii")
    block = (
        struct.pack(">I", len(text) - 4) + text + struct.pack(">I", zlib.crc32(text))
    )
    return png[:_HEAD] + block + png[_HEAD:]


def version_of(start: bytes) -> Optional[str]:
    """The version in the first bytes of a PNG file; ``None`` when it says none."""
    name = start[_HEAD + 4 : _HEAD + 8 + len(_KEY)]
    if name != b"tEXt" + _KEY:
        return None
    (length,) = struct.unpack(">I", start[_HEAD : _HEAD + 4])
    begin = _HEAD + 8 + len(_KEY)
    return start[begin : _HEAD + 8 + length].decode("ascii", "replace")


__all__ = ["ENOUGH", "version_of", "with_version"]

# EOF
