from app.core.security import hash_password, verify_password


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("supersecret123")
    assert hashed != "supersecret123"
    assert hashed.startswith("$argon2")
    assert verify_password("supersecret123", hashed)
    assert not verify_password("wrong-password", hashed)
