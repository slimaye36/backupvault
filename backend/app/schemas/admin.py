from datetime import datetime

from pydantic import BaseModel, Field


class AdminUserResponse(BaseModel):
    id: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    last_login_at: datetime | None
    file_count: int
    storage_bytes: int


class AdminUserListResponse(BaseModel):
    items: list[AdminUserResponse]
    total: int


class AdminUserStatusRequest(BaseModel):
    is_active: bool


class AdminPasswordResetRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)


class AdminFileResponse(BaseModel):
    id: str
    user_id: str
    user_email: str
    original_filename: str
    extension: str
    category: str
    size_bytes: int
    upload_status: str
    preview_kind: str | None = None
    created_at: datetime

class AdminAuditResponse(BaseModel):
    id: int
    user_id: int | None
    action: str
    target_user_id: int | None
    target_file_id: int | None
    ip_address: str | None
    user_agent: str | None
    details: dict | None
    created_at: datetime
