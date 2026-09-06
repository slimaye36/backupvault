from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session
from azure.core.exceptions import ResourceNotFoundError
from app.auth.dependencies import require_admin
from app.auth.security import hash_password
from app.config.settings import settings
from app.db import get_db
from app.models import AuditAction, AuditLog, File, UploadStatus, User
from app.schemas.admin import (AdminFileResponse, AdminPasswordResetRequest, AdminUserListResponse,
                               AdminUserResponse, AdminUserStatusRequest, AdminAuditResponse)
from app.schemas.files import FilePreviewResponse
from app.services.file_rules import mime_type_for_extension, preview_kind_for_extension
from app.storage.azure_blob import AzureBlobStorage
from app.api.files import get_blob_service, get_storage
from app.services.audit import write_audit

router = APIRouter(prefix="/api/admin", tags=["admin"])

def user_summary(db: Session, user: User) -> AdminUserResponse:
    count, size = db.query(func.count(File.id), func.coalesce(func.sum(File.size_bytes), 0)).filter(
        File.user_id == user.id, File.upload_status == UploadStatus.COMPLETED).first()
    return AdminUserResponse(id=str(user.id), email=user.email, role=user.role.value, is_active=user.is_active,
        created_at=user.created_at, updated_at=user.updated_at, last_login_at=user.last_login_at,
        file_count=int(count or 0), storage_bytes=int(size or 0))

