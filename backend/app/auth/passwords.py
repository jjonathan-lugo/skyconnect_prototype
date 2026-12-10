"""Password hashing (NFRSec-06). Login will reuse this module."""

from argon2 import PasswordHasher

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Return a salted Argon2 hash, so the same password hashes differently each time."""
    return _hasher.hash(password)
