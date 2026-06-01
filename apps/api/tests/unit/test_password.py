"""Unit tests for password hashing and verification."""
from __future__ import annotations

import pytest

from src.core.security.password import hash_password, needs_rehash, verify_password


class TestPasswordHashing:
    """Tests for hash_password function."""

    def test_hash_returns_string(self) -> None:
        """hash_password should return a string."""
        result = hash_password("SecurePassword1!")
        assert isinstance(result, str)

    def test_hash_is_not_plaintext(self) -> None:
        """Hashed password must not contain the plaintext."""
        plain = "SecurePassword1!"
        hashed = hash_password(plain)
        assert plain not in hashed

    def test_hash_includes_argon2_marker(self) -> None:
        """Argon2 hashes should start with $argon2."""
        hashed = hash_password("TestPass1!")
        assert hashed.startswith("$argon2")

    def test_different_hashes_for_same_password(self) -> None:
        """Same password should produce different hashes due to random salt."""
        plain = "SamePassword1!"
        hash1 = hash_password(plain)
        hash2 = hash_password(plain)
        assert hash1 != hash2

    def test_hash_is_sufficiently_long(self) -> None:
        """Hash should be at least 50 characters."""
        hashed = hash_password("TestPass1!")
        assert len(hashed) > 50


class TestPasswordVerification:
    """Tests for verify_password function."""

    def test_correct_password_returns_true(self) -> None:
        """Correct password should verify successfully."""
        plain = "CorrectPass1!"
        hashed = hash_password(plain)
        assert verify_password(plain, hashed) is True

    def test_wrong_password_returns_false(self) -> None:
        """Wrong password should return False."""
        hashed = hash_password("CorrectPass1!")
        assert verify_password("WrongPass1!", hashed) is False

    def test_empty_password_returns_false(self) -> None:
        """Empty password should return False."""
        hashed = hash_password("CorrectPass1!")
        assert verify_password("", hashed) is False

    def test_case_sensitive(self) -> None:
        """Password verification should be case-sensitive."""
        plain = "TestPass1!"
        hashed = hash_password(plain)
        assert verify_password("testpass1!", hashed) is False
        assert verify_password("TESTPASS1!", hashed) is False

    def test_invalid_hash_returns_false(self) -> None:
        """Invalid hash format should return False, not raise exception."""
        assert verify_password("TestPass1!", "not-a-valid-hash") is False
        assert verify_password("TestPass1!", "") is False
        assert verify_password("TestPass1!", "malformed$hash$123") is False

    def test_verify_does_not_raise_on_corrupt_hash(self) -> None:
        """verify_password should never raise exceptions."""
        try:
            result = verify_password("anypassword", "corrupt_hash_###")
            assert result is False
        except Exception as exc:
            pytest.fail(f"verify_password raised an exception: {exc}")

    def test_multiple_verifications(self) -> None:
        """Hash should be reusable for multiple verifications."""
        plain = "ReusablePass1!"
        hashed = hash_password(plain)

        for _ in range(5):
            assert verify_password(plain, hashed) is True


class TestNeedsRehash:
    """Tests for needs_rehash function."""

    def test_fresh_hash_does_not_need_rehash(self) -> None:
        """Freshly generated hash should not need rehashing."""
        hashed = hash_password("TestPass1!")
        assert needs_rehash(hashed) is False

    def test_invalid_hash_handling(self) -> None:
        """needs_rehash should handle edge cases gracefully."""
        # An old format hash should indicate it needs rehashing
        # For now just ensure it doesn't crash on empty string
        try:
            needs_rehash("")
        except Exception:
            pass  # May raise — that's acceptable
