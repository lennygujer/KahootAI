# Project report: Can AI answer Kahoot quizzes by watching the screen?

*Template – fill in the parts in [brackets].*

## 1. Question

Can a computer program that only "sees" the screen (like a human player) read
a Kahoot question and pick the correct answer? How accurate and how fast is
it, and where does it fail?

**Hypothesis:** [e.g. The AI answers more than 80 % of general-knowledge
questions correctly within 5 seconds, but fails on questions about our own
class or school.]

## 2. Method

### 2.1 Screen recording
The program takes a screenshot every second with the Python library `mss`.
To avoid sending every frame to the AI, each frame is shrunk to a 64×64
grayscale thumbnail and compared with the last one that was sent. Only if the
average pixel difference is above a threshold (8 %) is it treated as a new
screen. [Explain why: cost, speed, the countdown timer changes all the time.]

### 2.2 Artificial intelligence
The screenshot is sent to the large language model Claude (`claude-opus-5-5`),
which can read images ("vision"). With *structured outputs* the model must
answer in a fixed JSON format: is there a question, the question text, the
answer tiles with their colours, the recommended colour, a confidence from 0
to 1 and a short explanation.

### 2.3 Measurement
Each answer is saved to a CSV file with the response time. After the quiz we
fill in which answer was actually correct and compute accuracy.

Setup used: [computer, screen size, region/whole screen, effort level,
number of quizzes, number of questions, topics].

## 3. Results

| Quiz / topic | Questions | Correct | Accuracy | Avg. time | Avg. confidence |
|---|---|---|---|---|---|
| [General knowledge] | | | | | |
| [Maths] | | | | | |
| [Our class] | | | | | |

[Chart: accuracy per effort level, or confidence vs. correctness.]

Interesting mistakes: [screenshot + what the AI said + why it was wrong]

## 4. Discussion

- Where did the AI do well, where badly? Why?
- Were the confidence values honest (calibration)?
- Was it fast enough for Kahoot's time limit?
- Limits: costs per request, internet needed, depends on screen layout,
  can't know local/class-specific facts.

## 5. Ethics

Using such a tool in a real game against classmates would be cheating, and
in a lesson it would skip the learning the quiz is for. We only used it on
quizzes we made ourselves / with the teacher's permission. [Your thoughts:
what does it mean for quizzes and tests if AI can answer them this easily?]

## 6. Conclusion

[Answer the question from section 1. Was the hypothesis right?]

## Sources

- Anthropic Claude API documentation: https://docs.claude.com
- python-mss: https://github.com/BoboTiG/python-mss
- Pillow: https://python-pillow.org
