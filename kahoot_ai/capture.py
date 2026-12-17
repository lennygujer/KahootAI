"""Screen recording: grab frames from the screen and notice when a new
Kahoot question appears.

We do not record a video file. Instead we take a screenshot every
`interval` seconds and compare it with the last frame we sent to the AI.
Only when the picture has changed enough (= probably a new question) do we
send it, which keeps the number of (paid) AI requests small.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageStat

# Claude works well with images up to ~1500 px on the long side; larger
# screenshots only cost more and take longer to upload.
MAX_SIDE = 1568


@dataclass
class Region:
    """A rectangle on the screen, in pixels."""

    left: int
    top: int
    width: int
    height: int

    @classmethod
    def parse(cls, text: str) -> "Region":
        """Parse 'left,top,width,height', e.g. '0,0,1280,720'."""
        parts = [int(p) for p in text.split(",")]
        if len(parts) != 4:
            raise ValueError("region must be 'left,top,width,height'")
        return cls(*parts)


class ScreenRecorder:
    """Takes screenshots of one monitor (or a region of it) with `mss`."""

    def __init__(self, monitor: int = 1, region: Region | None = None):
        import mss  # imported here so tests can run without a display

        self._sct = mss.mss()
        if region is not None:
            self._area = {
                "left": region.left,
                "top": region.top,
                "width": region.width,
                "height": region.height,
            }
        else:
            # mss.monitors[0] is all screens together, [1] is the first one.
            self._area = self._sct.monitors[monitor]

    def grab(self) -> Image.Image:
        shot = self._sct.grab(self._area)
        return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")

    def close(self) -> None:
        self._sct.close()


def frame_difference(a: Image.Image, b: Image.Image, size: int = 64) -> float:
    """How different two frames are, from 0.0 (same) to 1.0 (opposite).

    Both frames are shrunk to a small grayscale thumbnail first, so tiny
    changes such as the countdown timer or the mouse pointer barely count,
    while a whole new question screen counts a lot.
    """
    ta = a.convert("L").resize((size, size))
    tb = b.convert("L").resize((size, size))
    diff = ImageChops.difference(ta, tb)
    return ImageStat.Stat(diff).mean[0] / 255.0


class ChangeDetector:
    """Remembers the last frame and reports when a new one differs enough."""

    def __init__(self, threshold: float = 0.08):
        self.threshold = threshold
        self._last: Image.Image | None = None

    def is_new(self, frame: Image.Image) -> bool:
        if self._last is None or frame_difference(self._last, frame) >= self.threshold:
            self._last = frame
            return True
        return False


def to_png_bytes(image: Image.Image, max_side: int = MAX_SIDE) -> bytes:
    """Downscale (if needed) and encode an image as PNG for the API."""
    img = image.convert("RGB")
    longest = max(img.size)
    if longest > max_side:
        scale = max_side / longest
        img = img.resize((round(img.width * scale), round(img.height * scale)))
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
