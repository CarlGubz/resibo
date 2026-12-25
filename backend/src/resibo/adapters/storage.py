"""File storage: Amazon S3 on AWS, a folder on your computer in local mode."""

from functools import lru_cache
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

from resibo.config import get_settings
from resibo.schemas import MAX_UPLOAD_BYTES, UploadTarget

LINK_LIFETIME_SECONDS = 300


class Storage(Protocol):
    def upload_target(self, key: str, content_type: str) -> UploadTarget: ...
    def view_url(self, key: str) -> str: ...
    def delete(self, key: str) -> None: ...


class S3Storage:
    """Signs short-lived links so the browser talks to S3 directly (Azure: SAS URLs)."""

    def __init__(self, bucket: str, region: str):
        import boto3
        from botocore.config import Config

        self.bucket = bucket
        # The regional address avoids a redirect that browsers refuse to follow on uploads.
        self.client = boto3.client(
            "s3",
            region_name=region,
            endpoint_url=f"https://s3.{region}.amazonaws.com",
            config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
        )

    def upload_target(self, key: str, content_type: str) -> UploadTarget:
        signed = self.client.generate_presigned_post(
            self.bucket,
            key,
            Fields={"Content-Type": content_type},
            Conditions=[
                {"Content-Type": content_type},
                ["content-length-range", 1, MAX_UPLOAD_BYTES],
            ],
            ExpiresIn=LINK_LIFETIME_SECONDS,
        )
        return UploadTarget(url=signed["url"], fields=signed["fields"])

    def view_url(self, key: str) -> str:
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=LINK_LIFETIME_SECONDS,
        )

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)


class LocalStorage:
    def __init__(self, folder: Path, api_url: str):
        self.folder = folder.resolve()
        self.api_url = api_url

    def path_for(self, key: str) -> Path:
        path = (self.folder / key).resolve()
        if not path.is_relative_to(self.folder):
            raise ValueError("Key points outside the upload folder")
        return path

    def upload_target(self, key: str, content_type: str) -> UploadTarget:
        return UploadTarget(
            url=f"{self.api_url}/local/uploads", fields={"key": key, "Content-Type": content_type}
        )

    def view_url(self, key: str) -> str:
        return f"{self.api_url}/local/files/{quote(key)}"

    def delete(self, key: str) -> None:
        self.path_for(key).unlink(missing_ok=True)


@lru_cache
def get_storage() -> Storage:
    settings = get_settings()
    if settings.is_local:
        return LocalStorage(settings.local_files_dir, settings.local_api_url)
    return S3Storage(settings.upload_bucket, settings.region)
