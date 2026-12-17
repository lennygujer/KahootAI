"""Save every answer to a CSV file so we can measure accuracy afterwards.

After the quiz, open the CSV and fill in the `correct_color` column with the
colour Kahoot showed as correct. Then run `python -m kahoot_ai evaluate` on
the file to get accuracy, average confidence and average response time.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .solver import KahootReading

FIELDS = [
    "time",
    "screenshot",
    "question",
    "options",
    "best_color",
    "best_text",
    "confidence",
    "seconds",
    "explanation",
    "correct_color",
]


class ResultLog:
    def __init__(self, folder: Path):
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "results.csv"
        if not self.path.exists():
            with self.path.open("w", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, FIELDS).writeheader()

    def add(self, reading: KahootReading, seconds: float, screenshot: str) -> None:
        best = reading.best_option()
        row = {
            "time": datetime.now().isoformat(timespec="seconds"),
            "screenshot": screenshot,
            "question": reading.question,
            "options": " | ".join(f"{o.color}: {o.text}" for o in reading.options),
            "best_color": reading.best_color or "",
            "best_text": best.text if best else "",
            "confidence": f"{reading.confidence:.2f}",
            "seconds": f"{seconds:.2f}",
            "explanation": reading.explanation,
            "correct_color": "",
        }
        with self.path.open("a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, FIELDS).writerow(row)


@dataclass
class Summary:
    answered: int
    graded: int
    correct: int
    avg_confidence: float
    avg_seconds: float

    @property
    def accuracy(self) -> float:
        return self.correct / self.graded if self.graded else 0.0


def summarize(path: Path) -> Summary:
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    graded = [r for r in rows if r.get("correct_color", "").strip()]
    correct = [
        r for r in graded
        if r["best_color"].strip().lower() == r["correct_color"].strip().lower()
    ]
    n = len(rows)
    return Summary(
        answered=n,
        graded=len(graded),
        correct=len(correct),
        avg_confidence=sum(float(r["confidence"] or 0) for r in rows) / n if n else 0.0,
        avg_seconds=sum(float(r["seconds"] or 0) for r in rows) / n if n else 0.0,
    )
