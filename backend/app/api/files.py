from datetime import datetime, timezone
from uuid import uuid4

from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob import BlobServiceClient
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.models import AuditAction
from app.services.audit import write_audit
from app.config.settings import settings
from app.db import get_db
from app.models.file import File, FileCategory, UploadStatus
from app.models.user import User
from app.schemas.files import (
    FileDownloadResponse,
    FileItemResponse,
    FileListResponse,
    FilePreviewResponse,
    UploadAuthorizationRequest,
    UploadAuthorizationResponse,
    UploadCompleteResponse,
)
from app.services.file_rules import (
    category_for_extension,
    extension_for,
    mime_type_for_extension,
    preview_kind_for_extension,
    sanitize_filename,
)
from app.storage.azure_blob import AzureBlobStorage

router = APIRouter(prefix="/api/files", tags=["files"])


def get_storage() -> AzureBlobStorage:
    if not settings.azure_storage_account_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Azure storage is not configured",
        )
    return AzureBlobStorage(
        settings.azure_storage_account_name,
        settings.azure_storage_account_key,
        settings.azure_storage_container_name,
    )


def get_blob_service() -> BlobServiceClient:
    if not settings.azure_storage_account_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Azure storage is not configured",
        )
    return BlobServiceClient(
        account_url=f"https://{settings.azure_storage_account_name}.blob.core.windows.net",
        credential=settings.azure_storage_account_key,
    )


@router.post("/upload-authorization", response_model=UploadAuthorizationResponse)
def authorize_upload(
    payload: UploadAuthorizationRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.size_bytes > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds the 5 GB maximum size",
        )

    safe_name = sanitize_filename(payload.original_filename)
    extension = extension_for(safe_name)
    category = category_for_extension(extension)
    blob_name_id = uuid4()
    blob_name = f"{user.id}/{category.value}/{blob_name_id}_{safe_name}"

    record = File(
        user_id=user.id,
        original_filename=safe_name,
        extension=extension,
        mime_type=payload.mime_type,
        category=category,
        size_bytes=payload.size_bytes,
        blob_name=blob_name,
        blob_container=settings.azure_storage_container_name,
        upload_status=UploadStatus.UPLOADING,
    )
    db.add(record)
    db.flush()

    try:
        storage = get_storage()
        sas = storage.upload_sas(blob_name, settings.azure_sas_upload_expire_minutes)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(status_code=503, detail="Unable to prepare Azure upload")

    write_audit(
        db,
        AuditAction.UPLOAD_AUTHORIZE,
        request,
        user_id=user.id,
        target_file_id=record.id,
        details={"category": category.value, "size_bytes": payload.size_bytes},
    )
    db.commit()
    url = f"{storage.blob_url(blob_name)}?{sas}"

    return UploadAuthorizationResponse(
        file_id=str(record.id),
        blob_name=blob_name,
        upload_url=url,
        expires_in_seconds=settings.azure_sas_upload_expire_minutes * 60,
    )


