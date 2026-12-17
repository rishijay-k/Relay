import pytest

from security.keys import (
    extract_key_prefix,
    generate_api_key,
    hash_api_key,
    verify_api_key,
)


def test_unique_api_keys():

    first = generate_api_key()
    second = generate_api_key()

    assert first.plaintext != second.plaintext
    assert first.digest != second.digest


def test_api_key_format():

    key = generate_api_key()

    assert key.plaintext.startswith("relay_")
    assert "." in key.plaintext
    assert extract_key_prefix(key.plaintext) == key.prefix


def test_hash_length():

    key = generate_api_key()

    assert len(key.digest) == 64
    assert key.digest != key.plaintext


def test_valid_api_key():

    key = generate_api_key()

    assert verify_api_key(
        key.plaintext,
        key.digest,
    )


def test_invalid_api_key():

    key = generate_api_key()

    assert not verify_api_key(
        "incorrect-key",
        key.digest,
    )


def test_hash_is_deterministic():

    key = generate_api_key()

    assert hash_api_key(key.plaintext) == key.digest


@pytest.mark.parametrize(
    "value",
    ["", "invalid", "relay_test", "relay_test."],
)
def test_invalid_key_format(value):

    with pytest.raises(ValueError):
        extract_key_prefix(value)
