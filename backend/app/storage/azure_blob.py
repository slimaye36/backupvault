from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from azure.storage.blob import (
    BlobSasPermissions,
    generate_blob_sas,
)


class AzureBlobStorage:
    def __init__(self, account_name: str, account_key: str, container: str):
        self.account_name = account_name
        self.account_key = account_key
        self.container = container

    def blob_url(self, blob_name: str) -> str:
        return (
            f"https://{self.account_name}.blob.core.windows.net/"
            f"{self.container}/{quote(blob_name, safe='/')}"
        )

    def upload_sas(self, blob_name: str, expiry_minutes: int = 15) -> str:
        now = datetime.now(timezone.utc)
        sas = generate_blob_sas(
            account_name=self.account_name,
            container_name=self.container,
            blob_name=blob_name,
            account_key=self.account_key,
            permission=BlobSasPermissions(create=True, write=True),
            start=now - timedelta(minutes=1),
            expiry=now + timedelta(minutes=expiry_minutes),
        )
        return sas

    def download_sas(self, blob_name: str, expiry_minutes: int = 10, original_filename: str | None = None) -> str:
        now = datetime.now(timezone.utc)
        sas = generate_blob_sas(
            account_name=self.account_name,
            container_name=self.container,
            blob_name=blob_name,
            account_key=self.account_key,
            permission=BlobSasPermissions(read=True),
            content_disposition=(f'attachment; filename="{original_filename.replace(chr(34), chr(39)).replace(chr(13), "").replace(chr(10), "")}"' if original_filename else None),
            start=now - timedelta(minutes=1),
            expiry=now + timedelta(minutes=expiry_minutes),
        )
        return sas

    def preview_sas(self, blob_name: str, expiry_minutes: int, content_type: str) -> str:
        """Read-only SAS for in-browser preview. Unlike download_sas, this
        forces an 'inline' disposition and overrides the response
        Content-Type so <img>/<video>/<audio>/<iframe> tags render the file
        instead of the browser downloading it (uploads are stored as
        application/octet-stream, which browsers otherwise refuse to render)."""
        now = datetime.now(timezone.utc)
        sas = generate_blob_sas(
            account_name=self.account_name,
            container_name=self.container,
            blob_name=blob_name,
            account_key=self.account_key,
            permission=BlobSasPermissions(read=True),
            content_disposition="inline",
            content_type=content_type,
            start=now - timedelta(minutes=1),
            expiry=now + timedelta(minutes=expiry_minutes),
        )
        return sas
