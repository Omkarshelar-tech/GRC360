import hashlib

from app.models.audit import AuditLog
from app.models.token import RefreshToken
from app.models.user import User
from app.services.audit import AuditAction
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_registration_success(client: TestClient, db: Session) -> None:
    # Registraton with valid inputs
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "register@test.com", "password": "secure_password_12_chars", "full_name": "Test User"}
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "register@test.com"
    assert data["full_name"] == "Test User"
    assert "id" in data

    # Verify DB state
    db_user = db.query(User).filter(User.email == "register@test.com").first()
    assert db_user is not None
    assert db_user.full_name == "Test User"

    # Verify Audit log
    audit = db.query(AuditLog).filter(AuditLog.action == AuditAction.USER_REGISTERED).first()
    assert audit is not None
    assert audit.actor_user_id == db_user.id

def test_password_validation_limits(client: TestClient) -> None:
    # Too short (< 12)
    response_short = client.post(
        "/api/v1/auth/register",
        json={"email": "short@test.com", "password": "short_pass", "full_name": "Test User"}
    )
    assert response_short.status_code == 422

    # Too long (> 128)
    long_pass = "a" * 129
    response_long = client.post(
        "/api/v1/auth/register",
        json={"email": "long@test.com", "password": long_pass, "full_name": "Test User"}
    )
    assert response_long.status_code == 422

def test_registration_duplicate_email(client: TestClient) -> None:
    # Setup first user
    client.post(
        "/api/v1/auth/register",
        json={"email": "duplicate@test.com", "password": "secure_password_12_chars", "full_name": "Test User"}
    )

    # Attempt second registration
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "duplicate@test.com", "password": "secure_password_12_chars", "full_name": "Another User"}
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Email already registered"

def test_login_success(client: TestClient, db: Session) -> None:
    # Register user
    client.post(
        "/api/v1/auth/register",
        json={"email": "login@test.com", "password": "secure_password_12_chars", "full_name": "Test User"}
    )

    # Successful login
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "login@test.com", "password": "secure_password_12_chars"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

    # Check cookie
    assert "refresh_token" in response.cookies
    refresh_cookie = response.cookies["refresh_token"]
    assert refresh_cookie != ""

    # Verify audit success log
    audit = db.query(AuditLog).filter(AuditLog.action == AuditAction.LOGIN_SUCCESS).first()
    assert audit is not None
    assert audit.context_metadata.get("email") == "login@test.com"

def test_login_failed_generic_error(client: TestClient, db: Session) -> None:
    # Attempt login with non-existent user
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent@test.com", "password": "secure_password_12_chars"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"

    # Verify failed audit log
    audit = db.query(AuditLog).filter(AuditLog.action == AuditAction.LOGIN_FAILED).first()
    assert audit is not None
    assert audit.context_metadata.get("email") == "nonexistent@test.com"

def test_me_endpoint_protected(client: TestClient) -> None:
    # Register and login
    client.post(
        "/api/v1/auth/register",
        json={"email": "me@test.com", "password": "secure_password_12_chars", "full_name": "Test User"}
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "me@test.com", "password": "secure_password_12_chars"}
    )
    access_token = login_res.json()["access_token"]

    # Get /me with valid token
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "me@test.com"

    # Get /me with invalid token
    me_res_invalid = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid_token"})
    assert me_res_invalid.status_code == 401

def test_refresh_token_rotation_and_reuse_rejection(client: TestClient, db: Session) -> None:
    # Register and login to generate token family
    client.post(
        "/api/v1/auth/register",
        json={"email": "refresh@test.com", "password": "secure_password_12_chars", "full_name": "Test User"}
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "refresh@test.com", "password": "secure_password_12_chars"}
    )
    token_1 = login_res.cookies["refresh_token"]

    # First refresh (uses token 1, rotates to token 2)
    refresh_res_1 = client.post("/api/v1/auth/refresh", cookies={"refresh_token": token_1})
    assert refresh_res_1.status_code == 200
    token_2 = refresh_res_1.cookies["refresh_token"]
    assert token_1 != token_2

    # Verify token 1 is marked as revoked, replaced_by is set to token 2
    token_1_hash = hashlib.sha256(token_1.encode()).hexdigest()
    db_token_1 = db.query(RefreshToken).filter(RefreshToken.token_hash == token_1_hash).first()
    assert db_token_1.revoked_at is not None
    assert db_token_1.replaced_by is not None

    # Second refresh: REUSE of token 1!
    # This should trigger family invalidation
    reuse_res = client.post("/api/v1/auth/refresh", cookies={"refresh_token": token_1})
    assert reuse_res.status_code == 401

    # Verify token 2 is now ALSO revoked as a result of the family invalidation
    token_2_hash = hashlib.sha256(token_2.encode()).hexdigest()
    db_token_2 = db.query(RefreshToken).filter(RefreshToken.token_hash == token_2_hash).first()
    assert db_token_2.revoked_at is not None

    # Verify audit log captures reuse
    audit_reuse = db.query(AuditLog).filter(AuditLog.action == AuditAction.TOKEN_REUSE_DETECTED).first()
    assert audit_reuse is not None

def test_unknown_refresh_token_no_revocation(client: TestClient, db: Session) -> None:
    # Register and login
    client.post(
        "/api/v1/auth/register",
        json={"email": "unknown@test.com", "password": "secure_password_12_chars", "full_name": "Test User"}
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@test.com", "password": "secure_password_12_chars"}
    )
    valid_token = login_res.cookies["refresh_token"]

    # Attempt refresh with unknown token
    unknown_token = "nonexistent_token_value_not_matching_any_hash"
    refresh_res = client.post("/api/v1/auth/refresh", cookies={"refresh_token": unknown_token})
    assert refresh_res.status_code == 401

    # Verify the valid token remains active (unrevoked)
    valid_token_hash = hashlib.sha256(valid_token.encode()).hexdigest()
    db_valid_token = db.query(RefreshToken).filter(RefreshToken.token_hash == valid_token_hash).first()
    assert db_valid_token.revoked_at is None

def test_logout_revokes_token(client: TestClient, db: Session) -> None:
    # Register and login
    client.post(
        "/api/v1/auth/register",
        json={"email": "logout@test.com", "password": "secure_password_12_chars", "full_name": "Test User"}
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "logout@test.com", "password": "secure_password_12_chars"}
    )
    token = login_res.cookies["refresh_token"]

    # Logout
    logout_res = client.post("/api/v1/auth/logout", cookies={"refresh_token": token})
    assert logout_res.status_code == 200
    assert "refresh_token" not in logout_res.cookies or logout_res.cookies.get("refresh_token") == ""

    # Verify token is revoked in db
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    db_token = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    assert db_token.revoked_at is not None

    # Verify audit log captures logout
    audit_logout = db.query(AuditLog).filter(AuditLog.action == AuditAction.LOGOUT).first()
    assert audit_logout is not None
