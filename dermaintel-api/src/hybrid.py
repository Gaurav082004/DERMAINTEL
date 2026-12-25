import base64
import json
import logging
import math
import os
import queue
import re
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ALLOWED_CLASSES = ("Acne", "Alopecia", "Eczema", "Healthy")
_AI_API_KEY_ENV_VAR = "AI_API_KEY"
_AI_MODEL_ENV_VAR = "AI_MODEL"
_GROQ_API_KEY_ENV_VAR = "GROQ_API_KEY"
_GROQ_MODEL_ENV_VAR = "GROQ_MODEL"
_GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"
_ALLOWED_MIME_TYPES = ("image/jpeg", "image/jpg", "image/png")
_DEFAULT_MIME_TYPE = "image/jpeg"
_AI_PROMPT = """Classify this skin image as exactly one of: Acne, Alopecia, Eczema, Healthy.
If uncertain, still choose the single closest class."""

# Per-request HTTP timeout, in seconds. The Gemini SDK applies this to
# each HTTP attempt; Groq's HTTP call uses the same value. The shared
# deadline separately bounds how long prediction waits for either.
_AI_TIMEOUT_SECONDS = 60
_AI_OVERALL_TIMEOUT_SECONDS = 65

# google-genai 2.24.0 maps attempts=0 to zero retries for Interactions.
# Keep this dependency pinned in requirements.txt because later SDK
# versions may interpret this option differently.
_AI_SDK_RETRY_ATTEMPTS = 0
_AI_SDK_RETRY_STATUS_CODES = (408, 409, 500, 502, 503, 504)  # no 429

# Timed-out provider calls cannot be cancelled. Bound each provider
# independently so one stalled provider does not block the other.
_MAX_CONCURRENT_AI_REQUESTS = 2
_AI_WORKER_SLOTS = threading.BoundedSemaphore(_MAX_CONCURRENT_AI_REQUESTS)
_GROQ_WORKER_SLOTS = threading.BoundedSemaphore(_MAX_CONCURRENT_AI_REQUESTS)

_cached_client = None
_client_init_lock = threading.Lock()


def _get_client(api_key: str):
    """
    Return a cached, reused GenAI client, creating it once on first call.

    Avoids paying for client construction (and a fresh connection
    handshake) on every predict() call. Thread-safe via a
    double-checked lock, since Flask may serve requests from multiple
    threads/workers.
    """
    global _cached_client

    if _cached_client is not None:
        return _cached_client

    with _client_init_lock:
        if _cached_client is None:
            try:
                from google import genai
                from google.genai import types as genai_types
            except ImportError as exc:
                raise RuntimeError(
                    "hybrid.predict() requires the AI provider SDK package, "
                    "which is not installed."
                ) from exc

            init_start = time.perf_counter()
            _cached_client = genai.Client(
                api_key=api_key,
                http_options=genai_types.HttpOptions(
                    retry_options=genai_types.HttpRetryOptions(
                        attempts=_AI_SDK_RETRY_ATTEMPTS,
                        http_status_codes=list(_AI_SDK_RETRY_STATUS_CODES),
                    )
                ),
            )
            init_elapsed_ms = (time.perf_counter() - init_start) * 1000
            logger.info(
                "hybrid.predict(): GenAI client initialized (%.1f ms) - "
                "will be reused for subsequent requests.",
                init_elapsed_ms,
            )

    return _cached_client


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def _validate_image_bytes(image_bytes: bytes) -> None:
    """Validate that non-empty image bytes were provided."""
    if not image_bytes:
        raise ValueError("hybrid.predict() received empty or missing image bytes.")


def _extract_cnn_label(cnn_prediction: Dict[str, Any]) -> str:
    """
    Extract and validate the CNN's predicted_label from the existing
    prediction structure produced by src.cnn_engine.predict().

    Does not run any CNN inference - purely reads an already-computed
    prediction dict.
    """
    if not isinstance(cnn_prediction, dict):
        raise ValueError(
            "hybrid.predict() expected 'cnn_prediction' to be a dict, got "
            f"{type(cnn_prediction).__name__}."
        )

    cnn_label = cnn_prediction.get("predicted_label")
    if cnn_label not in ALLOWED_CLASSES:
        raise ValueError(
            "hybrid.predict() received an invalid or missing CNN "
            f"'predicted_label': {cnn_label!r}. Expected one of {ALLOWED_CLASSES}."
        )

    return cnn_label


