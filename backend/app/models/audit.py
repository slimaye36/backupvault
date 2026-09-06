import enum
from datetime import datetime, timezone
from sqlalchemy import DateTime, Enum, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base

class AuditAction(str, enum.Enum):
    REGISTER = "register"
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILURE = "login_failure"
    LOGOUT = "logout"
    PASSWORD_CHANGE = "password_change"
    PASSWORD_RESET_REQUEST = "password_reset_request"
    PASSWORD_RESET = "password_reset"
    EMAIL_VERIFICATION_REQUEST = "email_verification_request"
    EMAIL_VERIFIED = "email_verified"
    ACCOUNT_DELETE = "account_delete"
    ADMIN_PASSWORD_RESET = "admin_password_reset"
    USER_STATUS_CHANGE = "user_status_change"
    UPLOAD_AUTHORIZE = "upload_authorize"
    UPLOAD_COMPLETE = "upload_complete"
    DOWNLOAD_AUTHORIZE = "download_authorize"
    FILE_DELETE = "file_delete"
    ADMIN_FILE_DOWNLOAD = "admin_file_download"
    ADMIN_FILE_DELETE = "admin_file_delete"

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[AuditAction] = mapped_column(Enum(AuditAction, values_callable=lambda enum_cls: [e.value for e in enum_cls]), nullable=False, index=True)
    target_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    target_file_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
