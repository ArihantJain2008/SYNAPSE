import json
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.gmail_image_vision_service import (
    GmailImageVisionService,
)


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print(f"PASS: {message}")


def fake_ollama_response(text):
    return json.dumps({
        "response": text,
        "done": True,
    }).encode("utf-8")


def main():
    print("Testing Gmail image vision service...\n")

    service = GmailImageVisionService()

    # JPEG validation
    jpeg = b"\xff\xd8\xff" + b"fake-jpeg-data"

    check(
        service._validate_image(jpeg),
        "Valid JPEG accepted",
    )

    # PNG validation
    png = b"\x89PNG\r\n\x1a\n" + b"fake-png-data"

    check(
        service._validate_image(png),
        "Valid PNG accepted",
    )

    # WebP validation
    webp = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"fake-webp"

    check(
        service._validate_image(webp),
        "Valid WebP accepted",
    )

    # Empty image
    result = service.analyze_image(b"")

    check(
        result["success"] is False
        and result["error_type"] == "ValueError",
        "Empty image rejected",
    )

    # Unsupported image
    result = service.analyze_image(b"NOT-AN-IMAGE")

    check(
        result["success"] is False
        and result["error_type"] == "ValueError",
        "Unsupported image format rejected",
    )

    # Wrong input type
    result = service.analyze_image("not bytes")

    check(
        result["success"] is False
        and result["error_type"] == "TypeError",
        "Non-byte input rejected",
    )

    # Oversized image
    small_limit_service = GmailImageVisionService()
    small_limit_service.MAX_IMAGE_BYTES = 5

    result = small_limit_service.analyze_image(
        b"\xff\xd8\xff" + b"123456"
    )

    check(
        result["success"] is False
        and result["error_type"] == "ValueError",
        "Oversized image rejected",
    )

    # Successful Ollama response
    expected_text = (
        "NOTICE TITLE: Smart Glasses Policy\n"
        "DEADLINES: Effective 18 November 2026"
    )

    with patch(
        "urllib.request.urlopen",
        return_value=FakeResponse(
            fake_ollama_response(expected_text)
        ),
    ) as mocked_urlopen:

        result = service.analyze_image(
            jpeg,
            context="University notice email",
        )

    check(
        result["success"] is True,
        "Successful vision response recognized",
    )

    check(
        result["extracted_text"] == expected_text,
        "Vision text returned correctly",
    )

    check(
        result["model"] == "qwen3-vl:8b",
        "Configured model reported",
    )

    check(
        mocked_urlopen.called,
        "Ollama request made",
    )

    # Verify request payload
    request = mocked_urlopen.call_args[0][0]
    payload = json.loads(request.data.decode("utf-8"))

    check(
        payload["model"] == "qwen3-vl:8b",
        "Correct model sent to Ollama",
    )

    check(
        payload["stream"] is False,
        "Non-streaming request configured",
    )

    check(
        len(payload["images"]) == 1,
        "Image included in request",
    )

    check(
        payload["options"]["temperature"] == 0,
        "Deterministic temperature configured",
    )

    check(
        "University notice email" in payload["prompt"],
        "Email context included in prompt",
    )

    # Empty model response
    with patch(
        "urllib.request.urlopen",
        return_value=FakeResponse(
            fake_ollama_response("")
        ),
    ):

        result = service.analyze_image(jpeg)

    check(
        result["success"] is False
        and result["extracted_text"] == "",
        "Empty model response handled",
    )

    # Connection failure
    from urllib.error import URLError

    with patch(
        "urllib.request.urlopen",
        side_effect=URLError("Connection unavailable"),
    ):

        result = service.analyze_image(jpeg)

    check(
        result["success"] is False
        and result["error_type"] == "ConnectionError",
        "Connection failure handled",
    )

    # Invalid JSON response
    with patch(
        "urllib.request.urlopen",
        return_value=FakeResponse(b"not-json"),
    ):

        result = service.analyze_image(jpeg)

    check(
        result["success"] is False
        and result["error_type"] == "InvalidResponse",
        "Invalid Ollama response handled",
    )

    # HTTP failure
    from urllib.error import HTTPError

    http_error = HTTPError(
        url="http://localhost:11434/api/generate",
        code=500,
        msg="Internal Server Error",
        hdrs=None,
        fp=None,
    )

    with patch(
        "urllib.request.urlopen",
        side_effect=http_error,
    ):

        result = service.analyze_image(jpeg)

    check(
        result["success"] is False
        and result["error_type"] == "HTTPError",
        "HTTP error handled",
    )

    print("\nAll Gmail image vision service tests passed.")


if __name__ == "__main__":
    main()
    