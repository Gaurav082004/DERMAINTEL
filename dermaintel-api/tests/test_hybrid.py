import base64
import io
import json
import os
import threading
import time
import unittest
import urllib.error
from unittest.mock import patch

from src import hybrid


class HybridProviderTests(unittest.TestCase):
    def setUp(self):
        self.cnn_prediction = {"predicted_label": "Acne", "confidence": 0.82}

    def call_predict(self):
        return hybrid.predict(b"test-image", self.cnn_prediction, "image/png")

    def test_groq_builds_a_vision_request_for_the_configured_model(self):
        response_body = json.dumps(
            {
                "choices": [
                    {"message": {"content": '{"condition":"Healthy"}'}}
                ]
            }
        ).encode("utf-8")
        fake_response = io.BytesIO(response_body)

        with (
            patch.dict(
                os.environ,
                {
                    "GROQ_API_KEY": "test-key-not-a-credential",
                    "GROQ_MODEL": "qwen/qwen3.8-27b",
                },
            ),
            patch.object(
                hybrid.urllib.request, "urlopen", return_value=fake_response
            ) as urlopen,
        ):
            result = hybrid._call_groq_provider(b"test-image", "image/jpg")

        request = urlopen.call_args.args[0]
        request_body = json.loads(request.data.decode("utf-8"))
        image_url = request_body["messages"][0]["content"][1]["image_url"]["url"]
        self.assertEqual(result, '{"condition":"Healthy"}')
        self.assertEqual(request.full_url, hybrid._GROQ_CHAT_COMPLETIONS_URL)
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 60)
        self.assertEqual(request_body["model"], "qwen/qwen3.8-27b")
        self.assertEqual(request_body["response_format"], {"type": "json_object"})
        self.assertTrue(
            image_url.startswith(
                "data:image/jpeg;base64,"
                + base64.b64encode(b"test-image").decode("ascii")
            )
        )

        groq_api_key = "test-groq-secret"
        http_error = urllib.error.HTTPError(
            hybrid._GROQ_CHAT_COMPLETIONS_URL,
            403,
            "Forbidden",
            None,
            io.BytesIO(
                json.dumps(
                    {
                        "error": {
                            "message": f"Access denied for {groq_api_key}",
                            "code": "forbidden",
                            "authorization": f"Bearer {groq_api_key}",
                        }
                    }
                ).encode("utf-8")
            ),
        )
        with (
            patch.dict(
                os.environ,
                {
                    "GROQ_API_KEY": groq_api_key,
                    "GROQ_MODEL": "qwen/qwen3.8-27b",
                },
            ),
            patch.object(
                hybrid.urllib.request, "urlopen", side_effect=http_error
            ),
        ):
            with self.assertLogs(hybrid.logger, level="WARNING") as captured_logs:
                with self.assertRaises(RuntimeError):
                    hybrid._call_groq_provider(b"test-image", "image/png")
        log_output = "\n".join(captured_logs.output)
        self.assertIn("status=403", log_output)
        self.assertIn("code=forbidden", log_output)
        self.assertIn("Access denied for [REDACTED]", log_output)
        self.assertIn('"authorization": "[REDACTED]"', log_output)
        self.assertNotIn(groq_api_key, log_output)
        self.assertTrue(http_error.fp.closed)

    def fresh_provider_slots(self, capacity=2):
        return (
            patch.object(
                hybrid, "_AI_WORKER_SLOTS", threading.BoundedSemaphore(capacity)
            ),
            patch.object(
                hybrid, "_GROQ_WORKER_SLOTS", threading.BoundedSemaphore(capacity)
            ),
        )

    def test_concurrent_success_selects_first_valid_result(self):
        both_started = threading.Barrier(2)
        release_gemini = threading.Event()
        gemini_finished = threading.Event()

        def gemini_call(*_):
            both_started.wait(timeout=1)
            try:
                release_gemini.wait(timeout=1)
                return '{"condition":"Alopecia"}'
            finally:
                gemini_finished.set()

        def groq_call(*_):
            both_started.wait(timeout=1)
            return '{"condition":"Acne"}'

        try:
            gemini_slots, groq_slots = self.fresh_provider_slots()
            with (
                gemini_slots,
                groq_slots,
                patch.object(hybrid, "_AI_OVERALL_TIMEOUT_SECONDS", 1),
                patch.object(hybrid, "_call_ai_provider", side_effect=gemini_call),
                patch.object(hybrid, "_call_groq_provider", side_effect=groq_call),
            ):
                result = self.call_predict()
                release_gemini.set()
                self.assertTrue(gemini_finished.wait(1))
                self.assertEqual(
                    result, {"condition": "Acne", "confidence": 0.82}
                )
        finally:
            release_gemini.set()

    def test_groq_wins_when_gemini_fails(self):
        gemini_slots, groq_slots = self.fresh_provider_slots()
        with (
            gemini_slots,
            groq_slots,
            patch.object(hybrid, "_AI_OVERALL_TIMEOUT_SECONDS", 1),
            patch.object(
                hybrid, "_call_ai_provider", side_effect=RuntimeError("Gemini 503")
            ),
            patch.object(
                hybrid,
                "_call_groq_provider",
                return_value='{"condition":"Eczema"}',
            ),
        ):
            result = self.call_predict()

        self.assertEqual(result, {"condition": "Eczema", "confidence": 0.5})

    def test_gemini_wins_when_groq_fails(self):
        gemini_slots, groq_slots = self.fresh_provider_slots()
        with (
            gemini_slots,
            groq_slots,
            patch.object(hybrid, "_AI_OVERALL_TIMEOUT_SECONDS", 1),
            patch.object(
                hybrid, "_call_ai_provider", return_value='{"condition":"Alopecia"}'
            ),
            patch.object(
                hybrid, "_call_groq_provider", side_effect=OSError("network failure")
            ),
        ):
            result = self.call_predict()

        self.assertEqual(result, {"condition": "Alopecia", "confidence": 0.5})

    def test_both_failed_or_invalid_responses_use_resnet(self):
        scenarios = (
            (RuntimeError("Gemini 503"), OSError("Groq rate limit")),
            ("invalid Gemini JSON", '{"condition":"not-a-class"}'),
        )
        for gemini_response, groq_response in scenarios:
            with self.subTest(gemini_response=type(gemini_response).__name__):
                gemini_slots, groq_slots = self.fresh_provider_slots()
                gemini_options = (
                    {"side_effect": gemini_response}
                    if isinstance(gemini_response, Exception)
                    else {"return_value": gemini_response}
                )
                groq_options = (
                    {"side_effect": groq_response}
                    if isinstance(groq_response, Exception)
                    else {"return_value": groq_response}
                )
                with (
                    gemini_slots,
                    groq_slots,
                    patch.object(hybrid, "_AI_OVERALL_TIMEOUT_SECONDS", 1),
                    patch.object(
                        hybrid, "_call_ai_provider", **gemini_options
                    ),
                    patch.object(
                        hybrid, "_call_groq_provider", **groq_options
                    ),
                ):
                    result = self.call_predict()

                self.assertEqual(
                    result, {"condition": "Acne", "confidence": 0.82}
                )

    def test_deadline_and_provider_capacity_remain_bounded(self):
        release_workers = threading.Event()
        workers_finished = threading.Event()
        gemini_started = threading.Event()
        groq_started = threading.Event()
        lock = threading.Lock()
        finished = 0

        def blocked_provider(started):
            nonlocal finished
            started.set()
            try:
                release_workers.wait(timeout=2)
                return '{"condition":"Eczema"}'
            finally:
                with lock:
                    finished += 1
                    if finished == 2:
                        workers_finished.set()

        try:
            gemini_slots, groq_slots = self.fresh_provider_slots(capacity=1)
            with (
                gemini_slots,
                groq_slots,
                patch.object(hybrid, "_AI_OVERALL_TIMEOUT_SECONDS", 0.05),
                patch.object(
                    hybrid,
                    "_call_ai_provider",
                    side_effect=lambda *_: blocked_provider(gemini_started),
                ) as gemini_mock,
                patch.object(
                    hybrid,
                    "_call_groq_provider",
                    side_effect=lambda *_: blocked_provider(groq_started),
                ) as groq_mock,
            ):
                first_result = self.call_predict()
                self.assertTrue(gemini_started.wait(1))
                self.assertTrue(groq_started.wait(1))
                start = time.monotonic()
                second_result = self.call_predict()
                elapsed = time.monotonic() - start

                self.assertEqual(
                    first_result, {"condition": "Acne", "confidence": 0.82}
                )
                self.assertEqual(
                    second_result, {"condition": "Acne", "confidence": 0.82}
                )
                self.assertLess(elapsed, 0.1)
                self.assertEqual(gemini_mock.call_count, 1)
                self.assertEqual(groq_mock.call_count, 1)
        finally:
            release_workers.set()
            self.assertTrue(workers_finished.wait(1))


if __name__ == "__main__":
    unittest.main()