def _extract_cnn_confidence(cnn_prediction: Dict[str, Any]) -> float:
    """
    Extract and strictly validate the CNN's confidence value from the
    existing prediction structure produced by src.cnn_engine.predict().

    Requirements:
        - Must be present.
        - Must be convertible to float.
        - Must not be NaN or infinite.
        - Must fall within the inclusive range [0.0, 1.0].

    Invalid confidence is NEVER silently replaced with a default value -
    it always raises a clear ValueError instead.

    Raises:
        ValueError: If confidence is missing, non-numeric, NaN, infinite,
            negative, or greater than 1.0.
    """
    if "confidence" not in cnn_prediction or cnn_prediction.get("confidence") is None:
        raise ValueError(
            "hybrid.predict() received a CNN prediction with a missing "
            "'confidence' value."
        )

    raw_confidence = cnn_prediction["confidence"]

    try:
        confidence = float(raw_confidence)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "hybrid.predict() received a non-numeric CNN 'confidence' "
            f"value: {raw_confidence!r}."
        ) from exc

    if math.isnan(confidence) or math.isinf(confidence):
        raise ValueError(
            "hybrid.predict() received a NaN or infinite CNN 'confidence' "
            f"value: {raw_confidence!r}."
        )

    if confidence < 0.0 or confidence > 1.0:
        raise ValueError(
            "hybrid.predict() received a CNN 'confidence' value outside "
            f"the valid [0.0, 1.0] range: {confidence!r}."
        )

    return confidence


def _get_api_key() -> str:
    """
    Read the AI provider's API key from the environment. Never
    hard-coded, never logged, never included in any exception message.
    """
    api_key = os.environ.get(_AI_API_KEY_ENV_VAR)
    if not api_key:
        raise RuntimeError(
            f"{_AI_API_KEY_ENV_VAR} environment variable is not set. "
            "hybrid.predict() requires a valid AI provider API key to run."
        )
    return api_key


def _get_model_name() -> str:
    """
    Read the AI provider's model identifier from the environment. Never
    hard-coded.
    """
    model_name = os.environ.get(_AI_MODEL_ENV_VAR)
    if not model_name:
        raise RuntimeError(
            f"{_AI_MODEL_ENV_VAR} environment variable is not set. "
            "hybrid.predict() requires a configured AI model name to run."
        )
    return model_name


def _get_groq_api_key() -> str:
    api_key = os.environ.get(_GROQ_API_KEY_ENV_VAR)
    if not api_key:
        raise RuntimeError(f"{_GROQ_API_KEY_ENV_VAR} environment variable is not set.")
    return api_key


def _get_groq_model_name() -> str:
    model_name = os.environ.get(_GROQ_MODEL_ENV_VAR)
    if not model_name:
        raise RuntimeError(f"{_GROQ_MODEL_ENV_VAR} environment variable is not set.")
    return model_name


def _resolve_mime_type(mime_type: Optional[str]) -> str:
    """Validate and normalize the provided MIME type, defaulting if absent."""
    if mime_type is None:
        return _DEFAULT_MIME_TYPE
    normalized = mime_type.lower()
    if normalized not in _ALLOWED_MIME_TYPES:
        raise ValueError(
            "hybrid.predict() received an unsupported image MIME type: "
            f"{mime_type!r}. Expected one of {_ALLOWED_MIME_TYPES}."
        )
    return normalized


# ---------------------------------------------------------------------------
# AI provider response parsing
# ---------------------------------------------------------------------------

