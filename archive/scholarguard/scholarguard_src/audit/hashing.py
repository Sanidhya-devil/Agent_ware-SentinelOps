"""Deterministic cryptographic hashing for inputs, notes, and records."""

import hashlib
from pathlib import Path


def hash_bytes(data: bytes) -> str:
    """Compute hex SHA-256 digest of arbitrary bytes."""
    return hashlib.sha256(data).hexdigest()


def hash_text(text: str) -> str:
    """Compute hex SHA-256 digest of a string encoded as UTF-8."""
    return hash_bytes(text.encode("utf-8"))


def hash_file(file_path: str | Path, chunk_size: int = 65536) -> str:
    """Compute hex SHA-256 digest of a file in chunks without loading entire file to memory."""
    hasher = hashlib.sha256()
    p = Path(file_path)
    with open(p, "rb") as f:
        while chunk := f.read(chunk_size):
            hasher.update(chunk)
    return hasher.hexdigest()
