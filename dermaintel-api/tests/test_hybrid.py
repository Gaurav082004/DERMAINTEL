import threading
import time
import unittest
from unittest.mock import patch

from src import hybrid


class HybridFallbackTests(unittest.TestCase):
    def setUp(self):
        self.cnn_prediction = {
            "predicted_label": "Acne",
            "confidence": 0.82,
        }

    def call_predict(self):
        return hybrid.predict(b"test-image", self.cnn_prediction, "image/png")

    def test_gemini_success_preserves_agreement_and_disagreement_logic(self):
        with (
            patch.object(hybrid, "_AI_WORKER_SLOTS", threading.BoundedSemaphore(2)),
            patch.object(
                hybrid,
                "_call_ai_provider",
                side_effect=[
                    '{"condition":"Acne"}',
                    '{"condition":"Eczema"}',
                ],
            ),
        ):
            agreed = self.call_predict()
            disagreed = self.call_predict()

        self.assertEqual(agreed, {"condition": "Acne", "confidence": 0.82})
        self.assertEqual(disagreed, {"condition": "Eczema", "confidence": 0.5})

    def test_http_503_and_network_errors_fall_back_to_cnn(self):
        for error in (RuntimeError("Gemini HTTP 503"), OSError("network unavailable")):
            with self.subTest(error=type(error).__name__):
                with (
                    patch.object(
                        hybrid,
                        "_AI_WORKER_SLOTS",
                        threading.BoundedSemaphore(2),
                    ),
                    patch.object(
                        hybrid, "_AI_OVERALL_TIMEOUT_SECONDS", 0.5
                    ),
                    patch.object(
                        hybrid, "_call_ai_provider", side_effect=error
                    ),
                ):
                    result = self.call_predict()

                self.assertEqual(
                    result, {"condition": "Acne", "confidence": 0.82}
                )

    def test_invalid_gemini_response_falls_back_to_cnn(self):
        with (
            patch.object(hybrid, "_AI_WORKER_SLOTS", threading.BoundedSemaphore(2)),
            patch.object(hybrid, "_AI_OVERALL_TIMEOUT_SECONDS", 0.5),
            patch.object(hybrid, "_call_ai_provider", return_value="not json"),
        ):
            result = self.call_predict()

        self.assertEqual(result, {"condition": "Acne", "confidence": 0.82})

    def test_deadline_returns_cnn_without_waiting_for_late_gemini(self):
        started = threading.Event()
        release_worker = threading.Event()
        worker_finished = threading.Event()

        def slow_provider(*_):
            started.set()
            try:
                release_worker.wait()
                return '{"condition":"Eczema"}'
            finally:
                worker_finished.set()

        try:
            with (
                patch.object(
                    hybrid, "_AI_WORKER_SLOTS", threading.BoundedSemaphore(1)
                ),
                patch.object(hybrid, "_AI_OVERALL_TIMEOUT_SECONDS", 0.03),
                patch.object(hybrid, "_call_ai_provider", side_effect=slow_provider),
            ):
                start = time.monotonic()
                result = self.call_predict()
                elapsed = time.monotonic() - start
                self.assertTrue(started.is_set())
                self.assertLess(elapsed, 0.3)
                self.assertEqual(
                    result, {"condition": "Acne", "confidence": 0.82}
                )
        finally:
            release_worker.set()
            self.assertTrue(worker_finished.wait(1))

    def test_full_worker_capacity_skips_gemini_without_spawning_more_workers(self):
        release_workers = threading.Event()
        workers_finished = threading.Event()
        lock = threading.Lock()
        calls = 0
        finished = 0

        def blocked_provider(*_):
            nonlocal calls, finished
            with lock:
                calls += 1
            try:
                release_workers.wait()
                return '{"condition":"Eczema"}'
            finally:
                with lock:
                    finished += 1
                    if finished == 2:
                        workers_finished.set()

        try:
            with (
                patch.object(
                    hybrid, "_AI_WORKER_SLOTS", threading.BoundedSemaphore(2)
                ),
                patch.object(hybrid, "_AI_OVERALL_TIMEOUT_SECONDS", 0.2),
                patch.object(
                    hybrid, "_call_ai_provider", side_effect=blocked_provider
                ),
            ):
                self.assertEqual(
                    self.call_predict(),
                    {"condition": "Acne", "confidence": 0.82},
                )
                self.assertEqual(
                    self.call_predict(),
                    {"condition": "Acne", "confidence": 0.82},
                )
                start = time.monotonic()
                third_result = self.call_predict()
                third_elapsed = time.monotonic() - start

                self.assertEqual(
                    third_result, {"condition": "Acne", "confidence": 0.82}
                )
                self.assertLess(third_elapsed, 0.1)
                self.assertEqual(calls, 2)
        finally:
            release_workers.set()
            self.assertTrue(workers_finished.wait(1))


if __name__ == "__main__":
    unittest.main()
