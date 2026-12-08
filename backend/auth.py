import hashlib
import secrets

DEFAULT_PASSWORD = "EventSphere@123"


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2 HMAC SHA-256 with 100,000 iterations.
    Never trims or modifies the password.
    Returns: salt$hash
    """
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000)
    return f"{salt}${dk.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify a plain-text password against a stored salt$hash string.
    Never trims or modifies the password.
    """
    try:
        if not stored_hash or not plain_password:
            return False
        if "$" in stored_hash:
            salt, hash_val = stored_hash.split("$", 1)
            dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 100000)
            return secrets.compare_digest(dk.hex(), hash_val)
        else:
            return plain_password == stored_hash
    except Exception:
        return False
