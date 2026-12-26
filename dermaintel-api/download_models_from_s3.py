"""Download and verify the model artifacts required by the Flask service."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Protocol

from config import ARTIFACTS_DIR, CNN_MODEL_PATH, FEATURE_SCALER_PATH, MLP_MODEL_PATH

logger = logging.getLogger(__name__)

_REQUIRED_ARTIFACTS = (
    CNN_MODEL_PATH.name,
    MLP_MODEL_PATH.name,
    FEATURE_SCALER_PATH.name,
)
_OPTIONAL_ARTIFACTS = (MLP_MODEL_PATH.with_suffix(".weights.h5").name,)
_MAX_MANIFEST_BYTES = 64 * 1024
_SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")


class S3Client(Protocol):
    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]: ...

    def download_file(self, Bucket: str, Key: str, Filename: str) -> None: ...


def _s3_key(prefix: str, filename: str) -> str:
    normalized_prefix = prefix.strip("/")
    return f"{normalized_prefix}/{filename}" if normalized_prefix else filename


def _read_manifest(s3_client: S3Client, bucket: str, manifest_key: str) -> dict[str, str]:
    response = s3_client.get_object(Bucket=bucket, Key=manifest_key)
    body = response.get("Body")
    if body is None:
        raise RuntimeError(f"S3 returned no body for artifact manifest {manifest_key!r}.")

    try:
        manifest_bytes = body.read(_MAX_MANIFEST_BYTES + 1)
    finally:
        body.close()

    if len(manifest_bytes) > _MAX_MANIFEST_BYTES:
        raise RuntimeError("The S3 artifact manifest exceeds the 64 KiB size limit.")

    try:
        manifest = json.loads(manifest_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("The S3 artifact manifest is not valid JSON.") from exc

    if not isinstance(manifest, dict) or not isinstance(manifest.get("artifacts"), dict):
        raise RuntimeError("The S3 artifact manifest must contain an 'artifacts' object.")

    hashes = manifest["artifacts"]
    allowed_artifacts = set(_REQUIRED_ARTIFACTS) | set(_OPTIONAL_ARTIFACTS)
    unknown_artifacts = set(hashes) - allowed_artifacts
    if unknown_artifacts:
        raise RuntimeError(
            "The S3 artifact manifest contains unsupported file(s): "
            + ", ".join(sorted(str(name) for name in unknown_artifacts))
        )

    missing_artifacts = set(_REQUIRED_ARTIFACTS) - set(hashes)
    if missing_artifacts:
        raise RuntimeError(
            "The S3 artifact manifest is missing required file(s): "
            + ", ".join(sorted(missing_artifacts))
        )

    validated_hashes: dict[str, str] = {}
    for filename, digest in hashes.items():
        if not isinstance(filename, str) or not isinstance(digest, str):
            raise RuntimeError("Artifact manifest filenames and SHA-256 values must be strings.")
        if _SHA256_PATTERN.fullmatch(digest) is None:
            raise RuntimeError(f"Invalid SHA-256 value for artifact {filename!r}.")
        validated_hashes[filename] = digest.lower()

    return validated_hashes


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as artifact_file:
        for chunk in iter(lambda: artifact_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_model_artifacts(
    s3_client: S3Client,
    bucket: str,
    prefix: str,
    artifacts_dir: Path = ARTIFACTS_DIR,
) -> None:
    if not artifacts_dir.is_dir():
        raise RuntimeError(
            f"Artifact directory does not exist or is not a directory: {artifacts_dir}"
        )

    manifest_key = _s3_key(prefix, "manifest.json")
    logger.info("Reading model artifact manifest from s3://%s/%s", bucket, manifest_key)
    expected_hashes = _read_manifest(s3_client, bucket, manifest_key)

    with tempfile.TemporaryDirectory(prefix=".s3-download-", dir=artifacts_dir) as staging_root:
        staging_dir = Path(staging_root)

        for filename, expected_hash in expected_hashes.items():
            object_key = _s3_key(prefix, filename)
            staged_file = staging_dir / filename
            logger.info("Downloading model artifact %s", filename)
            s3_client.download_file(bucket, object_key, str(staged_file))

            if not staged_file.is_file() or staged_file.stat().st_size == 0:
                raise RuntimeError(f"S3 download produced an empty artifact: {filename}")

            actual_hash = _sha256_file(staged_file)
            if actual_hash != expected_hash:
                raise RuntimeError(
                    f"SHA-256 verification failed for {filename}: "
                    f"expected {expected_hash}, got {actual_hash}."
                )

            staged_file.chmod(0o644)

        for filename in expected_hashes:
            os.replace(staging_dir / filename, artifacts_dir / filename)

        for filename in _OPTIONAL_ARTIFACTS:
            if filename not in expected_hashes:
                try:
                    (artifacts_dir / filename).unlink()
                except FileNotFoundError:
                    pass

    logger.info(
        "Downloaded and verified model artifacts: %s",
        ", ".join(expected_hashes),
    )


def main() -> None:
    bucket = os.environ.get("MODEL_ARTIFACTS_S3_BUCKET", "").strip()
    if not bucket:
        raise RuntimeError("MODEL_ARTIFACTS_S3_BUCKET environment variable is required.")

    prefix = os.environ.get("MODEL_ARTIFACTS_S3_PREFIX", "")

    try:
        import boto3
    except ImportError as exc:
        raise RuntimeError(
            "boto3 is required to download model artifacts from S3."
        ) from exc

    s3_client = boto3.client("s3")
    download_model_artifacts(s3_client, bucket, prefix)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    main()
