# KahootAI

A school project: **can an AI find the right answer in a Kahoot quiz just by
watching the screen?**

The program takes a screenshot of the screen every second. When the screen
changes (a new question appears), it sends the screenshot to an AI model
(Claude, by Anthropic), using your normal Claude plan through Claude Code.
The model reads the question and the four coloured
answer tiles and says which one it thinks is correct and how sure it is. The
answer appears in the terminal in the matching colour and shape, and is saved
to a CSV file so we can measure accuracy afterwards.

```
[14:02:11] new screen detected, asking Claude ...

  Q: What is the capital of Switzerland?
    ▲ triangle  Zurich
    ◆ diamond   Geneva
  → ● circle    Bern
    ■ square    Basel

    ANSWER: ● CIRCLE - Bern     confidence 95%, 3.1s
  why: Bern is the federal city and seat of government.
```

> **Fair play:** use this on quizzes you host yourself, practice quizzes, or
> with your teacher's permission. The goal is to study how well AI can read
> and answer questions, not to win games you were meant to play yourself.

## How it works

```
 screen ──► screenshot ──► changed? ──no──► wait 1s
 (mss)       every 1s        │
                             yes
                             ▼
                   shrink + PNG encode
                             ▼
              Claude (vision + structured output)
                             ▼
     { question, options[colour,text], best_color, confidence }
                             ▼
              coloured answer in terminal + results.csv
```

| File | What it does |
|---|---|
| `kahoot_ai/capture.py` | "Screen recording": screenshots with `mss`, and a change detector that compares small grayscale thumbnails so the timer or mouse don't trigger new requests |
| `kahoot_ai/solver.py` | Sends the image to Claude and forces a JSON reply that matches the `KahootReading` schema (structured outputs). `ClaudeCodeSolver` runs `claude -p` (your plan); `KahootSolver` uses the API |
| `kahoot_ai/log.py` | Writes every answer to `results/<session>/results.csv` and computes accuracy |
| `kahoot_ai/__main__.py` | Command line: `watch`, `solve`, `evaluate` |
| `samples/make_sample.py` | Draws a fake question screen for testing without a live game |
| `docs/project_report.md` | Template for the written part of the school project |

## Setup on Windows (uses your normal Claude plan, no API credits)

By default the program talks to Claude through **Claude Code**, Anthropic's
command line app. Claude Code signs in with your normal Claude account, so each
question counts against your plan's usage limits, like a chat message, and
costs no API credits. You need a paid plan that includes Claude Code (Pro or
Max). The free plan doesn't include it.

Open **PowerShell** and run these steps once:

**1. Install Python and Git** (or download them from python.org and git-scm.com;
if you use the Python installer, tick "Add python.exe to PATH"):

```powershell
winget install Python.Python.3.13 Git.Git
```

**2. Install Claude Code:**

```powershell
irm https://claude.ai/install.ps1 | iex
```

Close PowerShell and open a new window so the new commands are found.

**3. Log in to Claude Code with your Claude account.** Run `claude`, choose
"Claude account with subscription" and log in in the browser. Then type
`/exit`.

```powershell
claude
```

**4. Download the project and install it:**

```powershell
git clone -b claude/kind-gauss-qs3sv3 https://github.com/lennygujer/KahootAI.git
```

```powershell
cd KahootAI
```

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell says running scripts is disabled, run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and try again.

```powershell
pip install -r requirements.txt
```

**Important:** do not set an `ANTHROPIC_API_KEY` environment variable. If one is set,
Claude Code uses the key and bills API credits instead of your plan. Check with
`echo $env:ANTHROPIC_API_KEY`; it should print nothing.

Each new PowerShell window: `cd KahootAI` and `.venv\Scripts\Activate.ps1`
before running the commands below.

### Alternative: Claude API (uses credits)

`--backend api` calls the Claude API directly with the Python SDK. That needs
API credits and an API key from the [Claude Console](https://console.anthropic.com/)
(`$env:ANTHROPIC_API_KEY="..."`). It skips starting Claude Code, so it can be a
bit faster.

On macOS/Linux the steps are the same, with `source .venv/bin/activate`. On
macOS you also have to allow screen recording for your terminal once
(System Settings → Privacy & Security → Screen Recording).

## Usage

**1. Test with a sample screenshot (no game needed):**

```bash
python samples/make_sample.py
```

```bash
python -m kahoot_ai solve samples/sample_question.png
```

**2. Live during a quiz:** open the Kahoot game in a browser window, then run

```bash
python -m kahoot_ai watch --save-frames
```

Useful options:

- `--region 0,0,1280,720` – only record part of the screen (left,top,width,height). Faster and cheaper.
- `--monitor 2` – record a second screen.
- `--interval 0.5` – take screenshots more often.
- `--threshold 0.05` – react to smaller changes (lower = more sensitive).
- `--effort medium` – let the model think more (slower, maybe more accurate). Default is `low` because Kahoot only gives you ~20 seconds.
- `--model sonnet` – choose the model (`sonnet` is fast, `opus` is the strongest). Default: your Claude Code default.
- `--backend api` – use the Claude API instead of your Claude plan (see above).

**3. Evaluate:** after the quiz, open `results/<session>/results.csv`, fill in
the `correct_color` column (red/blue/yellow/green) with the answers Kahoot
revealed, then:

```bash
python -m kahoot_ai evaluate results/<session>/results.csv
```

```
Questions answered : 15
Graded (filled in) : 15
Correct            : 13  ->  accuracy 87%
Average confidence : 82%
Average time       : 3.4s
```

## Ideas for experiments

- **Speed vs. accuracy:** run the same quiz screenshots with `--effort low`,
  `medium` and `high` (`solve` accepts many images at once) and compare.
- **Confidence calibration:** are answers with 90 % confidence really right
  90 % of the time?
- **Question types:** general knowledge vs. maths vs. questions about your
  own class (the AI can't know those!). Pictures in questions?
- **Languages:** does it work as well for German/French quizzes?
- **Cost:** count how many requests a whole quiz needs and estimate the price.

## Tests

```bash
python -m pytest -q
```

The tests don't need an API key or a screen; the AI is replaced by a fake.