def _strip_code_fences(text: str) -> str:
    """
    Remove ```json ... ``` / ``` ... ``` wrappers the AI provider
    sometimes adds despite being instructed not to.
    """
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_ai_condition(raw_text: str) -> str:
    """
    Parse the AI provider's raw text response into a validated condition
    string.

    Raises:
        ValueError: If the response is not valid JSON, does not contain a
            "condition" key, or the condition is not one of the four
            allowed classes.
    """
    if not raw_text or not raw_text.strip():
        raise ValueError("hybrid.predict(): AI provider returned an empty response.")

    cleaned = _strip_code_fences(raw_text)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"hybrid.predict(): AI provider response was not valid JSON: {exc}"
        ) from exc

    if not isinstance(parsed, dict) or "condition" not in parsed:
        raise ValueError(
            "hybrid.predict(): AI provider response JSON did not contain a "
            f"'condition' key. Got: {parsed!r}"
        )

    condition = parsed["condition"]
    if condition not in ALLOWED_CLASSES:
        raise ValueError(
            "hybrid.predict(): AI provider returned an invalid condition "
            f"{condition!r}. Expected one of {ALLOWED_CLASSES}."
        )

    return condition


# ---------------------------------------------------------------------------
# AI provider call
# ---------------------------------------------------------------------------

def _call_ai_provider(image_bytes: bytes, mime_type: str) -> str:
    """
    Send the original image to the configured AI provider and return its
    raw text response.

    Uses the current Interactions API pattern for the configured provider.
    Raises a clear exception on request failure or unexpected response
    structure - never fabricates a result.

    Reuses a cached, warm client (see _get_client()) instead of
    constructing a new one per call.
    """
    api_key = _get_api_key()
    model_name = _get_model_name()

    client = _get_client(api_key)

    encode_start = time.perf_counter()
    encoded_image = base64.b64encode(image_bytes).decode("utf-8")
    encode_elapsed_ms = (time.perf_counter() - encode_start) * 1000
    logger.info(
        "hybrid.predict(): image encoding took %.1f ms (%d bytes).",
        encode_elapsed_ms,
        len(image_bytes),
    )

    request_start = time.perf_counter()
    logger.info("hybrid.predict(): Gemini classification request started.")
    try:
        interaction = client.interactions.create(
            model=model_name,
            input=[
                {
                    "type": "text",
                    "text": _AI_PROMPT,
                },
                {
                    "type": "image",
                    "data": encoded_image,
                    "mime_type": mime_type,
                },
            ],
            response_format={
                "type": "object",
                "properties": {
                    "condition": {
                        "type": "string",
                        "enum": list(ALLOWED_CLASSES),
                    }
                },
                "required": ["condition"],
            },
            timeout=_AI_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        status_code = getattr(exc, "code", None)
        if not isinstance(status_code, int):
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
        logger.warning(
            "hybrid.predict(): Gemini HTTP/network request failed "
            "(exception=%s, status=%s).",
            type(exc).__name__,
            status_code,
        )
        raise RuntimeError(
            "hybrid.predict(): AI provider request failed. "
            "See server logs for details."
        ) from None
    finally:
        request_elapsed_ms = (time.perf_counter() - request_start) * 1000
        logger.info(
            "hybrid.predict(): external AI request took %.1f ms.",
            request_elapsed_ms,
        )

    parse_start = time.perf_counter()
    text = getattr(interaction, "output_text", None)
    parse_elapsed_ms = (time.perf_counter() - parse_start) * 1000
    logger.info(
        "hybrid.predict(): response extraction took %.1f ms.",
        parse_elapsed_ms,
    )

    if not text:
        raise RuntimeError(
            "hybrid.predict(): AI provider response did not contain "
            "any text output."
        )

    return text


def _call_groq_provider(image_bytes: bytes, mime_type: str) -> str:
    api_key = _get_groq_api_key()
    model_name = _get_groq_model_name()
    encoded_image = base64.b64encode(image_bytes).decode("ascii")
    image_mime_type = "image/jpeg" if mime_type == "image/jpg" else mime_type
    image_url = f"data:{image_mime_type};base64,{encoded_image}"
    request_body = {
        "model": model_name,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"{_AI_PROMPT}\n"
                            "Return a JSON object with a single condition field."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": image_url},
                    },
                ],
            }
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0,
        "max_completion_tokens": 128,
        "stream": False,
    }
    request = urllib.request.Request(
        _GROQ_CHAT_COMPLETIONS_URL,
        data=json.dumps(request_body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "DERMAINTEL/1.0",
        },
        method="POST",
    )

    logger.info(
        "hybrid.predict(): Groq vision request started (model=%s).",
        model_name,
    )
    try:
        with urllib.request.urlopen(request, timeout=_AI_TIMEOUT_SECONDS) as response:
            response_body = response.read()
    except urllib.error.HTTPError as exc:
        status_code = exc.code
        try:
            error_body = exc.read().decode("utf-8", errors="replace")
        except OSError as read_exc:
            error_body = f"<response body unavailable: {type(read_exc).__name__}>"
        finally:
            exc.close()

        error_code = None
        error_message = None
        try:
            error_payload = json.loads(error_body)
        except json.JSONDecodeError:
            error_payload = None
        if isinstance(error_payload, dict):
            error_details = error_payload.get("error")
            if isinstance(error_details, dict):
                error_code = error_details.get("code")
                error_message = error_details.get("message")
            elif isinstance(error_details, str):
                error_message = error_details
            error_code = error_code or error_payload.get("code")
            error_message = error_message or error_payload.get("message")

        safe_body = _redact_groq_error_body(error_body, api_key)
        safe_message = (
            _redact_groq_error_body(str(error_message), api_key)
            if error_message is not None
            else None
        )
        safe_code = (
            _redact_groq_error_body(str(error_code), api_key)
            if error_code is not None
            else None
        )
        if safe_message is not None:
            safe_message = safe_message[:1000]
        if safe_code is not None:
            safe_code = safe_code[:200]
        if len(safe_body) > 4000:
            safe_body = f"{safe_body[:4000]}...[truncated]"
        logger.warning(
            "hybrid.predict(): Groq HTTP request failed "
            "(status=%s, code=%s, message=%s, body=%s).",
            status_code,
            safe_code,
            safe_message,
            safe_body,
        )
        raise RuntimeError("Groq HTTP request failed.") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning(
            "hybrid.predict(): Groq network request failed (exception=%s).",
            type(exc).__name__,
        )
        raise RuntimeError("Groq network request failed.") from None

    try:
        payload = json.loads(response_body.decode("utf-8"))
        choices = payload.get("choices")
        message = (
            choices[0].get("message")
            if isinstance(choices, list) and choices
            else None
        )
        text = message.get("content") if isinstance(message, dict) else None
    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
        AttributeError,
        IndexError,
        TypeError,
    ) as exc:
        logger.warning(
            "hybrid.predict(): Groq returned an invalid response envelope "
            "(exception=%s).",
            type(exc).__name__,
        )
        raise ValueError("Groq returned an invalid response envelope.") from None

    if not isinstance(text, str) or not text.strip():
        logger.warning("hybrid.predict(): Groq returned an empty response.")
        raise ValueError("Groq returned an empty response.")

    return text


