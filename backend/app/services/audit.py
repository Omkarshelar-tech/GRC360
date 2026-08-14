import datetime
import uuid
from typing import Any

from app.models.audit import AuditLog
from sqlalchemy.orm import Session


class AuditAction:
    USER_REGISTERED = "USER_REGISTERED"
    LOGIN_SUCCESS = "LOGIN_SUCCESS"
    LOGIN_FAILED = "LOGIN_FAILED"
    LOGOUT = "LOGOUT"
    TOKEN_REFRESH = "TOKEN_REFRESH"
    TOKEN_REUSE_DETECTED = "TOKEN_REUSE_DETECTED"
    ORGANIZATION_CREATED = "ORGANIZATION_CREATED"
    MEMBER_ADDED = "MEMBER_ADDED"
    MEMBER_ROLE_CHANGED = "MEMBER_ROLE_CHANGED"
    MEMBER_REMOVED = "MEMBER_REMOVED"

def log_audit_event(
    db: Session,
    action: str,
    resource_type: str,
    resource_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    context_metadata: dict[str, Any] | None = None
) -> AuditLog:
    # Filter sensitive fields out of audit metadata
    clean_metadata = {}
    if context_metadata:
        sensitive_keys = {
            "password", "password_hash", "access_token",
            "refresh_token", "token_hash", "secret",
            "secret_key", "hashed_password", "jwt", "token"
        }
        for k, v in context_metadata.items():
            if k.lower() in sensitive_keys:
                clean_metadata[k] = "[REDACTED]"
            else:
                clean_metadata[k] = v

    audit_record = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        user_agent=user_agent,
        context_metadata=clean_metadata,
        created_at=datetime.datetime.now(datetime.UTC)
    )
    db.add(audit_record)
    return audit_record
