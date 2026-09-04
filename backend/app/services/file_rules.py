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