def _redact_groq_error_body(body: str, api_key: str) -> str:
    safe_body = body.replace(api_key, "[REDACTED]") if api_key else body
    safe_body = re.sub(
        r'(?i)("(?:[^"]*(?:authorization|api[_-]?key|token|secret|password)[^"]*)"\s*:\s*)(?:"[^"]*"|[^,}\]]+)',
        r'\1"[REDACTED]"',
        safe_body,
    )
    safe_body = re.sub(
        r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+",
        "Bearer [REDACTED]",
        safe_body,
    )
    safe_body = re.sub(
        r"(?i)data:image/[^;]+;base64,[A-Za-z0-9+/=]+",
        "data:image/[REDACTED];base64,[REDACTED]",
        safe_body,
    )
    safe_body = re.sub(
        r"(?i)(api[_-]?key|access[_-]?token|refresh[_-]?token|secret|password)=([^&\s\"']+)",
        r"\1=[REDACTED]",
        safe_body,
    )
    return safe_body


# ---------------------------------------------------------------------------
# Confidence - application-level decision confidence, NOT a clinical
# probability. See module docstring.
# ---------------------------------------------------------------------------

def _compute_confidence(
    cnn_label: str, ai_label: str, cnn_confidence: float
) -> float:
    """
    Compute an application-level decision confidence for the hybrid result.

    This is NOT a medical/clinical probability. The AI provider does not
    supply a numerical probability, and none is requested or fabricated
    from it.

    Formula (documented, simple, by design):
        - If CNN and the AI provider AGREE: confidence = the CNN's own
          softmax confidence for that class. Two independent classifiers
          agreeing is treated as reinforcing the CNN's own reported
          confidence.
        - If CNN and the AI provider DISAGREE: confidence = a fixed,
          conservative value (0.5), reflecting that the final condition
          comes from the AI provider alone (per the decision rule) and
          the two classifiers did not corroborate each other. 0.5 is a
          deliberate, neutral placeholder representing genuine model
          disagreement - not a real probability estimate.

    Args:
        cnn_label: The CNN's predicted_label.
        ai_label: The AI provider's returned condition.
        cnn_confidence: The CNN's own softmax confidence for cnn_label,
            taken directly from src.cnn_engine's prediction output, after
            strict validation.

    Returns:
        float: An application-level confidence in [0.0, 1.0].
    """
    if cnn_label == ai_label:
        return float(cnn_confidence)

    _DISAGREEMENT_CONFIDENCE = 0.5
    return _DISAGREEMENT_CONFIDENCE


