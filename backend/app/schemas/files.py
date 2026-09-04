from datetime import datetime

from pydantic import BaseModel, Field


class UploadAuthorizationRequest(BaseModel):
    original_filename: str = Field(min_length=1, max_length=255)
    size_bytes: int = Field(gt=0)
    mime_type: str | None = Field(default=None, max_length=255)


class UploadAuthorizationResponse(BaseModel):
    file_id: str
    blob_name: str
    upload_url: str
    expires_in_seconds: int


class UploadCompleteResponse(BaseModel):
    file_id: str
    status: str


class FileItemResponse(BaseModel):
    id: str
    original_filename: str
    extension: str
    mime_type: str | None
    category: str
    size_bytes: int
    checksum: str | None
    upload_status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FileListResponse(BaseModel):
    items: list[FileItemResponse]
    total: int


class FileDownloadResponse(BaseModel):
    file_id: str
    download_url: str
    expires_in_seconds: int
