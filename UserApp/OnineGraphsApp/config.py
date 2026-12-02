import os

STEPS = [1, 2, 3, 4]

APP_LOGIN = os.getenv("APP_LOGIN", "user")
APP_PASSWORD = os.getenv("APP_PASSWORD", "change-me")

# Read-only data source
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "example-bucket")
S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "https://example-s3.local")
S3_ACCESS_KEY_ID = os.getenv("S3_ACCESS_KEY_ID", "")
S3_SECRET_ACCESS_KEY = os.getenv("S3_SECRET_ACCESS_KEY", "")

# Allowed prefixes inside the bucket (read-restricted scope)
STEP_PREFIXES: dict[int, list[str]] = {
    1: ["Step1", "Step1_And_Sound", "CC3", "CC4"],
    2: ["Step2", "Step2_And_Sound"],
    3: ["Step3", "Step3_And_Sound"],
    4: ["Step4", "Step4_And_Sound"],
}

# Test subjects hidden from charts
EXCLUDED_RATS: frozenset[str] = frozenset({
    "000",
    "2025-12-22-01",
    "2026-02-02-01",
    "RAT_9090",
    "TEST",
    "TEST-01",
    "TEST1",
    "TEST2",
    "TEST26",
    "TEST37",
    "TESTTEST",
})

# Sessions shorter than this threshold (minutes) are hidden in tables/charts
MIN_SESSION_DURATION_MIN = 9.0
