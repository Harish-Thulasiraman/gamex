import hashlib
import hmac
import secrets

from app.config import SECRET_KEY


def generate_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(user_id: int, code: str) -> str:
    message = f"{user_id}:{code}".encode()
    return hmac.new(SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def code_matches(user_id: int, code: str, code_hash: str) -> bool:
    return hmac.compare_digest(hash_code(user_id, code), code_hash)