#!/usr/bin/env python3
"""
Migration already existing results from ./results v S3/SS3.

As rabotaet:
- Skip all .json-filey v ./results (including podpapki s ratmi).
- For each file formiruet key v bakete:
    <rat_folder_name>/<file_name>
  Naprimer:
    results/KK3/Grishchenko_ratKK3_20260304_143753.json
      -> key: KK3/Grishchenko_ratKK3_20260304_143753.json

Parametry beret from variables environment (te also, that ispolzuet application):
- S3_ENABLED=true (if not true — skript simply says i exits)
- S3_ENDPOINT_URL
- S3_BUCKET_NAME
- S3_ACCESS_KEY_ID
- S3_SECRET_ACCESS_KEY
- S3_KEY_PREFIX (optional, by default: Step1)

Zapusk on host:
  cd services/state_server_videotracking_Pedali_and_Rat
  export S3_ENABLED=true
  export S3_ENDPOINT_URL=...
  export S3_BUCKET_NAME=...
  export S3_ACCESS_KEY_ID=...
  export S3_SECRET_ACCESS_KEY=...
  export S3_KEY_PREFIX=Step1
  python3 migrate_results_to_s3.py
"""

import os
import sys
import boto3


def get_s3_client():
    enabled = os.getenv("S3_ENABLED", "false").lower() == "true"
    if not enabled:
        print("S3_ENABLED != true — migration not started (enable S3_ENABLED=true).")
        return None

    endpoint = os.getenv("S3_ENDPOINT_URL", "")
    bucket = os.getenv("S3_BUCKET_NAME", "")
    access_key = os.getenv("S3_ACCESS_KEY_ID", "")
    secret_key = os.getenv("S3_SECRET_ACCESS_KEY", "")

    if not (endpoint and bucket and access_key and secret_key):
        print("Not set odna or neskolko variables: S3_ENDPOINT_URL, S3_BUCKET_NAME, S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY.")
        return None

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
    )
    return client


def main() -> None:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    results_root = os.path.join(script_dir, "results")

    if not os.path.isdir(results_root):
        print(f"Folder results not naydena: {results_root}")
        sys.exit(1)

    s3 = get_s3_client()
    if s3 is None:
        sys.exit(1)

    bucket = os.environ["S3_BUCKET_NAME"]
    key_prefix = os.getenv("S3_KEY_PREFIX", "Step1").strip().strip("/")

    uploaded = 0
    skipped = 0

    for root, dirs, files in os.walk(results_root):
        for fname in files:
            if not fname.endswith(".json"):
                continue
            full_path = os.path.join(root, fname)

            # relative path ot root results
            rel_path = os.path.relpath(full_path, results_root)

            # wait strukturu <rat_id>/<filename>, no if file located directly v results
            # (without podpapki rat), kladem ego as present.
            parts = rel_path.split(os.sep)
            if len(parts) >= 2:
                rat_id = parts[0]
                key = "/".join(part for part in [key_prefix, rat_id, fname] if part)
            else:
                key = "/".join(part for part in [key_prefix, fname] if part)

            try:
                print(f"[UPLOAD] {full_path} -> s3://{bucket}/{key}")
                s3.upload_file(full_path, bucket, key)
                uploaded += 1
            except Exception as e:
                print(f"[ERROR] Not managed upload {full_path}: {e}")
                skipped += 1

    print(f"Done. Uploaded: {uploaded}, s error: {skipped}")


if __name__ == "__main__":
    main()

