"""
Local vision processing for image-heavy academic emails.

Uses Ollama locally with Qwen3-VL.
No cloud AI APIs are used.
"""

import base64
import json
import urllib.error
import urllib.request


class GmailImageVisionService:
    DEFAULT_MODEL = "qwen3-vl:8b-instruct"
    DEFAULT_URL = "http://localhost:11434/api/generate"

    MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB
    DEFAULT_TIMEOUT = 240

    SUPPORTED_IMAGE_SIGNATURES = (
        b"\xff\xd8\xff",  # JPEG
        b"\x89PNG\r\n\x1a\n",  # PNG
        b"RIFF",  # WebP (additional validation below)
    )

    def __init__(
        self,
        model=DEFAULT_MODEL,
        ollama_url=DEFAULT_URL,
        timeout=DEFAULT_TIMEOUT,
    ):
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Model name must be a non-empty string")

        if not isinstance(timeout, (int, float)) or isinstance(timeout, bool):
            raise TypeError("Timeout must be a number")

        if timeout <= 0:
            raise ValueError("Timeout must be greater than zero")

        self.model = model.strip()
        self.ollama_url = ollama_url
        self.timeout = timeout

    def _validate_image(self, image_bytes):
        if not isinstance(image_bytes, bytes):
            raise TypeError("Image must be provided as bytes")

        if not image_bytes:
            raise ValueError("Image is empty")

        if len(image_bytes) > self.MAX_IMAGE_BYTES:
            raise ValueError("Image exceeds the 10 MB limit")

        valid_jpeg = image_bytes.startswith(b"\xff\xd8\xff")
        valid_png = image_bytes.startswith(b"\x89PNG\r\n\x1a\n")

        valid_webp = (
            image_bytes.startswith(b"RIFF")
            and image_bytes[8:12] == b"WEBP"
        )

        if not (valid_jpeg or valid_png or valid_webp):
            raise ValueError(
                "Unsupported or invalid image format"
            )

        return True

    def analyze_image(self, image_bytes, context=None):
        """
        Analyze one image using local Ollama vision.

        Returns:
            {
                "success": bool,
                "model": str,
                "extracted_text": str,
                "error_type": str | None
            }
        """

        try:
            self._validate_image(image_bytes)

        except (TypeError, ValueError) as exc:
            return {
                "success": False,
                "model": self.model,
                "extracted_text": "",
                "error_type": type(exc).__name__,
            }

        context_text = ""

        if context:
            context_text = (
                "\nEmail context:\n"
                + str(context)[:2000]
            )

        prompt = f"""
You are extracting information from an academic or university notice.

Your task is to accurately read and transcribe the information visible
in the image.

IMPORTANT RULES:
- Do not invent or infer missing information.
- Preserve dates, times, names, locations, deadlines and numbers exactly.
- Clearly mark text that is unreadable.
- Distinguish mandatory instructions from optional information.
- Do not assume a deadline if none is shown.
- If the notice contains rules, explain who they apply to.
- If the image contains an announcement, identify any required action.
- Do not treat promotional content as an academic task.
- Report only information supported by the image.

Return the result using these headings:

NOTICE TITLE:
DATE ISSUED:
IMPORTANT DATES:
DEADLINES:
WHO IT APPLIES TO:
REQUIRED ACTION:
RULES OR INSTRUCTIONS:
CONTACT INFORMATION:
FULL TEXT TRANSCRIPTION:
UNREADABLE OR UNCERTAIN TEXT:

{context_text}
"""

        encoded_image = base64.b64encode(
            image_bytes
        ).decode("ascii")

        payload = {
            "model": self.model,
            "prompt": prompt,
            "images": [encoded_image],
            "stream": False,
            "think": False,
            "options": {
                "temperature": 0,
                "num_predict": 2048,
            },
        }

        request_data = json.dumps(payload).encode("utf-8")

        request = urllib.request.Request(
            self.ollama_url,
            data=request_data,
            headers={
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=self.timeout,
            ) as response:
                response_data = response.read()

            result = json.loads(
                response_data.decode("utf-8")
            )

            extracted_text = result.get("response", "")

            if not isinstance(extracted_text, str):
                extracted_text = ""

            extracted_text = extracted_text.strip()

            return {
                "success": bool(extracted_text),
                "model": self.model,
                "extracted_text": extracted_text,
                "error_type": None,
                "diagnostics": {
                    "response_keys": list(result.keys()),
                    "response_length": len(extracted_text),
                    "done": result.get("done"),
                    "done_reason": result.get("done_reason"),
                    "eval_count": result.get("eval_count"),
                    "prompt_eval_count": result.get("prompt_eval_count"),
                    "total_duration": result.get("total_duration"),
                    "load_duration": result.get("load_duration"),
                    "eval_duration": result.get("eval_duration"),
                },
            }

        except urllib.error.HTTPError:
            return {
                "success": False,
                "model": self.model,
                "extracted_text": "",
                "error_type": "HTTPError",
            }

        except urllib.error.URLError:
            return {
                "success": False,
                "model": self.model,
                "extracted_text": "",
                "error_type": "ConnectionError",
            }

        except TimeoutError:
            return {
                "success": False,
                "model": self.model,
                "extracted_text": "",
                "error_type": "TimeoutError",
            }

        except json.JSONDecodeError:
            return {
                "success": False,
                "model": self.model,
                "extracted_text": "",
                "error_type": "InvalidResponse",
            }

        except Exception as exc:
            return {
                "success": False,
                "model": self.model,
                "extracted_text": "",
                "error_type": type(exc).__name__,
            }