@router.post("/{file_id}/upload-complete", response_model=UploadCompleteResponse)
def complete_upload(
    file_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = db.query(File).filter(
        File.id == file_id,
        File.user_id == user.id,
    ).first()
    if not record:
        raise HTTPException(status_code=404, detail="File not found")

    try:
        blob = get_blob_service().get_blob_client(
            container=record.blob_container,
            blob=record.blob_name,
        )
        properties = blob.get_blob_properties()
    except ResourceNotFoundError:
        record.upload_status = UploadStatus.FAILED
        db.commit()
        raise HTTPException(status_code=409, detail="Uploaded blob was not found")
    except Exception:
        record.upload_status = UploadStatus.FAILED
        db.commit()
        raise HTTPException(status_code=502, detail="Unable to verify uploaded blob")

    if properties.size != record.size_bytes:
        record.upload_status = UploadStatus.FAILED
        db.commit()
        raise HTTPException(status_code=409, detail="Uploaded blob size does not match")

    record.upload_status = UploadStatus.COMPLETED
    record.updated_at = datetime.now(timezone.utc)
    write_audit(db, AuditAction.UPLOAD_COMPLETE, request, user_id=user.id, target_file_id=record.id, details={"size_bytes": record.size_bytes})
    db.commit()

    return UploadCompleteResponse(
        file_id=str(record.id),
        status=record.upload_status.value,
    )


@router.get("", response_model=FileListResponse)
def list_files(
    category: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(File).filter(
        File.user_id == user.id,
        File.upload_status == UploadStatus.COMPLETED,
    )
    if category:
        try:
            category_enum = FileCategory(category.lower())
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid file category")
        query = query.filter(File.category == category_enum)

    records = query.order_by(File.created_at.desc()).all()

    def previewable_kind(record: File) -> str | None:
        kind = preview_kind_for_extension(record.extension)
        if kind == "text" and record.size_bytes > settings.max_text_preview_bytes:
            return None
        return kind

    # A file is treated as a duplicate when another completed upload for this
    # user shares the same content checksum (preferred, when available) or,
    # failing that, the same filename + size combination.
    signature_counts: dict[tuple, int] = {}
    for record in records:
        signature = (record.checksum,) if record.checksum else (record.original_filename.lower(), record.size_bytes)
        signature_counts[signature] = signature_counts.get(signature, 0) + 1

    items = []
    for record in records:
        signature = (record.checksum,) if record.checksum else (record.original_filename.lower(), record.size_bytes)
        items.append(
            FileItemResponse(
                id=str(record.id),
                original_filename=record.original_filename,
                extension=record.extension,
                mime_type=record.mime_type,
                category=record.category.value,
                size_bytes=record.size_bytes,
                checksum=record.checksum,
                upload_status=record.upload_status.value,
                is_duplicate=signature_counts[signature] > 1,
                preview_kind=previewable_kind(record),
                created_at=record.created_at,
                updated_at=record.updated_at,
            )
        )

    return FileListResponse(items=items, total=len(items))


@router.get("/{file_id}/download", response_model=FileDownloadResponse)
def authorize_download(
    file_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = db.query(File).filter(
        File.id == file_id,
        File.user_id == user.id,
        File.upload_status == UploadStatus.COMPLETED,
    ).first()
    if not record:
        raise HTTPException(status_code=404, detail="File not found")

    storage = get_storage()
    sas = storage.download_sas(
        record.blob_name,
        settings.azure_sas_download_expire_minutes,
    )
    write_audit(db, AuditAction.DOWNLOAD_AUTHORIZE, request, user_id=user.id, target_file_id=record.id)
    db.commit()
    return FileDownloadResponse(
        file_id=str(record.id),
        download_url=f"{storage.blob_url(record.blob_name)}?{sas}",
        expires_in_seconds=settings.azure_sas_download_expire_minutes * 60,
    )


@router.get("/{file_id}/preview", response_model=FilePreviewResponse)
def authorize_preview(
    file_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = db.query(File).filter(
        File.id == file_id,
        File.user_id == user.id,
        File.upload_status == UploadStatus.COMPLETED,
    ).first()
    if not record:
        raise HTTPException(status_code=404, detail="File not found")

    kind = preview_kind_for_extension(record.extension)
    if not kind:
        raise HTTPException(status_code=400, detail="This file type doesn't support in-browser preview")
    if kind == "text" and record.size_bytes > settings.max_text_preview_bytes:
        raise HTTPException(status_code=400, detail="File is too large to preview; download it instead")

    storage = get_storage()
    mime_type = mime_type_for_extension(record.extension)
    sas = storage.preview_sas(record.blob_name, settings.azure_sas_preview_expire_minutes, mime_type)
    write_audit(db, AuditAction.DOWNLOAD_AUTHORIZE, request, user_id=user.id, target_file_id=record.id, details={"preview": True})
    db.commit()
    return FilePreviewResponse(
        file_id=str(record.id),
        preview_url=f"{storage.blob_url(record.blob_name)}?{sas}",
        kind=kind,
        mime_type=mime_type,
        expires_in_seconds=settings.azure_sas_preview_expire_minutes * 60,
    )


@router.delete("/{file_id}", status_code=204)
def delete_file(
    file_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = db.query(File).filter(
        File.id == file_id,
        File.user_id == user.id,
    ).first()
    if not record:
        raise HTTPException(status_code=404, detail="File not found")

    try:
        blob = get_blob_service().get_blob_client(
            container=record.blob_container,
            blob=record.blob_name,
        )
        blob.delete_blob(delete_snapshots="include")
    except ResourceNotFoundError:
        pass
    except Exception:
        raise HTTPException(status_code=502, detail="Unable to delete blob")

    write_audit(db, AuditAction.FILE_DELETE, request, user_id=user.id, target_file_id=record.id)
    db.delete(record)
    db.commit()
