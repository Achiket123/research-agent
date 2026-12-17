import os
import logging
from typing import Optional, Union

import config

logger = logging.getLogger(__name__)

_s3_client = None

def _get_s3_client():
    global _s3_client
    if _s3_client is not None:
        return _s3_client
    try:
        import boto3
        from botocore.config import Config
        
        _s3_client = boto3.client(
            "s3",
            endpoint_url=config.S3_ENDPOINT_URL,
            aws_access_key_id=config.S3_ACCESS_KEY,
            aws_secret_access_key=config.S3_SECRET_KEY,
            region_name=config.S3_REGION,
            config=Config(signature_version="s3v4"),
        )
        return _s3_client
    except Exception as err:
        logger.warning(f"S3 client initialization warning (will fallback to local disk): {err}")
        return None


def ensure_bucket():
    s3 = _get_s3_client()
    if not s3:
        os.makedirs("output", exist_ok=True)
        return
    try:
        s3.head_bucket(Bucket=config.S3_BUCKET_NAME)
    except Exception:
        try:
            s3.create_bucket(Bucket=config.S3_BUCKET_NAME)
            logger.info(f"Created S3 bucket: {config.S3_BUCKET_NAME}")
        except Exception as err:
            logger.warning(f"Could not create bucket {config.S3_BUCKET_NAME}: {err}")


def save_pdf_report(user_id: Union[int, str], run_id: Union[int, str], local_pdf_path: str) -> str:
    """
    Uploads a generated PDF report to object storage under key: users/{user_id}/runs/{run_id}/report.pdf
    Returns the key or storage reference path.
    """
    user_str = str(user_id or "default")
    run_str = str(run_id)
    key = f"users/{user_str}/runs/{run_str}/report.pdf"

    s3 = _get_s3_client()
    if s3 and os.path.exists(local_pdf_path):
        try:
            ensure_bucket()
            with open(local_pdf_path, "rb") as f:
                s3.put_object(
                    Bucket=config.S3_BUCKET_NAME,
                    Key=key,
                    Body=f.read(),
                    ContentType="application/pdf",
                )
            logger.info(f"Successfully uploaded PDF to S3: {key}")
            return key
        except Exception as err:
            logger.error(f"Failed uploading PDF to S3 key {key}: {err}. Returning local path.")

    return local_pdf_path


def get_pdf_bytes(pdf_ref: str) -> Optional[bytes]:
    """Retrieves PDF bytes either from S3 using key, or reading local file path fallback."""
    if not pdf_ref:
        return None

    s3 = _get_s3_client()
    if s3 and pdf_ref.startswith("users/"):
        try:
            response = s3.get_object(Bucket=config.S3_BUCKET_NAME, Key=pdf_ref)
            return response["Body"].read()
        except Exception as err:
            logger.error(f"Error fetching PDF from S3 key {pdf_ref}: {err}")
            return None

    if os.path.exists(pdf_ref):
        with open(pdf_ref, "rb") as f:
            return f.read()

    return None


def generate_download_url(pdf_ref: str, expires_in: int = 3600) -> Optional[str]:
    """Generates a presigned S3 download URL or backend endpoint path."""
    if not pdf_ref:
        return None

    s3 = _get_s3_client()
    if s3 and pdf_ref.startswith("users/"):
        try:
            url = s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": config.S3_BUCKET_NAME, "Key": pdf_ref},
                ExpiresIn=expires_in,
            )
            return url
        except Exception as err:
            logger.error(f"Error generating presigned URL for {pdf_ref}: {err}")
            return None

    return None
