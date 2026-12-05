"""Bounded regular-file reads and complete, exclusive report publication."""
import os
from pathlib import Path
import stat
import tempfile
from .input import MAX_INPUT_BYTES, InputError


def read_input(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise InputError("Input must be a regular file.")
        if info.st_size > MAX_INPUT_BYTES:
            raise InputError(f"Input exceeds {MAX_INPUT_BYTES} bytes.")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(MAX_INPUT_BYTES + 1)
    finally:
        os.close(descriptor)
    if len(raw) > MAX_INPUT_BYTES:
        raise InputError(f"Input exceeds {MAX_INPUT_BYTES} bytes.")
    return raw


def publish_new(path, data):
    """Link a completed temporary file into a new name; never replace a target."""
    target = Path(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(prefix=".inventory-", dir=target.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