def _run_provider_classification(
    provider_name: str,
    provider_call: Callable[[bytes, str], str],
    image_bytes: bytes,
    mime_type: str,
    result_queue: "queue.Queue[tuple[str, Optional[str], Optional[Exception]]]",
    worker_slots: threading.BoundedSemaphore,
) -> None:
    try:
        logger.info("hybrid.predict(): %s classification started.", provider_name)
        try:
            raw_ai_text = provider_call(image_bytes, mime_type)
        except Exception as exc:
            logger.warning(
                "hybrid.predict(): %s classification failed (exception=%s).",
                provider_name,
                type(exc).__name__,
            )
            result_queue.put((provider_name, None, exc))
            return

        try:
            ai_label = _parse_ai_condition(raw_ai_text)
        except Exception as exc:
            logger.warning(
                "hybrid.predict(): %s returned invalid/unparseable output "
                "(exception=%s).",
                provider_name,
                type(exc).__name__,
            )
            result_queue.put((provider_name, None, exc))
            return

        logger.info(
            "hybrid.predict(): %s classification succeeded (condition=%s).",
            provider_name,
            ai_label,
        )
        result_queue.put((provider_name, ai_label, None))
    finally:
        worker_slots.release()


def _get_first_ai_condition(
    image_bytes: bytes,
    mime_type: str,
) -> Optional[str]:
    deadline = time.monotonic() + _AI_OVERALL_TIMEOUT_SECONDS
    result_queue: "queue.Queue[tuple[str, Optional[str], Optional[Exception]]]" = (
        queue.Queue(maxsize=2)
    )
    providers = (
        ("Gemini", _call_ai_provider, _AI_WORKER_SLOTS),
        ("Groq", _call_groq_provider, _GROQ_WORKER_SLOTS),
    )

    active_workers = 0
    for provider_name, provider_call, worker_slots in providers:
        if not worker_slots.acquire(blocking=False):
            logger.warning(
                "hybrid.predict(): %s capacity is full; skipping this provider.",
                provider_name,
            )
            continue

        worker = threading.Thread(
            target=_run_provider_classification,
            args=(
                provider_name,
                provider_call,
                image_bytes,
                mime_type,
                result_queue,
                worker_slots,
            ),
            name=f"dermaintel-{provider_name.lower()}",
            daemon=True,
        )
        try:
            worker.start()
            active_workers += 1
        except Exception as exc:
            worker_slots.release()
            logger.warning(
                "hybrid.predict(): Could not start %s worker (exception=%s).",
                provider_name,
                type(exc).__name__,
            )

    if active_workers == 0:
        return None

    completed_workers = 0
    while completed_workers < active_workers:
        try:
            provider_name, ai_label, error = result_queue.get(
                timeout=max(0.0, deadline - time.monotonic())
            )
        except queue.Empty:
            logger.warning(
                "hybrid.predict(): Shared AI deadline exceeded after %.1f seconds.",
                _AI_OVERALL_TIMEOUT_SECONDS,
            )
            return None

        if time.monotonic() >= deadline:
            logger.warning(
                "hybrid.predict(): %s result arrived after the shared AI deadline.",
                provider_name,
            )
            return None

        completed_workers += 1
        if error is not None:
            continue

        if ai_label is not None:
            logger.info(
                "hybrid.predict(): selected the first valid classification from %s.",
                provider_name,
            )
            return ai_label

    logger.warning(
        "hybrid.predict(): Neither AI provider returned a valid classification."
    )
    return None


