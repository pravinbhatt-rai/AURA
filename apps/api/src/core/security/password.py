from __future__ import annotations

import structlog
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

logger = structlog.get_logger(__name__)

# Production-grade Argon2id parameters
# OWASP recommends: m=19456 (19 MiB), t=2, p=1 minimum
# These are tuned for good security vs. performance balance
_hasher = PasswordHasher(
    time_cost=3,       # number of iterations
    memory_cost=65536,  # 64 MiB in KiB
    parallelism=4,     # number of parallel threads
    hash_len=32,       # length of hash in bytes
    salt_len=16,       # length of salt in bytes
    encoding="utf-8",
)


def hash_password(plain: str) -> str:
    """
    Hash a plaintext password using Argon2id.

    Returns the full Argon2 hash string including algorithm params and salt.
    """
    return _hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """
    Verify a plaintext password against its Argon2 hash.

    Returns True if the password matches, False otherwise.
    Never raises exceptions for mismatches — only logs unexpected errors.
    """
    try:
        return _hasher.verify(hashed, plain)
    except VerifyMismatchError:
        # Password does not match — this is normal, not an error
        return False
    except (VerificationError, InvalidHashError) as exc:
        # Hash is malformed or algorithm mismatch
        logger.warning("Password verification failed due to invalid hash", error=str(exc))
        return False
    except Exception as exc:
        logger.error("Unexpected error during password verification", error=str(exc))
        return False


def needs_rehash(hashed: str) -> bool:
    """
    Check if a password hash needs to be rehashed (e.g., parameters changed).

    Should be called after successful verification — if True, rehash and save.
    """
    return _hasher.check_needs_rehash(hashed)
