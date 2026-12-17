"""The AI part: send a screenshot to Claude and get back a structured answer.

We use "structured outputs": instead of free text, Claude has to reply with
JSON that matches the `KahootReading` schema below. The SDK checks the JSON
and gives us a normal Python object, so we never have to parse text by hand.
"""

from __future__ import annotations

import base64
from typing import Literal

import anthropic
from pydantic import BaseModel, Field

MODEL = "claude-opus-5-5"

# Kahoot always uses the same four colour/shape pairs, in this order.
SHAPES = {
    "red": "▲ triangle",
    "blue": "◆ diamond",
    "yellow": "● circle",
    "green": "■ square",
}

Color = Literal["red", "blue", "yellow", "green"]

SYSTEM_PROMPT = """\
You look at a screenshot of a Kahoot quiz and help a student pick an answer.

1. Decide whether a question with answer options is visible. Lobby screens,
   scoreboards, "Get ready" screens and podiums are not questions.
2. If it is a question, read the question text and every answer option
   exactly as written, together with the colour of its tile (red = triangle,
   blue = diamond, yellow = circle, green = square). True/false questions
   usually have only blue and red tiles.
3. Pick the option you think is correct and say how sure you are, from 0 to
   1. Be honest: if the question is about something only the class could
   know, or you cannot read it, give a low confidence.

Keep the explanation to one or two short sentences: the student has only a
few seconds."""


class AnswerOption(BaseModel):
    color: Color
    text: str


class KahootReading(BaseModel):
    """What Claude saw on the screen and which answer it recommends."""

    is_question: bool = Field(description="True only if a question with answer tiles is visible")
    question: str = Field(description="The question text, or empty if none")
    options: list[AnswerOption] = Field(description="The answer tiles that are visible")
    best_color: Color | None = Field(description="Colour of the recommended answer, or null")
    confidence: float = Field(description="0.0 = pure guess, 1.0 = certain")
    explanation: str = Field(description="One short sentence why")

    def best_option(self) -> AnswerOption | None:
        for option in self.options:
            if option.color == self.best_color:
                return option
        return None


class RefusedError(RuntimeError):
    """The model declined to answer this screenshot."""


class KahootSolver:
    def __init__(
        self,
        client: anthropic.Anthropic | None = None,
        model: str = MODEL,
        effort: str = "low",
    ):
        # Credentials come from the environment (ANTHROPIC_API_KEY or an
        # `ant auth login` profile) - never write a key into the code.
        self.client = client or anthropic.Anthropic()
        self.model = model
        # Kahoot gives you about 20 seconds, so we default to "low" effort:
        # faster answers, slightly less thinking. Try "medium"/"high" in the
        # experiments and compare accuracy vs. speed.
        self.effort = effort

    def solve(self, png_bytes: bytes) -> KahootReading:
        image_b64 = base64.standard_b64encode(png_bytes).decode("ascii")
        response = self.client.beta.messages.parse(
            model=self.model,
            max_tokens=4000,
            system=SYSTEM_PROMPT,
            output_config={"effort": self.effort},
            output_format=KahootReading,
            # If the main model ever declines a request, the API retries it
            # on a recommended fallback model instead of failing.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": image_b64,
                            },
                        },
                        {"type": "text", "text": "Which answer is correct?"},
                    ],
                }
            ],
        )
        if response.stop_reason == "refusal":
            raise RefusedError("The model declined to answer this screenshot.")
        if response.parsed_output is None:
            raise RuntimeError(f"No structured answer (stop_reason={response.stop_reason}).")
        return response.parsed_output
