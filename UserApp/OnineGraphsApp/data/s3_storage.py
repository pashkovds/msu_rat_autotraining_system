"""Read-only access to S3-compatible storage with allowed prefixes."""

from __future__ import annotations

import json
from functools import lru_cache

import boto3
from botocore.client import BaseClient

from config import (
    S3_ACCESS_KEY_ID,
    S3_BUCKET_NAME,
    S3_ENDPOINT_URL,
    S3_SECRET_ACCESS_KEY,
    STEP_PREFIXES,
)


class S3ConfigError(RuntimeError):
    pass


def s3_configured() -> bool:
    return bool(S3_ENDPOINT_URL and S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY)


@lru_cache(maxsize=1)
def get_s3_client() -> BaseClient:
    if not s3_configured():
        raise S3ConfigError(
            "Missing S3_ENDPOINT_URL, S3_ACCESS_KEY_ID, or S3_SECRET_ACCESS_KEY"
        )
    return boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT_URL,
        aws_access_key_id=S3_ACCESS_KEY_ID,
        aws_secret_access_key=S3_SECRET_ACCESS_KEY,
    )


def allowed_prefixes(step: int) -> list[str]:
    return STEP_PREFIXES.get(step, [])


def _is_allowed_key(key: str, step: int) -> bool:
    for prefix in allowed_prefixes(step):
        if key == prefix or key.startswith(f"{prefix}/"):
            return True
    return False


def _rat_from_key(prefix: str, key: str) -> str:
    """CC3/file.json -> CC3; Step1/KK3/file.json -> KK3."""
    if prefix in ("CC3", "CC4"):
        return prefix
    parts = key.split("/")
    if len(parts) >= 2:
        return parts[1]
    return prefix


def list_json_index(step: int) -> list[dict]:
    """Build read-only JSON index for the selected step and allowed prefixes."""
    if not allowed_prefixes(step):
        return []

    client = get_s3_client()
    index: list[dict] = []

    for prefix in allowed_prefixes(step):
        paginator = client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=S3_BUCKET_NAME, Prefix=f"{prefix}/"):
            for obj in page.get("Contents", []):
                key = obj["Key"]
                if not key.endswith(".json"):
                    continue
                if not _is_allowed_key(key, step):
                    continue
                rat = _rat_from_key(prefix, key)
                index.append(
                    {
                        "s3_key": key,
                        "source_prefix": prefix,
                        "rat": rat,
                        "file": key.rsplit("/", 1)[-1],
                    }
                )

    return index


def load_json(key: str, step: int) -> dict:
    if not _is_allowed_key(key, step):
        raise PermissionError(f"Key is outside allowed step prefixes: {key}")

    client = get_s3_client()
    response = client.get_object(Bucket=S3_BUCKET_NAME, Key=key)
    return json.loads(response["Body"].read().decode("utf-8"))