@router.get("/users", response_model=AdminUserListResponse)
def list_users(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = (db.query(User, func.count(File.id).label("file_count"), func.coalesce(func.sum(File.size_bytes), 0).label("storage_bytes"))
        .outerjoin(File, (File.user_id == User.id) & (File.upload_status == UploadStatus.COMPLETED))
        .group_by(User.id).order_by(User.created_at.desc()).all())
    items = [AdminUserResponse(id=str(u.id), email=u.email, role=u.role.value, is_active=u.is_active,
        created_at=u.created_at, updated_at=u.updated_at, last_login_at=u.last_login_at,
        file_count=int(fc), storage_bytes=int(sb or 0)) for u, fc, sb in rows]
    return AdminUserListResponse(items=items, total=len(items))

@router.patch("/users/{user_id}/status", response_model=AdminUserResponse)
def set_user_status(user_id: int, payload: AdminUserStatusRequest, request: Request,
                    db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = db.get(User, user_id)
    if not user: raise HTTPException(status_code=404, detail="User not found")
    if user.id == admin.id and not payload.is_active:
        raise HTTPException(status_code=400, detail="You cannot disable your own account")
    user.is_active = payload.is_active
    user.token_version += 1
    write_audit(db, AuditAction.USER_STATUS_CHANGE, request, user_id=admin.id, target_user_id=user.id,
                details={"is_active": payload.is_active})
    db.commit(); db.refresh(user)
    return user_summary(db, user)

@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account")

    records = db.query(File).filter(File.user_id == user.id).all()
    try:
        blob_service = get_blob_service()
        for record in records:
            if record.blob_name:
                try:
                    blob_service.get_blob_client(container=record.blob_container, blob=record.blob_name).delete_blob(delete_snapshots="include")
                except ResourceNotFoundError:
                    pass
    except Exception:
        raise HTTPException(status_code=502, detail="Unable to delete user files. User was not deleted.")

    write_audit(db, AuditAction.ACCOUNT_DELETE, request, user_id=admin.id, target_user_id=user.id,
                details={"admin_deleted_user": True, "file_count": len(records)})
    for record in records:
        db.delete(record)
    db.delete(user)
    db.commit()

@router.post("/users/{user_id}/password", status_code=204)
def reset_user_password(user_id: int, payload: AdminPasswordResetRequest, request: Request,
                        db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = db.get(User, user_id)
    if not user: raise HTTPException(status_code=404, detail="User not found")
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    write_audit(db, AuditAction.ADMIN_PASSWORD_RESET, request, user_id=admin.id, target_user_id=user.id)
    db.commit()

def _admin_preview_kind(record: File) -> str | None:
    kind = preview_kind_for_extension(record.extension)
    if kind == "text" and record.size_bytes > settings.max_text_preview_bytes:
        return None
    return kind


@router.get("/files", response_model=list[AdminFileResponse])
def list_all_files(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.query(File, User.email).join(User, User.id == File.user_id).order_by(File.created_at.desc()).all()
    return [AdminFileResponse(id=str(f.id), user_id=str(f.user_id), user_email=email, original_filename=f.original_filename,
        extension=f.extension, category=f.category.value, size_bytes=f.size_bytes, upload_status=f.upload_status.value,
        preview_kind=_admin_preview_kind(f), created_at=f.created_at) for f,email in rows]

@router.get("/files/{file_id}/download")
def admin_download_file(file_id: int, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    record = db.query(File).filter(File.id == file_id, File.upload_status == UploadStatus.COMPLETED).first()
    if not record: raise HTTPException(status_code=404, detail="File not found")
    storage = get_storage()
    sas = storage.download_sas(record.blob_name, settings.azure_sas_download_expire_minutes, record.original_filename)
    write_audit(db, AuditAction.ADMIN_FILE_DOWNLOAD, request, user_id=admin.id, target_user_id=record.user_id, target_file_id=record.id)
    db.commit()
    return {"file_id": str(record.id), "download_url": f"{storage.blob_url(record.blob_name)}?{sas}",
            "expires_in_seconds": settings.azure_sas_download_expire_minutes * 60}


@router.get("/files/{file_id}/preview", response_model=FilePreviewResponse)
def admin_preview_file(file_id: int, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    record = db.query(File).filter(File.id == file_id, File.upload_status == UploadStatus.COMPLETED).first()
    if not record: raise HTTPException(status_code=404, detail="File not found")
    kind = preview_kind_for_extension(record.extension)
    if not kind:
        raise HTTPException(status_code=400, detail="This file type doesn't support in-browser preview")
    if kind == "text" and record.size_bytes > settings.max_text_preview_bytes:
        raise HTTPException(status_code=400, detail="File is too large to preview; download it instead")
    storage = get_storage()
    mime_type = mime_type_for_extension(record.extension)
    sas = storage.preview_sas(record.blob_name, settings.azure_sas_preview_expire_minutes, mime_type)
    write_audit(db, AuditAction.ADMIN_FILE_DOWNLOAD, request, user_id=admin.id, target_user_id=record.user_id,
                target_file_id=record.id, details={"preview": True})
    db.commit()
    return FilePreviewResponse(file_id=str(record.id), preview_url=f"{storage.blob_url(record.blob_name)}?{sas}",
        kind=kind, mime_type=mime_type, expires_in_seconds=settings.azure_sas_preview_expire_minutes * 60)

@router.delete("/files/{file_id}", status_code=204)
def admin_delete_file(file_id: int, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    record = db.query(File).filter(File.id == file_id).first()
    if not record: raise HTTPException(status_code=404, detail="File not found")
    try:
        get_blob_service().get_blob_client(container=record.blob_container, blob=record.blob_name).delete_blob(delete_snapshots="include")
    except ResourceNotFoundError: pass
    except Exception: raise HTTPException(status_code=502, detail="Unable to delete blob")
    write_audit(db, AuditAction.ADMIN_FILE_DELETE, request, user_id=admin.id, target_user_id=record.user_id, target_file_id=record.id)
    db.delete(record); db.commit()


@router.get("/audit-logs", response_model=list[AdminAuditResponse])
def list_audit_logs(limit: int = 200, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    limit = min(max(limit, 1), 500)
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [AdminAuditResponse(id=x.id, user_id=x.user_id, action=x.action.value, target_user_id=x.target_user_id,
        target_file_id=x.target_file_id, ip_address=x.ip_address, user_agent=x.user_agent, details=x.details, created_at=x.created_at) for x in rows]
