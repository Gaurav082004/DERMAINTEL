import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from config import CNN_MODEL_PATH, FEATURE_SCALER_PATH, MLP_MODEL_PATH
from download_models_from_s3 import download_model_artifacts


class FakeS3Client:
    def __init__(self, artifacts, manifest):
        self.artifacts = artifacts
        self.manifest = manifest
        self.downloaded_keys = []

    def get_object(self, *, Bucket, Key):
        self.asserted_bucket = Bucket
        self.manifest_key = Key
        return {"Body": io.BytesIO(self.manifest)}

    def download_file(self, Bucket, Key, Filename):
        self.asserted_bucket = Bucket
        self.downloaded_keys.append(Key)
        filename = Key.rsplit("/", 1)[-1]
        Path(Filename).write_bytes(self.artifacts[filename])


class ModelArtifactDownloadTests(unittest.TestCase):
    def setUp(self):
        self.required_artifacts = {
            CNN_MODEL_PATH.name: b"cnn-model",
            MLP_MODEL_PATH.name: b"mlp-model",
            FEATURE_SCALER_PATH.name: b"feature-scaler",
        }

    def make_manifest(self, artifacts):
        return json.dumps(
            {
                "artifacts": {
                    filename: hashlib.sha256(content).hexdigest()
                    for filename, content in artifacts.items()
                }
            }
        ).encode("utf-8")

    def test_downloads_and_verifies_required_and_optional_artifacts(self):
        weights_name = MLP_MODEL_PATH.with_suffix(".weights.h5").name
        artifacts = {**self.required_artifacts, weights_name: b"mlp-weights"}
        s3_client = FakeS3Client(artifacts, self.make_manifest(artifacts))

        with tempfile.TemporaryDirectory() as directory:
            artifacts_dir = Path(directory)
            download_model_artifacts(s3_client, "private-models", "release-1", artifacts_dir)

            for filename, content in artifacts.items():
                self.assertEqual((artifacts_dir / filename).read_bytes(), content)

        self.assertEqual(s3_client.manifest_key, "release-1/manifest.json")
        self.assertEqual(
            set(s3_client.downloaded_keys),
            {f"release-1/{filename}" for filename in artifacts},
        )

    def test_checksum_failure_does_not_replace_existing_artifacts(self):
        manifest = self.make_manifest(self.required_artifacts)
        corrupted = dict(self.required_artifacts)
        corrupted[CNN_MODEL_PATH.name] = b"corrupted-model"
        s3_client = FakeS3Client(corrupted, manifest)

        with tempfile.TemporaryDirectory() as directory:
            artifacts_dir = Path(directory)
            existing_model = artifacts_dir / CNN_MODEL_PATH.name
            existing_model.write_bytes(b"previous-verified-model")

            with self.assertRaisesRegex(RuntimeError, "SHA-256 verification failed"):
                download_model_artifacts(s3_client, "private-models", "", artifacts_dir)

            self.assertEqual(existing_model.read_bytes(), b"previous-verified-model")
            self.assertEqual(list(artifacts_dir.iterdir()), [existing_model])

    def test_manifest_must_include_every_required_artifact(self):
        incomplete_manifest = self.make_manifest(
            {CNN_MODEL_PATH.name: self.required_artifacts[CNN_MODEL_PATH.name]}
        )
        s3_client = FakeS3Client({}, incomplete_manifest)

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "missing required file"):
                download_model_artifacts(
                    s3_client, "private-models", "", Path(directory)
                )

            self.assertEqual(s3_client.downloaded_keys, [])


if __name__ == "__main__":
    unittest.main()
