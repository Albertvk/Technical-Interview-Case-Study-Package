"""Audit S3 buckets and enforce the standard lifecycle policy.

For an offline DRY_RUN, pass an ``audit_snapshot`` in the Lambda event:

{
    "audit_snapshot": [
        {
            "name": "sample-large-bucket",
            "size_bytes": 128849018880,
            "has_active_lifecycle": false,
            "tags": [],
            "lifecycle_rules": []
        }
    ]
}
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError


EASTERN = ZoneInfo("America/New_York")
BUCKET_SIZE_THRESHOLD = 100 * 1024**3
METRIC_LOOKBACK = timedelta(days=3)
LIFECYCLE_RULE_ID = "automated-s3-lifecycle-enforcement"
EXEMPT_TAG_KEY = "lifecycle-exempt"


class EasternTimeFormatter(logging.Formatter):
    """Render every log record with an explicit US/Eastern offset."""

    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:
        timestamp = datetime.fromtimestamp(record.created, tz=EASTERN)
        return timestamp.isoformat(timespec="milliseconds")


def _configure_logging() -> logging.Logger:
    logger = logging.getLogger("s3_lifecycle_enforcement")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            EasternTimeFormatter(
                fmt="%(asctime)s %(levelname)s %(message)s",
            )
        )
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


logger = _configure_logging()


def _is_dry_run() -> bool:
    return os.getenv("DRY_RUN", "false").strip().lower() == "true"


def _has_active_lifecycle(s3: Any, bucket_name: str) -> tuple[bool, list[dict[str, Any]]]:
    try:
        response = s3.get_bucket_lifecycle_configuration(Bucket=bucket_name)
        rules = response.get("Rules", [])
        return any(rule.get("Status") == "Enabled" for rule in rules), rules
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") == "NoSuchLifecycleConfiguration":
            return False, []
        raise


def _is_exempt(s3: Any, bucket_name: str) -> bool:
    try:
        tags = s3.get_bucket_tagging(Bucket=bucket_name).get("TagSet", [])
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") == "NoSuchTagSet":
            return False
        raise

    return any(
        tag.get("Key", "").strip().lower() == EXEMPT_TAG_KEY
        and tag.get("Value", "").strip().lower() == "true"
        for tag in tags
    )


def _bucket_size_bytes(cloudwatch: Any, bucket_name: str) -> int | None:
    """Return the latest published all-storage-types daily bucket-size metric."""
    now = datetime.now(timezone.utc)
    response = cloudwatch.get_metric_statistics(
        Namespace="AWS/S3",
        MetricName="BucketSizeBytes",
        Dimensions=[
            {"Name": "BucketName", "Value": bucket_name},
            {"Name": "StorageType", "Value": "AllStorageTypes"},
        ],
        StartTime=now - METRIC_LOOKBACK,
        EndTime=now,
        Period=86_400,
        Statistics=["Average"],
    )
    datapoints = response.get("Datapoints", [])
    if not datapoints:
        return None

    latest = max(datapoints, key=lambda datapoint: datapoint["Timestamp"])
    return int(latest["Average"])


def _lifecycle_configuration(existing_rules: list[dict[str, Any]]) -> dict[str, Any]:
    """Preserve existing disabled rules while adding the managed enabled rule."""
    used_ids = {rule.get("ID") for rule in existing_rules}
    rule_id = LIFECYCLE_RULE_ID
    suffix = 2
    while rule_id in used_ids:
        rule_id = f"{LIFECYCLE_RULE_ID}-{suffix}"
        suffix += 1

    managed_rule = {
        "ID": rule_id,
        "Status": "Enabled",
        "Filter": {"Prefix": ""},
        "Transitions": [
            {"Days": 30, "StorageClass": "STANDARD_IA"},
            {"Days": 180, "StorageClass": "GLACIER"},
        ],
    }
    return {"Rules": [*existing_rules, managed_rule]}


def _audit_snapshot_bucket(bucket: dict[str, Any]) -> None:
    bucket_name = bucket["name"]
    if bucket.get("has_active_lifecycle", False):
        logger.info("Bucket %s already has an active lifecycle policy; skipped.", bucket_name)
        return

    size_bytes = bucket.get("size_bytes")
    if size_bytes is None:
        logger.warning(
            "Bucket %s has no BucketSizeBytes metric in the snapshot; skipped.",
            bucket_name,
        )
        return
    if size_bytes <= BUCKET_SIZE_THRESHOLD:
        logger.info(
            "Bucket %s is below the 100 GiB threshold (%d bytes); skipped.",
            bucket_name,
            size_bytes,
        )
        return

    is_exempt = any(
        tag.get("Key", "").strip().lower() == EXEMPT_TAG_KEY
        and tag.get("Value", "").strip().lower() == "true"
        for tag in bucket.get("tags", [])
    )
    if is_exempt:
        logger.info("Bucket %s: Exempt — No Action Taken.", bucket_name)
        return

    configuration = _lifecycle_configuration(bucket.get("lifecycle_rules", []))
    logger.info(
        "DRY_RUN: would apply lifecycle configuration %s to bucket %s (%d bytes).",
        configuration,
        bucket_name,
        size_bytes,
    )


def _audit_bucket(
    s3: Any,
    cloudwatch: Any,
    bucket_name: str,
) -> None:
    try:
        has_active_lifecycle, existing_rules = _has_active_lifecycle(s3, bucket_name)
        if has_active_lifecycle:
            logger.info("Bucket %s already has an active lifecycle policy; skipped.", bucket_name)
            return

        size_bytes = _bucket_size_bytes(cloudwatch, bucket_name)
        if size_bytes is None:
            logger.warning(
                "Bucket %s has no BucketSizeBytes metric in the lookback window; skipped.",
                bucket_name,
            )
            return
        if size_bytes <= BUCKET_SIZE_THRESHOLD:
            logger.info(
                "Bucket %s is below the 100 GiB threshold (%d bytes); skipped.",
                bucket_name,
                size_bytes,
            )
            return

        if _is_exempt(s3, bucket_name):
            logger.info("Bucket %s: Exempt — No Action Taken.", bucket_name)
            return

        configuration = _lifecycle_configuration(existing_rules)
        s3.put_bucket_lifecycle_configuration(
            Bucket=bucket_name,
            LifecycleConfiguration=configuration,
        )
        logger.info(
            "Applied lifecycle policy to bucket %s (%d bytes).",
            bucket_name,
            size_bytes,
        )
    except ClientError:
        logger.exception("AWS API error while auditing bucket %s; continuing.", bucket_name)


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Lambda entry point; discover every bucket using the S3 paginator."""
    del context
    dry_run = _is_dry_run()
    if dry_run:
        snapshot = event.get("audit_snapshot", [])
        if not isinstance(snapshot, list):
            raise ValueError("event.audit_snapshot must be a list when DRY_RUN is true")
        if not snapshot:
            logger.warning(
                "DRY_RUN=true and no audit_snapshot was supplied; no AWS API calls were made "
                "and no buckets were assessed."
            )
        for bucket in snapshot:
            _audit_snapshot_bucket(bucket)
        logger.info(
            "Completed offline DRY_RUN; assessed %d snapshot buckets.",
            len(snapshot),
        )
        return {
            "statusCode": 200,
            "buckets_inspected": len(snapshot),
            "dry_run": True,
            "mode": "offline_snapshot",
        }

    aws_config = Config(
        connect_timeout=5,
        read_timeout=20,
        retries={"mode": "standard", "max_attempts": 8},
    )
    s3 = boto3.client("s3", config=aws_config)
    cloudwatch = boto3.client("cloudwatch", config=aws_config)
    logger.info("Starting S3 lifecycle audit (DRY_RUN=%s).", dry_run)

    bucket_count = 0
    paginator = s3.get_paginator("list_buckets")
    for page in paginator.paginate():
        for bucket in page.get("Buckets", []):
            bucket_name = bucket["Name"]
            bucket_count += 1
            _audit_bucket(s3, cloudwatch, bucket_name)

    logger.info("Completed S3 lifecycle audit; inspected %d buckets.", bucket_count)
    return {"statusCode": 200, "buckets_inspected": bucket_count, "dry_run": False}
