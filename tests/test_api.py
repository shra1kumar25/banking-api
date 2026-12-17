
from fastapi.testclient import TestClient
from app.main import app
from datetime import datetime, timedelta, timezone
import jwt
from app.auth import SECRET_KEY
client = TestClient(app)


def get_token(username, password):
    response = client.post(
        "/login",
        json={"username": username, "password": password}
    )
    return response.json()["access_token"]


def test_home():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Banking API Running"}


def test_valid_login():
    response = client.post(
        "/login",
        json={"username": "admin", "password": "admin123"}
    )
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_invalid_login():
    response = client.post(
        "/login",
        json={"username": "admin", "password": "wrongpassword"}
    )
    assert response.status_code == 401


def test_admin_cannot_access_manager_accounts():
    token = get_token("admin", "admin123")

    response = client.get(
        "/accounts",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403


def test_manager_can_access_accounts():
    token = get_token("manager", "manager123")

    response = client.get(
        "/accounts",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200

def test_expired_token():
    token = jwt.encode(
        {
            "username": "admin",
            "role": "ADMIN",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1)
        },
        SECRET_KEY,
        algorithm="HS256"
    )

    response = client.get(
        "/users",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Token has expired"
