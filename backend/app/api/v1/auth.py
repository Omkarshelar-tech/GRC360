import datetime
import hashlib
import secrets
import uuid
from typing import Any

from app.api.deps import get_current_user, get_db, validate_origin
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.token import RefreshToken
from app.models.user import User
from app.schemas.auth import TokenResponse, UserLogin, UserRegister
from app.schemas.user import UserResponse
from app.services.audit import AuditAction, log_audit_event
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

router = APIRouter()

def get_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    user_in: UserRegister,
    request: Request,
    db: Session = Depends(get_db)
) -> User:
    # Check if email is already taken
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    with db.begin_nested():
        user = User(
            email=user_in.email,
            password_hash=hash_password(user_in.password),
            full_name=user_in.full_name,
            is_active=True
        )
        db.add(user)
        db.flush()  # populate user.id

        # log audit transactionally
        log_audit_event(
            db=db,
            action=AuditAction.USER_REGISTERED,
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            context_metadata={"email": user_in.email}
        )
    db.commit()
    db.refresh(user)
    return user

@router.post("/login", response_model=TokenResponse)
def login(
    user_in: UserLogin,
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
) -> dict[str, Any]:
    generic_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid email or password"
    )

    user = db.query(User).filter(User.email == user_in.email).first()
    if not user or not verify_password(user_in.password, user.password_hash):
        # Transactional audit log for login failure
        with db.begin_nested():
            log_audit_event(
                db=db,
                action=AuditAction.LOGIN_FAILED,
                resource_type="user",
                actor_user_id=user.id if user else None,
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
                context_metadata={"email": user_in.email}
            )
        db.commit()
        raise generic_error

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive"
        )

    with db.begin_nested():
        # Create access JWT and refresh UUID token family
        access_token = create_access_token(user.id)
        refresh_token_str = secrets.token_urlsafe(32)
        refresh_jti = uuid.uuid4()
        refresh_family = uuid.uuid4()

        expire_at = datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

        db_refresh = RefreshToken(
            user_id=user.id,
            jti=refresh_jti,
            family_id=refresh_family,
            token_hash=get_token_hash(refresh_token_str),
            expires_at=expire_at
        )
        db.add(db_refresh)

        # log audit success
        log_audit_event(
            db=db,
            action=AuditAction.LOGIN_SUCCESS,
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            context_metadata={"email": user.email}
        )
    db.commit()

    # Set HttpOnly cookie
    response.set_cookie(
        key="refresh_token",
        value=refresh_token_str,
        httponly=True,
        samesite="lax",
        secure=settings.SECURE_COOKIE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600,
        path="/"
    )

    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
) -> dict[str, Any]:
    validate_origin(request)

    refresh_token_str = request.cookies.get("refresh_token")
    if not refresh_token_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token"
        )

    token_hash = get_token_hash(refresh_token_str)
    db_token = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()

    if not db_token:
        # Unknown token hash: reject immediately, do not revoke anything
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )

    now = datetime.datetime.now(datetime.UTC)

    # Replay/Reuse Detection: if token is already revoked
    if db_token.revoked_at is not None:
        with db.begin_nested():
            # Invalidate all tokens in the same family
            db.query(RefreshToken).filter(
                RefreshToken.family_id == db_token.family_id,
                RefreshToken.revoked_at.is_(None)
            ).update({"revoked_at": now}, synchronize_session=False)

            # Log audit
            log_audit_event(
                db=db,
                action=AuditAction.TOKEN_REUSE_DETECTED,
                resource_type="token",
                actor_user_id=db_token.user_id,
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent"),
                context_metadata={"family_id": str(db_token.family_id)}
            )
        db.commit()
        response.delete_cookie("refresh_token", path="/")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token reuse detected. Session invalidated."
        )

    expires_at_naive = db_token.expires_at.replace(tzinfo=None) if db_token.expires_at.tzinfo else db_token.expires_at
    now_naive = now.replace(tzinfo=None)
    if expires_at_naive < now_naive:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Expired refresh token"
        )

    # Rotate token
    with db.begin_nested():
        # Revoke old token
        new_jti = uuid.uuid4()
        db_token.revoked_at = now
        db_token.replaced_by = new_jti

        # Issue new token in the same family
        new_refresh_token_str = secrets.token_urlsafe(32)
        expire_at = now + datetime.timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

        new_db_token = RefreshToken(
            user_id=db_token.user_id,
            jti=new_jti,
            family_id=db_token.family_id,
            token_hash=get_token_hash(new_refresh_token_str),
            expires_at=expire_at
        )
        db.add(new_db_token)

        # log audit refresh
        log_audit_event(
            db=db,
            action=AuditAction.TOKEN_REFRESH,
            resource_type="token",
            actor_user_id=db_token.user_id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent")
        )
    db.commit()

    # Set new cookie
    response.set_cookie(
        key="refresh_token",
        value=new_refresh_token_str,
        httponly=True,
        samesite="lax",
        secure=settings.SECURE_COOKIE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600,
        path="/"
    )

    access_token = create_access_token(db_token.user_id)
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
) -> dict[str, str]:
    validate_origin(request)

    refresh_token_str = request.cookies.get("refresh_token")
    if refresh_token_str:
        token_hash = get_token_hash(refresh_token_str)
        db_token = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
        if db_token and db_token.revoked_at is None:
            now = datetime.datetime.now(datetime.UTC)
            with db.begin_nested():
                # Revoke entire family chain associated with this logout action
                db.query(RefreshToken).filter(
                    RefreshToken.family_id == db_token.family_id,
                    RefreshToken.revoked_at.is_(None)
                ).update({"revoked_at": now}, synchronize_session=False)

                # Log audit
                log_audit_event(
                    db=db,
                    action=AuditAction.LOGOUT,
                    resource_type="user",
                    actor_user_id=db_token.user_id,
                    ip_address=request.client.host if request.client else None,
                    user_agent=request.headers.get("user-agent")
                )
            db.commit()

    response.delete_cookie("refresh_token", path="/")
    return {"detail": "Successfully logged out"}

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user
