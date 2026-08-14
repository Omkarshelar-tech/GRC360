import uuid
from collections.abc import Generator

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import decode_and_verify_access_token
from app.models.membership import Membership
from app.models.user import User
from fastapi import Depends, HTTPException, Path, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

reusable_oauth2 = HTTPBearer()

def get_db() -> Generator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

async def get_current_user(
    token: HTTPAuthorizationCredentials = Depends(reusable_oauth2),
    db: Session = Depends(get_db)
) -> User:
    try:
        payload = decode_and_verify_access_token(token.credentials)
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials"
            )

        user = db.query(User).filter(User.id == uuid.UUID(user_id)).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found"
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Inactive user"
            )
        return user
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        ) from e

class PermissionChecker:
    def __init__(self, role_at_least: str | None = None):
        self.role_at_least = role_at_least

    async def __call__(
        self,
        organization_id: uuid.UUID = Path(...),
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
    ) -> Membership:
        # strict tenant isolation check
        membership = db.query(Membership).filter(
            Membership.user_id == current_user.id,
            Membership.organization_id == organization_id
        ).first()

        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this organization"
            )

        if self.role_at_least:
            role_hierarchy = ["VIEWER", "ANALYST", "AUDITOR", "ADMIN", "OWNER"]
            try:
                user_idx = role_hierarchy.index(membership.role)
                req_idx = role_hierarchy.index(self.role_at_least)
            except ValueError as e:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Invalid role configuration"
                ) from e

            if user_idx < req_idx:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Insufficient permissions for this operation"
                )

        return membership

def validate_origin(request: Request) -> None:
    """Validate Origin or Referer header for cookie-based auth requests to prevent CSRF."""
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    allowed = settings.CORS_ORIGINS

    if origin:
        if origin not in allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Origin validation failed"
            )
        return

    if referer:
        matched = False
        for allowed_origin in allowed:
            if referer.startswith(allowed_origin):
                matched = True
                break
        if not matched:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Referer validation failed"
            )
        return
