from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.security import create_access_token

USER = {"email": "dan@example.com", "password": "supersecret123", "name": "Dan"}


def register(client: TestClient, **overrides) -> dict:
    return client.post("/api/auth/register", json={**USER, **overrides})


def login_token(client: TestClient) -> str:
    response = client.post(
        "/api/auth/login", json={"email": USER["email"], "password": USER["password"]}
    )
    return response.json()["access_token"]


# lan-8: registration


def test_register_login_and_load_own_identity(client: TestClient) -> None:
    response = register(client)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == USER["email"]
    assert "password" not in body
    assert "hashed_password" not in body

    response = client.post(
        "/api/auth/login", json={"email": USER["email"], "password": USER["password"]}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]

    token = body["access_token"]
    response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["email"] == USER["email"]


# uppercase on purpose, emails should be case-insensitive
def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    register(client)
    response = register(client, email="DAN@example.com")

    assert response.status_code == 409


def test_register_rejects_short_password(client: TestClient) -> None:
    response = register(client, password="short")

    assert response.status_code == 422


# lan-8 + lan-9: login


def test_login_wrong_password_returns_401(client: TestClient) -> None:
    register(client)
    response = client.post(
        "/api/auth/login", json={"email": USER["email"], "password": "wrong-password"}
    )

    assert response.status_code == 401


def test_login_unknown_email_returns_401(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": "whatever123"}
    )

    assert response.status_code == 401


# lan-9: protected route


def test_me_without_token_returns_401(client: TestClient) -> None:
    response = client.get("/api/users/me")

    assert response.status_code == 401


def test_me_with_garbage_token_returns_401(client: TestClient) -> None:
    response = client.get("/api/users/me", headers={"Authorization": "Bearer not-a-real-token"})

    assert response.status_code == 401


def test_me_with_expired_token_returns_401(client: TestClient) -> None:
    user_id = register(client).json()["user_id"]
    token = create_access_token(user_id, expires_delta=timedelta(seconds=-1))
    response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_two_accounts_receive_only_their_own_identity(client: TestClient) -> None:
    first = register(client).json()
    second_credentials = {
        "email": "alex@example.com",
        "password": "another-secret123",
        "name": "Alex",
    }
    second_response = client.post("/api/auth/register", json=second_credentials)
    assert second_response.status_code == 201
    second = second_response.json()
    assert first["user_id"] != second["user_id"]

    first_token = login_token(client)
    second_login = client.post("/api/auth/login", json=second_credentials)
    assert second_login.status_code == 200
    second_token = second_login.json()["access_token"]

    # A caller cannot select another identity through a user_id query parameter.
    for token, expected, other in (
        (first_token, first, second),
        (second_token, second, first),
    ):
        response = client.get(
            "/api/users/me",
            params={"user_id": other["user_id"]},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        assert response.json()["user_id"] == expected["user_id"]
        assert response.json()["email"] == expected["email"]
        assert "hashed_password" not in response.json()
