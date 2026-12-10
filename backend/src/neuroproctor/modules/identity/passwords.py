"""Cryptographically secure Argon2id password hashing and validation for NeuroProctor.

Conforms to OWASP Password Storage Cheat Sheet recommendations:
- Algorithm: Argon2id
- Memory cost (m): 65536 KiB (64 MiB)
- Time cost / iterations (t): 3
- Parallelism / lanes (p): 4
- Key length: 32 bytes
- Salt length: 16 cryptographically secure random bytes
"""

from __future__ import annotations

import base64
import re
import secrets
from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

# Standard parameters matching OWASP minimums
DEFAULT_MEMORY_COST = 65536  # 64 MiB
DEFAULT_ITERATIONS = 3
DEFAULT_LANES = 4
DEFAULT_KEY_LENGTH = 32
DEFAULT_SALT_LENGTH = 16

# Argon2id encoded string pattern
# Format: $argon2id$v=19$m=<m>,t=<t>,p=<p>$<base64_salt>$<base64_hash>
HASH_PATTERN = re.compile(
    r"^\$argon2id\$v=19\$m=(?P<m>\d+),t=(?P<t>\d+),p=(?P<p>\d+)\$(?P<salt>[A-Za-z0-9_-]+)\$(?P<hash>[A-Za-z0-9_-]+)$"
)

# Pre-computed dummy hash used to neutralize timing attacks when user does not exist
# Salt: 16 bytes of zeros, Password: "dummy_precomputed_constant_seed"
_DUMMY_SALT = bytes(16)
_DUMMY_KDF = Argon2id(
    salt=_DUMMY_SALT,
    length=DEFAULT_KEY_LENGTH,
    iterations=DEFAULT_ITERATIONS,
    lanes=DEFAULT_LANES,
    memory_cost=DEFAULT_MEMORY_COST,
)
_DUMMY_HASH = _DUMMY_KDF.derive(b"dummy_timing_neutralizer_seed")


def hash_password(
    password: str,
    *,
    iterations: int = DEFAULT_ITERATIONS,
    memory_cost: int = DEFAULT_MEMORY_COST,
    lanes: int = DEFAULT_LANES,
    key_length: int = DEFAULT_KEY_LENGTH,
) -> str:
    """Hash a plaintext password using Argon2id with a fresh random salt."""
    if not password:
        raise ValueError("Password cannot be empty")
    salt = secrets.token_bytes(DEFAULT_SALT_LENGTH)
    kdf = Argon2id(
        salt=salt,
        length=key_length,
        iterations=iterations,
        lanes=lanes,
        memory_cost=memory_cost,
    )
    derived = kdf.derive(password.encode("utf-8"))
    b64_salt = base64.urlsafe_b64encode(salt).decode("utf-8").rstrip("=")
    b64_hash = base64.urlsafe_b64encode(derived).decode("utf-8").rstrip("=")
    return f"$argon2id$v=19$m={memory_cost},t={iterations},p={lanes}${b64_salt}${b64_hash}"


def verify_password(password: str, encoded_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id formatted hash in constant time."""
    if not password or not encoded_hash:
        return False
    match = HASH_PATTERN.match(encoded_hash)
    if not match:
        return False
    try:
        m = int(match.group("m"))
        t = int(match.group("t"))
        p = int(match.group("p"))
        raw_salt = match.group("salt")
        raw_hash = match.group("hash")

        # Restore URL-safe base64 padding
        pad_salt = raw_salt + "=" * ((4 - len(raw_salt) % 4) % 4)
        salt = base64.urlsafe_b64decode(pad_salt)

        pad_hash = raw_hash + "=" * ((4 - len(raw_hash) % 4) % 4)
        expected_hash = base64.urlsafe_b64decode(pad_hash)

        kdf = Argon2id(
            salt=salt,
            length=len(expected_hash),
            iterations=t,
            lanes=p,
            memory_cost=m,
        )
        kdf.verify(password.encode("utf-8"), expected_hash)
        return True
    except (InvalidKey, ValueError, TypeError):
        return False


def dummy_verify_password(password: str) -> bool:
    """Execute dummy Argon2id derivation to ensure uniform timing when an email does not exist."""
    try:
        kdf = Argon2id(
            salt=_DUMMY_SALT,
            length=DEFAULT_KEY_LENGTH,
            iterations=DEFAULT_ITERATIONS,
            lanes=DEFAULT_LANES,
            memory_cost=DEFAULT_MEMORY_COST,
        )
        kdf.verify(password.encode("utf-8"), _DUMMY_HASH)
    except Exception:
        pass
    return False


def validate_password_strength(password: str) -> tuple[bool, str]:
    """Validate password against institutional security policies.

    Requirements:
    - Minimum 12 characters length
    - At least one uppercase letter (A-Z)
    - At least one lowercase letter (a-z)
    - At least one digit (0-9)
    - At least one special symbol (!@#$%^&*()_+-=[]{};':",./<>?|\\)
    - No bare whitespace prefix/suffix
    """
    if not password or len(password) < 12:
        return False, "Password must be at least 12 characters long"
    if len(password) > 128:
        return False, "Password must not exceed 128 characters"
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter (A-Z)"
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter (a-z)"
    if not re.search(r"\d", password):
        return False, "Password must contain at least one numeric digit (0-9)"
    if not re.search(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?`~]", password):
        return False, "Password must contain at least one special character"
    if password.strip() != password:
        return False, "Password must not begin or end with whitespace"
    return True, "Password meets security policy"
