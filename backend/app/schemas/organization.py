import datetime
import re
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class OrganizationCreate(BaseModel):
    name: str = Field(..., max_length=255)
    slug: str = Field(..., max_length=255)

    @field_validator("slug")
    @classmethod
    def validate_slug_format(cls, v: str) -> str:
        pattern = r"^[a-z0-9-]+$"
        if not re.match(pattern, v):
            raise ValueError("Slug must contain only lowercase letters, numbers, and hyphens")
        return v

class OrganizationResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    is_active: bool
    created_at: datetime.datetime
    updated_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)
