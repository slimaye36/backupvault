from fastapi import Request
from sqlalchemy.orm import Session
from app.models import AuditAction, AuditLog

def write_audit(
    db: Session,
    action: AuditAction,
    request: Request | None = None,
    user_id: int | None = None,
    target_user_id: int | None = None,
    target_file_id: int | None = None,
    details: dict | None = None,
) -> None:
    ip = request.client.host if request and request.client else None
    ua = request.headers.get("user-agent") if request else None
    db.add(AuditLog(user_id=user_id, action=action, target_user_id=target_user_id,
                    target_file_id=target_file_id, ip_address=ip, user_agent=ua, details=details))
