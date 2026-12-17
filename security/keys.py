import hashlib
import hmac
import secrets
from dataclasses import dataclass


@dataclass(frozen=True)
class GeneratedAPIKey:
    plaintext: str
    prefix: str
    digest: str


def hash_api_key(api_key: str) -> str:

    return hashlib.sha256(
        api_key.encode("utf-8")
    ).hexdigest()


def generate_api_key() -> GeneratedAPIKey:

    prefix = secrets.token_hex(8)

    secret = secrets.token_urlsafe(32)

    plaintext = f"relay_{prefix}.{secret}"

    return GeneratedAPIKey(
        plaintext=plaintext,
        prefix=f"relay_{prefix}",
        digest=hash_api_key(plaintext),
    )


def verify_api_key(
    plaintext: str,
    expected_digest: str,
) -> bool:

    return hmac.compare_digest(
        hash_api_key(plaintext),
        expected_digest,
    )


def extract_key_prefix(api_key: str) -> str:

    prefix, separator, secret = api_key.partition(".")

    if (
        not separator
        or not prefix.startswith("relay_")
        or not secret
    ):
        raise ValueError("Invalid API key format")

    return prefix
