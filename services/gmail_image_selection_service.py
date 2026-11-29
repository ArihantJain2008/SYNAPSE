
"""
Conservative selection of Gmail images for local vision analysis.

This service does not download images or invoke AI.
It ranks and filters discovered image metadata only.
"""


class GmailImageSelectionService:
    MAX_IMAGES_PER_EMAIL = 3
    MIN_IMAGE_BYTES = 8 * 1024

    DECORATIVE_FILENAME_HINTS = {
        "logo",
        "icon",
        "social",
        "facebook",
        "instagram",
        "twitter",
        "linkedin",
        "youtube",
        "whatsapp",
        "signature",
        "footer",
        "header",
        "tracking",
        "pixel",
        "avatar",
    }

    NOTICE_FILENAME_HINTS = {
        "notice",
        "notification",
        "announcement",
        "poster",
        "event",
        "circular",
        "deadline",
        "schedule",
        "exam",
        "assignment",
        "timetable",
        "important",
        "academic",
    }

    def __init__(
        self,
        max_images=MAX_IMAGES_PER_EMAIL,
        min_image_bytes=MIN_IMAGE_BYTES,
    ):
        if (
            not isinstance(max_images, int)
            or isinstance(max_images, bool)
            or max_images < 1
        ):
            raise ValueError("max_images must be a positive integer")

        if (
            not isinstance(min_image_bytes, int)
            or isinstance(min_image_bytes, bool)
            or min_image_bytes < 0
        ):
            raise ValueError("min_image_bytes must be a non-negative integer")

        self.max_images = max_images
        self.min_image_bytes = min_image_bytes

    @staticmethod
    def _filename(image):
        filename = image.get("filename", "")

        if not isinstance(filename, str):
            return ""

        return filename.strip().lower()

    @staticmethod
    def _size(image):
        size = image.get("size", 0)

        if not isinstance(size, int) or isinstance(size, bool):
            return 0

        return max(0, size)

    def _is_decorative(self, image):
        filename = self._filename(image)

        return any(
            hint in filename
            for hint in self.DECORATIVE_FILENAME_HINTS
        )

    def _has_notice_hint(self, image):
        filename = self._filename(image)

        return any(
            hint in filename
            for hint in self.NOTICE_FILENAME_HINTS
        )

    def _eligible(self, image):
        if not isinstance(image, dict):
            return False, "invalid_metadata"

        if not image.get("attachment_id"):
            return False, "no_attachment_id"

        if self._is_decorative(image):
            return False, "decorative_filename"

        size = self._size(image)

        if size < self.min_image_bytes:
            return False, "below_minimum_size"

        mime_type = image.get("mime_type", "")

        if (
            not isinstance(mime_type, str)
            or not mime_type.lower().startswith("image/")
        ):
            return False, "unsupported_mime_type"

        return True, None

    def _rank(self, image):
        """
        Higher scores are selected first.

        Notice-like filenames are a ranking signal, not a guarantee.
        Large images are prioritized because they are more likely to
        contain full notices rather than small decorative content.
        """
        score = 0

        if self._has_notice_hint(image):
            score += 100

        size = self._size(image)

        # Size ranking is capped to avoid huge images dominating.
        score += min(size // 1024, 100)

        return score

    def select_images(self, images):
        """
        Return selected and skipped image metadata.

        Original metadata is preserved. The selection service adds
        selection_reason and selection_score fields.
        """
        if not isinstance(images, list):
            raise TypeError("images must be a list")

        eligible = []
        skipped = []

        for image in images:
            if not isinstance(image, dict):
                skipped.append({
                    "image": image,
                    "selection_reason": "invalid_metadata",
                })
                continue

            allowed, reason = self._eligible(image)

            if not allowed:
                skipped.append({
                    **image,
                    "selection_reason": reason,
                    "selection_score": None,
                })
                continue

            eligible.append({
                **image,
                "selection_score": self._rank(image),
            })

        eligible.sort(
            key=lambda item: (
                item["selection_score"],
                self._size(item),
            ),
            reverse=True,
        )

        selected = eligible[:self.max_images]

        for image in selected:
            image["selection_reason"] = "selected"

        overflow = eligible[self.max_images:]

        for image in overflow:
            skipped.append({
                **image,
                "selection_reason": "max_images_per_email",
            })

        return {
            "selected": selected,
            "skipped": skipped,
            "total_discovered": len(images),
            "total_selected": len(selected),
            "total_skipped": len(skipped),
        }
