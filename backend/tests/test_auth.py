"""Unit and integration tests for security helpers and /api/auth endpoints."""

from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.db.session import ASYNC_SESSION_LOCAL
from app.main import app
from app.models.user import User


def test_password_and_jwt_helpers() -> None:
    """Verify scrypt password hashing and HS256 JWT signing/tamper detection."""
    hashed = hash_password("StrongPass123!")
    assert hashed.startswith("scrypt$")
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPass123!", hashed) is False
    assert verify_password("StrongPass123!", "invalid-hash") is False

    token = create_access_token(42)
    assert decode_access_token(token) == 42

    header, payload, signature = token.split(".")
    tampered_sig = ("A" if signature[0] != "A" else "B") + signature[1:]
    assert decode_access_token(f"{header}.{payload}.{tampered_sig}") is None
    assert decode_access_token("not-a-jwt") is None


async def test_auth_full_lifecycle() -> None:
    """Verify register, duplicate rejection, /me, logout, and login flow."""
    email = f"student_{uuid4().hex[:10]}@example.com"
    transport = ASGITransport(app=app)

    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            unauth_res = await client.get("/api/auth/me")
            assert unauth_res.status_code == 401

            reg_res = await client.post(
                "/api/auth/register",
                json={
                    "email": email,
                    "password": "Password123!",
                    "full_name": "Тестовий Студент",
                    "target_level": "middle",
                },
            )
            assert reg_res.status_code == 201
            assert "access_token" in reg_res.cookies
            assert "httponly" in reg_res.headers.get("set-cookie", "").lower()
            user_data = reg_res.json()
            assert user_data["email"] == email
            assert user_data["full_name"] == "Тестовий Студент"
            assert user_data["target_level"] == "middle"
            assert "password_hash" not in user_data

            dup_res = await client.post(
                "/api/auth/register",
                json={
                    "email": email,
                    "password": "Password123!",
                    "full_name": "Дублікат",
                    "target_level": "junior",
                },
            )
            assert dup_res.status_code == 409

            me_res = await client.get("/api/auth/me")
            assert me_res.status_code == 200
            assert me_res.json()["email"] == email

            logout_res = await client.post("/api/auth/logout")
            assert logout_res.status_code == 200

            after_logout_res = await client.get("/api/auth/me")
            assert after_logout_res.status_code == 401

            bad_login_res = await client.post(
                "/api/auth/login",
                json={"email": email, "password": "WrongPassword!"},
            )
            assert bad_login_res.status_code == 401

            login_res = await client.post(
                "/api/auth/login",
                json={"email": email, "password": "Password123!"},
            )
            assert login_res.status_code == 200
            assert "access_token" in login_res.cookies

            me_again_res = await client.get("/api/auth/me")
            assert me_again_res.status_code == 200
            assert me_again_res.json()["email"] == email
    finally:
        async with ASYNC_SESSION_LOCAL() as session:
            await session.execute(delete(User).where(User.email == email))
            await session.commit()
