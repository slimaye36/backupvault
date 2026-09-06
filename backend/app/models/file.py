import enum
from datetime import datetime, timezone
from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base

class FileCategory(str, enum.Enum):
    PHOTOS = "photos"
    VIDEOS = "videos"
    DOCUMENTS = "documents"
    ARCHIVES = "archives"
    APKS = "apks"
    AUDIO = "audio"
    OTHER = "other"

class UploadStatus(str, enum.Enum):
    PENDING = "pending"
    UPLOADING = "uploading"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class File(Base):
    __tablename__ = "files"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    original_filename: Mapped[str] = mapped_column(String(1024))
    extension: Mapped[str] = mapped_column(String(32), index=True)
    mime_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
    category: Mapped[FileCategory] = mapped_column(
        Enum(FileCategory, values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        index=True,
    )
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    blob_name: Mapped[str | None] = mapped_column(String(2048), nullable=True, unique=True)
    blob_container: Mapped[str | None] = mapped_column(String(255), nullable=True)
    checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    upload_status: Mapped[UploadStatus] = mapped_column(
        Enum(UploadStatus, values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        default=UploadStatus.PENDING,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
