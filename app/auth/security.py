import hashlib
import hmac
import os
import secrets

PBKDF2_ITERATIONS = 200_000
SESSION_COOKIE_NAME = "jobpulse_session"


def get_secret_key():
    return os.environ.get("SECRET_KEY", "jobpulse-local-dev-secret-key")


def hash_password(plain_password):
    """Hash a password with a random salt using PBKDF2-HMAC-SHA256."""
    password_bytes = str(plain_password).encode("utf-8")
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${derived.hex()}"


def verify_password(plain_password, stored_hash):
    """Verify a password against a stored PBKDF2 hash in constant time."""
    if not stored_hash or "$" not in str(stored_hash):
        return False
    parts = str(stored_hash).split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
    except ValueError:
        return False
    salt = parts[2]
    expected_hex = parts[3]
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        str(plain_password).encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    )
    return hmac.compare_digest(derived.hex(), expected_hex)


def generate_session_token():
    return secrets.token_urlsafe(32)


def sign_cookie_value(raw_token, secret_key=None):
    """Sign a session token with HMAC-SHA256 before storing it in a cookie."""
    key = (secret_key or get_secret_key()).encode("utf-8")
    sig = hmac.new(key, raw_token.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{raw_token}.{sig}"


def unsign_cookie_value(cookie_value, secret_key=None):
    """Verify a signed cookie and return the raw session token, or None if invalid."""
    if not cookie_value or "." not in str(cookie_value):
        return None
    raw_token, provided_sig = str(cookie_value).rsplit(".", 1)
    if raw_token == "" or provided_sig == "":
        return None
    key = (secret_key or get_secret_key()).encode("utf-8")
    expected_sig = hmac.new(key, raw_token.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        return None
    return raw_token
