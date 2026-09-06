from pathlib import Path
import re

from app.models.file import FileCategory

CATEGORY_EXTENSIONS: dict[FileCategory, set[str]] = {
    FileCategory.PHOTOS: {
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif"
    },
    FileCategory.VIDEOS: {
        ".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".3gp", ".wmv"
    },
    FileCategory.DOCUMENTS: {
        ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv",
        ".rtf", ".odt", ".ods", ".odp"
    },
    FileCategory.ARCHIVES: {
        ".zip", ".7z", ".rar", ".tar", ".gz", ".bz2", ".xz", ".tgz"
    },
    FileCategory.APKS: {".apk", ".aab"},
    FileCategory.AUDIO: {
        ".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg", ".opus", ".wma"
    },
}


def sanitize_filename(filename: str) -> str:
    name = Path(filename).name.strip()
    name = re.sub(r"[\x00-\x1f\x7f]", "", name)
    name = re.sub(r"[^A-Za-z0-9._()\- ]", "_", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name[:180] or "unnamed-file"


def extension_for(filename: str) -> str:
    return Path(filename).suffix.lower()


def category_for_extension(extension: str) -> FileCategory:
    ext = extension.lower()
    for category, extensions in CATEGORY_EXTENSIONS.items():
        if ext in extensions:
            return category
    return FileCategory.OTHER


# Extensions the frontend can render inline (image tag, video/audio player,
# PDF viewer, or plain text) without the user having to download the file
# first. Anything not listed here has no in-browser preview.
PREVIEW_KIND_BY_EXTENSION: dict[str, str] = {
    ".jpg": "image", ".jpeg": "image", ".png": "image", ".gif": "image",
    ".webp": "image", ".bmp": "image",
    ".mp4": "video", ".webm": "video", ".mov": "video", ".m4v": "video",
    ".mp3": "audio", ".wav": "audio", ".ogg": "audio", ".m4a": "audio", ".flac": "audio",
    ".pdf": "pdf",
    ".txt": "text", ".csv": "text", ".log": "text", ".json": "text", ".md": "text",
}

# Azure stores every upload as application/octet-stream (the browser upload
# never sets a Content-Type header), so previews override the response
# Content-Type via the SAS token rather than relying on the blob's own
# content-type property.
MIME_TYPE_BY_EXTENSION: dict[str, str] = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif",
    ".webp": "image/webp", ".bmp": "image/bmp",
    ".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime", ".m4v": "video/mp4",
    ".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg", ".m4a": "audio/mp4", ".flac": "audio/flac",
    ".pdf": "application/pdf",
    ".txt": "text/plain", ".csv": "text/csv", ".log": "text/plain",
    ".json": "application/json", ".md": "text/markdown",
}


def preview_kind_for_extension(extension: str) -> str | None:
    """Returns 'image' | 'video' | 'audio' | 'pdf' | 'text', or None if the
    file type has no supported in-browser preview."""
    return PREVIEW_KIND_BY_EXTENSION.get(extension.lower())


def mime_type_for_extension(extension: str) -> str:
    return MIME_TYPE_BY_EXTENSION.get(extension.lower(), "application/octet-stream")
