"""Draw a simple quiz screenshot for testing without a live game.

    python samples/make_sample.py "What is the capital of Switzerland?" Zurich Geneva Bern Basel
"""

import sys

from PIL import Image, ImageDraw, ImageFont

COLORS = [(226, 27, 60), (19, 104, 206), (216, 158, 0), (38, 137, 12)]


def make(question: str, answers: list[str], path: str = "samples/sample_question.png") -> None:
    img = Image.new("RGB", (1280, 720), (242, 242, 242))
    d = ImageDraw.Draw(img)
    try:
        big = ImageFont.truetype("DejaVuSans-Bold.ttf", 40)
        mid = ImageFont.truetype("DejaVuSans-Bold.ttf", 32)
    except OSError:
        big = mid = ImageFont.load_default()
    d.rectangle([0, 0, 1280, 120], fill="white")
    d.text((640, 60), question, fill="black", font=big, anchor="mm")
    d.text((80, 300), "20", fill="black", font=big, anchor="mm")
    for i, text in enumerate(answers[:4]):
        x, y = 20 + (i % 2) * 630, 440 + (i // 2) * 140
        d.rectangle([x, y, x + 610, y + 125], fill=COLORS[i])
        d.text((x + 40, y + 62), text, fill="white", font=mid, anchor="lm")
    img.save(path)
    print(f"saved {path}")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        make("What is the capital of Switzerland?", ["Zurich", "Geneva", "Bern", "Basel"])
    else:
        make(sys.argv[1], sys.argv[2:])
