import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MembershipCreate(BaseModel):
    user_id: uuid.UUID
    role: str = Field(..., max_length=50)

    @field_validator("role")
    @classmethod
    def validate_role_enum(cls, v: str) -> str:
        allowed_roles = {"OWNER", "ADMIN", "AUDITOR", "ANALYST", "VIEWER"}
        if v not in allowed_roles:
            raise ValueError(f"Role must be one of {allowed_roles}")
        return v

class MembershipRoleUpdate(BaseModel):
    role: str = Field(..., max_length=50)

    @field_validator("role")
    @classmethod
    def validate_role_enum(cls, v: str) -> str:
        allowed_roles = {"OWNER", "ADMIN", "AUDITOR", "ANALYST", "VIEWER"}
        if v not in allowed_roles:
            raise ValueError(f"Role must be one of {allowed_roles}")
        return v

class MembershipResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    organization_id: uuid.UUID
    role: str
    created_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)
