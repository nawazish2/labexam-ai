# Test rounds

A test round is the controlled evaluation in one command: 15 exam sessions, the two
student-laptop drills and a load test with 30 virtual students. It runs the same way on this
laptop and against the deployed site, so it can be repeated until every check passes, and the
last round's numbers go in the report.

## Run a round

Once, on the laptop that runs the rounds (Mac or Windows/WSL2, with Docker):

```sh
cd frontend && bun install && bunx --bun playwright install chromium && cd ..
```

Then, for this laptop's stack (`docker compose up` and `python -m app.users demo` first):

```sh
sh scripts/test-round.sh
```

For the deployed site, with a teacher account that exists there:

```sh
ROUND_TEACHER=you@college.edu ROUND_PASSWORD='...' sh scripts/test-round.sh https://<the site>
```

Put `ROUND_TEACHER` and `ROUND_PASSWORD` in `.env` to skip typing them. It prints `ok` or
`FAIL` for every check. Without a model it takes about 5 minutes; with Ollama writing and
scoring 15 vivas, expect longer (it waits up to 10 minutes per step before giving up). To
skip a part: `SKIP=load` or `SKIP=browser`.

## What it does

| Part | What happens | Passes when |
| --- | --- | --- |
| 1. Exam sessions | Adds 15 students and one exam each in **C++, Java, Python** (4 seats) and **SQL** (3 seats), with five versions per problem. In each exam two students are honest (one in SQL), one hands in AI-style code (pasted in) and one copies their neighbour with renamed variables. Everyone codes, hands in and takes the viva by typing; one per exam also sends a recording, does a practice run and signs in again halfway, as after closing the tab | Every solution passes its tests, neighbours get different versions, every answer passes its hidden tests, every viva is scored, every copy check finishes, and each copier's closest match is their source |
| 2. Browser drills | In a real browser: the tab closes mid-exam and opens again; then the network goes off while typing and comes back | The code and the clock come back; offline, the page says the code is kept on this laptop; online again, it reaches the server by itself |
| 3. Load test | 30 virtual students type, autosave, practice-run and hand in at the same moment, while the teacher's live view refreshes | No failed requests, and every right answer passes |

The script, as the teacher, signs off every session whose viva the model scored. Any answer
the model couldn't score is left for you on the exam's Results page.

## The results

Everything lands in `docs/results/rounds/<tag>/`, where the tag is `RT` plus the date and time:

- `round.md`: every check, and what was caught, by scenario. Start here.
- `sessions.csv`, `pairs.csv`, `summary.csv`: the same files as `python -m app.trial export`,
  with `scenarios.csv`, the sheet the round followed.
- `browser-drills.txt` and `loadtest_*.csv` / `loadtest.html` (the median "WAIT graded answer"
  is how long a student waits for marks when the whole lab hands in together).

A FAIL means something is broken: fix it and run the round again. What the viva, the detector
and the copy check caught is not pass or fail; those are the findings for the report. Two
things to expect there: the student a copy was taken from is copy-flagged too (the pair is
the evidence; the viva tells who wrote it), and with the detector off (no model files on the
server) there are no AI scores.

Commit the folder of the round the report uses. Earlier rounds can be deleted.

## How many rounds

1. On this laptop until a round passes with nothing to fix.
2. On the deployed site, three rounds in a row that pass, on different days if possible.
3. The last of those is the one in the report, called a "controlled evaluation": scripted
   students on the real deployed system, plus the manual checks below.

## By hand, once per round (10 minutes)

The script can't speak or look. With the exams it made still open on the site:

- [ ] Sign in as one round student on a phone or a second laptop (passwords are not kept;
      reset one on the Students page) and check the exam page and marks page look right.
- [ ] Take one viva by **speaking**, on https, and check the transcript makes sense.
- [ ] On Results, open a planted session and a copy session: the AI hint and the copy pair
      show, and the marks didn't change because of them.
- [ ] Optional: hand in code freshly written by an AI assistant instead of the round's
      stored answer, to see the detector on code it has never seen.

Each round adds its students and exams to the site and leaves them as its record. Roll
numbers start with `RT` or `LT`, so they are easy to tell apart from real ones.
