"""Password hashing (scrypt) and HS256 JWT helpers using Python stdlib."""

import base64
import binascii
from datetime import UTC, datetime
import hashlib
import hmac
import json
import secrets

from app.core.config import settings

SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32


def _b64url_encode(data: bytes) -> str:
    """Encode bytes into unpadded base64url ASCII text."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    """Decode unpadded base64url ASCII text into raw bytes."""
    padded = segment + "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def hash_password(password: str) -> str:
    """Hash a plaintext password with random salt using scrypt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored scrypt hash."""
    try:
        alg, n_str, r_str, p_str, salt_hex, digest_hex = password_hash.split("$")
        if alg != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        candidate = hashlib.scrypt(
            plain_password.encode("utf-8"),
            salt=salt,
            n=int(n_str),
            r=int(r_str),
            p=int(p_str),
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate, expected)


def create_access_token(user_id: int) -> str:
    """Create a signed HS256 JWT containing user subject and expiration."""
    if settings.jwt_algorithm != "HS256":
        raise ValueError(f"Unsupported JWT algorithm: {settings.jwt_algorithm}")

    now = int(datetime.now(UTC).timestamp())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + settings.access_token_expire_minutes * 60,
    }
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature = hmac.new(
        settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(signature)}"


def decode_access_token(token: str) -> int | None:
    """Verify an HS256 JWT and return the integer user ID, or None if invalid."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    header_b64, payload_b64, sig_b64 = parts

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = _b64url_encode(
        hmac.new(settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    )
    if not hmac.compare_digest(expected_sig, sig_b64):
        return None

    try:
        header = json.loads(_b64url_decode(header_b64))
        payload = json.loads(_b64url_decode(payload_b64))
        exp = payload.get("exp") if isinstance(payload, dict) else None
        is_valid = (
            isinstance(header, dict)
            and header.get("alg") == "HS256"
            and isinstance(payload, dict)
            and isinstance(exp, int)
            and exp > int(datetime.now(UTC).timestamp())
        )
        return int(payload["sub"]) if is_valid else None
    except (ValueError, KeyError, TypeError, json.JSONDecodeError, binascii.Error):
        return None
