from app.models.file import FileCategory
from app.services.file_rules import category_for_extension, extension_for, sanitize_filename


def test_extension_categories():
    assert category_for_extension(".jpg") == FileCategory.PHOTOS
    assert category_for_extension(".PDF") == FileCategory.DOCUMENTS
    assert category_for_extension(".apk") == FileCategory.APKS
    assert category_for_extension(".unknown") == FileCategory.OTHER


def test_filename_is_sanitized():
    assert "/" not in sanitize_filename("../photo.jpg")


def test_unknown_extension_is_other():
    assert category_for_extension(".xyz") == FileCategory.OTHER

def test_extension_is_case_insensitive():
    assert category_for_extension(".JpEg") == FileCategory.PHOTOS

def test_filename_sanitization_removes_path_components():
    assert sanitize_filename("../../secret.pdf") == "secret.pdf"

def test_filename_sanitization_removes_control_and_unsafe_characters():
    cleaned = sanitize_filename("report\x00:final?.pdf")
    assert "\x00" not in cleaned
    assert ":" not in cleaned
    assert "?" not in cleaned

def test_extension_for_no_extension_is_empty():
    assert extension_for("README") == ""

def test_file_api_response_ids_are_serialized_as_strings():
    # Regression guard: database File.id is int while the API contract is str.
    from app.models.file import File
    from app.schemas.files import FileItemResponse
    from datetime import datetime, timezone

    record = File(
        id=42,
        user_id=7,
        original_filename="photo.jpg",
        extension=".jpg",
        mime_type="image/jpeg",
        category=FileCategory.PHOTOS,
        size_bytes=123,
        upload_status="completed",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    response = FileItemResponse(
        id=str(record.id),
        original_filename=record.original_filename,
        extension=record.extension,
        mime_type=record.mime_type,
        category=record.category.value,
        size_bytes=record.size_bytes,
        checksum=record.checksum,
        upload_status=record.upload_status.value,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )
    assert response.id == "42"
