"""AWS S3 / MinIO integration for VidSafe.

Handles video, frame, and evidence file storage with presigned URL
generation for secure client-side access.
"""

from __future__ import annotations

from functools import lru_cache
from typing import IO, Any

import boto3
import structlog
from botocore.exceptions import ClientError

from app.core.config import get_settings

logger = structlog.get_logger(__name__)


@lru_cache(maxsize=1)
def get_s3() -> Any:
    """Return a cached boto3 S3 client.

    Supports optional ``s3_endpoint_url`` for local MinIO development.
    """
    settings = get_settings()

    extra_kwargs: dict[str, str] = {}
    if settings.s3_endpoint_url:
        extra_kwargs["endpoint_url"] = settings.s3_endpoint_url

    client = boto3.client(
        "s3",
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
        region_name=settings.aws_region,
        **extra_kwargs,
    )
    logger.info(
        "s3_client_initialized",
        region=settings.aws_region,
        endpoint=settings.s3_endpoint_url or "aws-default",
    )
    return client


def upload_file(
    bucket: str,
    key: str,
    file_obj: IO[bytes],
    content_type: str | None = None,
) -> str:
    """Upload a file-like object and return its S3 URI.

    Parameters
    ----------
    bucket:
        Target S3 bucket name.
    key:
        Object key (path) within the bucket.
    file_obj:
        A file-like object opened in binary mode.
    content_type:
        Optional MIME type (e.g. ``video/mp4``).
    """
    s3 = get_s3()
    extra: dict[str, str] = {}
    if content_type:
        extra["ContentType"] = content_type

    try:
        s3.upload_fileobj(file_obj, bucket, key, ExtraArgs=extra or None)
        url = f"s3://{bucket}/{key}"
        logger.info("s3_upload_file", bucket=bucket, key=key)
        return url
    except ClientError:
        logger.exception("s3_upload_file_failed", bucket=bucket, key=key)
        raise


def upload_bytes(
    bucket: str,
    key: str,
    data: bytes,
    content_type: str,
) -> str:
    """Upload raw bytes and return the S3 URI."""
    s3 = get_s3()
    try:
        s3.put_object(
            Bucket=bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
        url = f"s3://{bucket}/{key}"
        logger.info("s3_upload_bytes", bucket=bucket, key=key, size=len(data))
        return url
    except ClientError:
        logger.exception("s3_upload_bytes_failed", bucket=bucket, key=key)
        raise


def download_file(bucket: str, key: str) -> bytes:
    """Download an object and return its contents as bytes."""
    s3 = get_s3()
    try:
        response = s3.get_object(Bucket=bucket, Key=key)
        data = response["Body"].read()
        logger.info("s3_download_file", bucket=bucket, key=key, size=len(data))
        return data
    except ClientError:
        logger.exception("s3_download_file_failed", bucket=bucket, key=key)
        raise


def generate_presigned_url(
    bucket: str,
    key: str,
    expiration: int = 3600,
) -> str:
    """Generate a presigned GET URL valid for *expiration* seconds."""
    s3 = get_s3()
    try:
        url: str = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expiration,
        )
        logger.debug("s3_presigned_url", bucket=bucket, key=key, ttl=expiration)
        return url
    except ClientError:
        logger.exception("s3_presigned_url_failed", bucket=bucket, key=key)
        raise


def delete_file(bucket: str, key: str) -> None:
    """Delete an object from S3."""
    s3 = get_s3()
    try:
        s3.delete_object(Bucket=bucket, Key=key)
        logger.info("s3_delete_file", bucket=bucket, key=key)
    except ClientError:
        logger.exception("s3_delete_file_failed", bucket=bucket, key=key)
        raise


def file_exists(bucket: str, key: str) -> bool:
    """Return ``True`` if the object exists in S3."""
    s3 = get_s3()
    try:
        s3.head_object(Bucket=bucket, Key=key)
        return True
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "404":
            return False
        logger.exception("s3_file_exists_failed", bucket=bucket, key=key)
        raise