# ---------------------------------------------------------------------------
# PUBLIC FUNCTION
# ---------------------------------------------------------------------------

def predict(
    image_bytes: bytes,
    cnn_prediction: Dict[str, Any],
    mime_type: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Compare the existing local CNN prediction against an independent
    classification from a configured external AI provider, and return a
    final hybrid condition.

    This function does NOT run CNN inference - it expects the CNN's
    prediction to already be computed (e.g. via src.cnn_engine.predict())
    and passed in as `cnn_prediction`.

    Decision rule:
        - CNN condition == AI provider condition -> final condition =
          that condition.
        - CNN condition != AI provider condition -> final condition = the
          AI provider's condition (it is the tie-breaker in this hybrid
          layer, by deliberate design).

    Gemini and Groq run concurrently as optional classifiers. The first
    valid response is selected; provider errors, invalid output, and the
    shared deadline fall back to the already-computed CNN prediction.
    Bounded daemon workers may outlive the deadline because synchronous
    requests cannot be cancelled. CNN input validation remains strict.

    Args:
        image_bytes: The ORIGINAL uploaded image bytes (not the
            preprocessed 224x224 CNN tensor).
        cnn_prediction: The existing CNN prediction dict, as returned by
            src.cnn_engine.predict() (must contain at least
            "predicted_label" and a valid "confidence").
        mime_type: Optional MIME type of the original image
            ("image/jpeg", "image/jpg", or "image/png"). Defaults to
            "image/jpeg" if not provided.

    Returns:
        Dict[str, Any]: {
            "condition": str,    # one of ALLOWED_CLASSES
            "confidence": float, # application-level decision confidence,
                                  # NOT a clinical probability - see
                                  # _compute_confidence(). Falls back to
                                  # the CNN's own confidence, unmodified,
                                  # whenever the AI provider could not be
                                  # consulted.
        }

    Raises:
        ValueError: If image_bytes is empty or cnn_prediction is
            malformed (including an invalid confidence value) -- these
            are CNN-side/input problems, not AI-provider availability,
            and are never silently swallowed.
    """
    total_start = time.perf_counter()

    _validate_image_bytes(image_bytes)
    cnn_label = _extract_cnn_label(cnn_prediction)
    cnn_confidence = _extract_cnn_confidence(cnn_prediction)
    resolved_mime_type = _resolve_mime_type(mime_type)

    ai_label = _get_first_ai_condition(image_bytes, resolved_mime_type)

    if ai_label is None:
        logger.warning(
            "hybrid.predict(): ResNet50 fallback activated (cnn=%s).",
            cnn_label,
        )
        final_condition = cnn_label
        confidence = cnn_confidence
    elif cnn_label == ai_label:
        final_condition = cnn_label
        confidence = _compute_confidence(cnn_label, ai_label, cnn_confidence)
    else:
        final_condition = ai_label
        confidence = _compute_confidence(cnn_label, ai_label, cnn_confidence)

    total_elapsed_ms = (time.perf_counter() - total_start) * 1000
    logger.info(
        "hybrid.predict(): total hybrid prediction time %.1f ms "
        "(cnn=%s, ai=%s, final=%s).",
        total_elapsed_ms,
        cnn_label,
        ai_label if ai_label is not None else "unavailable",
        final_condition,
    )

    return {
        "condition": final_condition,
        "confidence": confidence,
    }