"""Complete, no-replace publication of one conversion artifact, not a transaction."""

from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path


def _require_publication_support() -> None:
    """Refuse unsupported APIs; the actual link checks the destination filesystem."""
    if os.name == "nt":
        # Earlier Windows builds ignore mkdir's private-directory mode.
        version = sys.version_info[:3]
        if version < (3, 11, 10) or (3, 12, 0) <= version < (3, 12, 4):
            raise OSError("private output directories need Python 3.11.10, 3.12.4 or newer")
        if not hasattr(os, "link"):
            raise OSError("complete output publication needs hard links")
        return
    required = ("open", "mkdir", "link", "unlink", "rmdir")
    if not hasattr(os, "O_DIRECTORY") or any(
        getattr(os, name, None) not in getattr(os, "supports_dir_fd", ())
        for name in required
    ):
        raise OSError("complete output publication needs directory-relative hard-link APIs")


def write_complete_file(path: Path, content: bytes) -> None:
    """Close a private file before linking it to an absent final name.

    A private same-parent directory isolates temporary names from normal competing
    exporters. This is not a hostile-same-user or ancestor-replacement boundary.
    No final path is ever unlinked; earlier complete artifacts are not rolled back.
    No fsync or power-loss durability is promised.
    """
    parent_fd = staging_fd = file_fd = None
    staging_name = None
    created_file = False
    problem = None
    cleanup_errors = []
    try:
        _require_publication_support()
        # Windows accepts dir_fd=None only. Anchor both names in the same
        # absolute parent; Unix continues to pin the directories by descriptor.
        windows = os.name == "nt"
        parent = path.parent.absolute() if windows else path.parent
        parent.mkdir(parents=True, exist_ok=True)
        if not windows:
            flags = os.O_RDONLY | os.O_DIRECTORY
            parent_fd = os.open(parent, flags)
        while True:
            candidate = f".dxconvey-{secrets.token_hex(16)}"
            if windows:
                candidate = parent / candidate
            try:
                os.mkdir(candidate, 0o700, dir_fd=parent_fd)
            except FileExistsError:
                continue  # A competing creator owns this name; never clean it up.
            staging_name = candidate
            break
        if windows:
            artifact = staging_name / "artifact"
            destination = parent / path.name
        else:
            staging_fd = os.open(staging_name, flags, dir_fd=parent_fd)
            artifact = "artifact"
            destination = path.name
        file_fd = os.open(
            artifact, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666, dir_fd=staging_fd
        )
        created_file = True
        stream = os.fdopen(file_fd, "wb")
        file_fd = None  # The buffered stream now owns the descriptor, including close.
        with stream:
            if stream.write(content) != len(content):
                raise OSError("short write to private output file")
        # This is also the runtime filesystem capability check: no unsafe fallback.
        os.link(artifact, destination, src_dir_fd=staging_fd, dst_dir_fd=parent_fd)
    except (OSError, ValueError, NotImplementedError) as error:
        problem = error
    finally:
        def clean(operation, *args, **kwargs):
            try:
                operation(*args, **kwargs)
            except (OSError, NotImplementedError) as error:
                cleanup_errors.append(str(error))

        if file_fd is not None:
            clean(os.close, file_fd)
        if created_file:
            clean(os.unlink, artifact, dir_fd=staging_fd)
        if staging_fd is not None:
            clean(os.close, staging_fd)
        if staging_name is not None:
            # Only the private empty directory; never recursively remove contents.
            clean(os.rmdir, staging_name, dir_fd=parent_fd)
        if parent_fd is not None:
            clean(os.close, parent_fd)
    if problem is not None or cleanup_errors:
        detail = str(problem) if problem is not None else "temporary output cleanup failed"
        if cleanup_errors:
            detail += "; temporary cleanup errors: " + "; ".join(cleanup_errors)
        raise OSError(
            f"cannot finish output {path}: {detail}; complete output files may remain; "
            "inspect the destination before retrying"
        ) from problem
