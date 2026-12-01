# Screenshots

Every screen of LabExam AI, for the report (issue #30). `desktop/` is a 1440-wide laptop window and `phone/` a 390-wide phone at 2x. Each image is the whole page, top to bottom. Some steps (running the samples, the hand-in dialog, the viva) happen once in one browser, so they exist only on the laptop.

## Retaking them

```bash
docker compose exec api python -m app.practicals load      # once
docker compose exec api python -m app.demo prepare         # the demo exam they show
cd frontend && bun run screenshots                         # about 3 minutes
```

The script is [frontend/e2e/screenshots.ts](../../frontend/e2e/screenshots.ts). It leaves the demo exam and the five papers as they were: for the student's screens it makes its own exam, "DBMS Lab · Practical exam (screenshots)", from the DBMS paper's three questions and seats the demo student (9990001) alone.

**Before they go in the report, retake them on the Mac.** This set was taken on a cloud machine without the real models, so:

- **No AI-code detector hints.** The model files weren't there, so no score or flag shows on Live, Results or one student's page. On the Mac (model in `detector/model/`) they show up.
- **The viva questions came from a stand-in for Qwen.** Every student was asked the same two general questions ("Walk me through your answer step by step…", "How would you change your answer if the input could also be empty?"), and the scores came from a simple stand-in too. Real Qwen asks about the student's own code. The third question (predict the output) is real: the sandbox ran the student's code on an input they hadn't seen.
- **No spoken answer.** Whisper wasn't there, so every answer was typed.

## What each one shows

| # | Screen | Who |
| --- | --- | --- |
| 01 | Landing page | Anyone |
| 02, 03 | Sign in (teacher with email, student with roll number) | Anyone |
| 10 | Home: the exam running now, what is waiting, whether each part of the system runs | Teacher |
| 11 | Exams list | Teacher |
| 12 | New exam | Teacher |
| 13 | Exam setup: questions, languages, seat plan | Teacher |
| 14, 15 | Problems list, new problem | Teacher |
| 16, 17 | A code problem and an SQL problem, with tests and the solution check | Teacher |
| 18 | A problem's versions (variants) | Teacher |
| 19 | Students, imported from a CSV | Teacher |
| 20 | My exams | Student |
| 21 | Waiting room before the teacher starts | Student |
| 22, 26 | Live desk, Room view: before the student arrives, then while they write | Teacher |
| 23 | The exam paper, Q1 (SQL) with its tables and sample data | Student |
| 24 | Q1 after running it on the sample data | Student |
| 25 | Q2 and Q3 (Q3 is answered in Python) | Student |
| 27, 28 | Handing in the paper; handed in, hidden tests running | Student |
| 29 | Viva questions ready | Student |
| 40 to 43 | The viva: one question at a time next to the student's own code | Student |
| 44 | Done | Student |
| 30 | Results of the demo exam: suggested marks, ready to confirm | Teacher |
| 31, 32 | One student: an honest student, and the student who copied (viva 0) | Teacher |
| 33 | Copy check: Aarav and Sana's answers side by side, 100% alike | Teacher |
| 34 | Live desk after the demo exam ended | Teacher |
| 45 | One student on the DBMS exam: three answers, hidden tests, viva | Teacher |
| 46, 47 | My marks, after the teacher's sign-off | Student |

The demo exam's students are made up (`python -m app.demo prepare`): Aarav is honest, Sana copied Aarav's code with the names changed, Kabir ran out of time on Q3, Meera pasted, and Rohan left the window.
