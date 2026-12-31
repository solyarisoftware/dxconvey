"""dxconvey - read and report Yamaha DX7II SysEx dumps (read-only)."""

from __future__ import annotations

#: The version, and the day this number was written.  The two are one fact
#: in two halves and they move together: while the version is unpublished the date
#: is the day of the tree; for any published version, including 0.x, it is the
#: release date. Publication is explicit, not inferred from the major number.  `dxconvey about` prints both; `--version` prints the number
#: alone, so a script reads one word and a reader reads the pair.
__version__ = "0.1.0"
__date__ = "2026-12-31"
#: Set only as part of an explicitly approved release.
__released__ = True

__all__ = ["__version__", "__date__", "__released__"]
