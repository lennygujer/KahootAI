import csv
from types import SimpleNamespace

from PIL import Image

from kahoot_ai.capture import ChangeDetector, Region, frame_difference, to_png_bytes
from kahoot_ai.log import ResultLog, summarize
from kahoot_ai.solver import AnswerOption, KahootReading, KahootSolver


def reading(best="blue"):
    return KahootReading(
        is_question=True,
        question="2 + 2?",
        options=[AnswerOption(color="red", text="3"), AnswerOption(color="blue", text="4")],
        best_color=best,
        confidence=0.9,
        explanation="Basic arithmetic.",
    )


def test_region_parse():
    assert Region.parse("1,2,3,4") == Region(1, 2, 3, 4)


def test_same_frame_has_no_difference():
    img = Image.new("RGB", (100, 100), "red")
    assert frame_difference(img, img.copy()) == 0.0


def test_change_detector_ignores_small_changes_and_sees_new_screens():
    det = ChangeDetector(threshold=0.08)
    a = Image.new("RGB", (200, 200), "white")
    small = a.copy()
    small.putpixel((5, 5), (0, 0, 0))
    b = Image.new("RGB", (200, 200), "black")
    assert det.is_new(a)  # first frame is always new
    assert not det.is_new(small)
    assert det.is_new(b)


def test_png_is_downscaled():
    data = to_png_bytes(Image.new("RGB", (4000, 2000)), max_side=1000)
    import io
    assert Image.open(io.BytesIO(data)).size == (1000, 500)


def test_best_option():
    assert reading().best_option().text == "4"
    assert reading(best=None).best_option() is None


def test_log_and_evaluate(tmp_path):
    log = ResultLog(tmp_path)
    log.add(reading("blue"), 1.5, "a.png")
    log.add(reading("red"), 2.5, "b.png")
    rows = list(csv.DictReader(log.path.open()))
    for r in rows:
        r["correct_color"] = "blue"
    with log.path.open("w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    s = summarize(log.path)
    assert (s.answered, s.graded, s.correct) == (2, 2, 1)
    assert s.accuracy == 0.5
    assert abs(s.avg_seconds - 2.0) < 1e-9


def test_solver_sends_image_and_returns_parsed_output():
    calls = {}

    def parse(**kwargs):
        calls.update(kwargs)
        return SimpleNamespace(stop_reason="end_turn", parsed_output=reading())

    fake = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    result = KahootSolver(client=fake).solve(b"png")
    assert result.best_color == "blue"
    content = calls["messages"][0]["content"]
    assert content[0]["type"] == "image"
    assert calls["output_format"] is KahootReading
    assert calls["output_config"] == {"effort": "low"}


def test_claude_code_solver_parses_structured_output(monkeypatch):
    import json
    import shutil
    import subprocess

    from kahoot_ai.solver import ClaudeCodeSolver

    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/claude")
    seen = {}

    def fake_run(cmd, cwd, **kwargs):
        import os
        seen["cmd"] = cmd
        seen["has_image"] = os.path.exists(os.path.join(cwd, "screen.png"))
        out = {"is_error": False, "structured_output": reading().model_dump()}
        return SimpleNamespace(stdout=json.dumps(out), stderr="", returncode=0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    result = ClaudeCodeSolver(model="sonnet").solve(b"png")
    assert result.best_color == "blue"
    assert seen["has_image"]
    assert "--json-schema" in seen["cmd"] and "sonnet" in seen["cmd"]
