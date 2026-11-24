# The 5-minute demo

One laptop (the Mac) runs everything. The examiner watches two browser windows side by side:
the **teacher** on the left and a **student** on the right. A phone is optional, for the last
step. The pitch is "a unique question for every student, then a viva on their own code", never
"an online exam".

## The day before

Run these once, and again after every rehearsal, so each run starts the same.

```bash
docker compose up -d                                      # wait for three green Running badges on Home
ollama run qwen2.5-coder:7b "hi"                          # loads Qwen into memory, so the first viva is quick
docker compose exec api python -m app.demo remove         # the last rehearsal's demo exam, if any
docker compose exec api python -m app.practicals remove --only dbms --force
docker compose exec api python -m app.practicals load --only dbms
docker compose exec api python -m app.demo prepare        # about 2 minutes: ends with "Ready."
```

`practicals load` needs the DSA paper too (`--only dsa`) if it isn't loaded yet, because
`demo prepare` sets its finished exam on the DSA questions.

`demo prepare` leaves **"DSA Lab · Practical exam (demo)"** finished and waiting for marks.
Six made-up students sat it through the real API:

| Seat | Student | What they did | What the demo shows |
| --- | --- | --- | --- |
| A1 | Aarav Mehta | Right answers to all three questions | Full test marks, a viva he can answer |
| A2 | Diya Sharma | Right answers | |
| A3 | Kabir Singh | Ran out of time on Q3 | 20 / 30 on the hidden tests |
| A4 | Meera Iyer | Pasted whole answers in | A paste hint, never a penalty |
| B2 | Rohan Das | Left the window twice | A "left 2×" hint |
| B3 | Sana Khan | Copied Aarav's code with every name changed | Full test marks, the copy check pairs her with Aarav, and she can't explain the code in the viva (0 on "what does it print") |

Check that it worked: Exams → the demo exam → **Copy check** shows Aarav and Sana at the top.

Then open the windows:

1. **Teacher window**: Chrome, signed in as `teacher@example.com`, on **Exams**. Zoom to 110%.
2. **Student window**: a private window (Cmd+Shift+N) at http://localhost:5173, signed in as
   your own roll number (2323559, seat A1 of the DBMS paper), in the DBMS paper's waiting room. On
   `localhost` the microphone works without https. Click **Test microphone** there once and
   allow it.
3. **Phone** (optional): only if the lab's Wi-Fi https is set up (docs/trial-setup.md). Otherwise
   show My marks in the student window.

Close everything else that could pop up: notifications, other tabs, the terminal.

## The script

Times are a guide. Say the **bold** line; do what follows it.

### 0:00 The problem (30 s)

**"In a lab exam, everyone gets the same question, so answers travel across the room, and
nobody checks whether the student understands the code they hand in. LabExam AI gives every
student their own version of each question, marks it on hidden tests, and then asks them a
short viva on their own code."**

### 0:30 The paper and the seats (45 s)

Teacher window: Exams → **DBMS Lab · Practical exam** → Setup.

- Point at the three questions: two SQL, one Python, like a real practical paper.
- Scroll to **Seating plan**. Click a seat: **"Every seat gets a version of every question, and
  the dashed neighbours all get other versions. Five versions are enough to keep all eight
  neighbours apart."**
- Press **Start the exam**, then open the **Live** tab. It opens on the **Room** view.

### 1:15 The student sits it (1 min)

Student window: the waiting room opens the paper by itself (no refresh).

- **"The question is mine: the student next to me has a different one."**
- On Q1, write the SQL (4 or 5 lines), press **Run on sample data**: the rows come back as a
  table. Glance at Q2 and Q3 (tabs at the top). Leave Q3 empty.
- Teacher window: seat A1 changed to **Writing** on its own. **"The desk updates live."**
- Student window: **Hand in my paper** → confirm. The Handed in page shows each question's
  hidden tests passing within seconds. **"The hidden tests ran in a sandbox; the inputs stay
  hidden."**

Qwen is now writing the viva questions from the code just handed in (30 to 60 s). Use the wait:

### 2:15 A copy, and who wrote it (1 min 15 s)

Teacher window: Exams → **DSA Lab · Practical exam (demo)** → **Copy check**.

- Open the Aarav and Sana pair: the matching lines are highlighted side by side.
  **"Sana renamed every variable. JPlag compares the structure, so the copy is still caught."**
- **"But a match alone doesn't say who copied whom, and it never changes a mark."** Open
  Results → Sana Khan → **Viva transcript**: she answered "I'm not sure" and got 0 on "what
  exactly does your program print". Aarav, on the same code, got 2. **"The viva on their own
  code tells us who wrote it."**
- Back on Results, point at Meera's paste hint (and the AI-code detector's score, if the model
  is installed): **"These are hints for the teacher. Only the hidden tests and the viva give
  marks."**

### 3:30 The viva (50 s)

Student window: **Start my viva**.

- Answer the first question **out loud** (click the microphone, speak for 10 seconds, stop).
  The words appear as text. **"Whisper runs on this laptop; the recording is deleted once it is
  written down."**
- Type short answers to the other two and finish.

### 4:20 The teacher has the final say (40 s)

Teacher window: Exams → DBMS paper → Results → your row → **Mark**.

- The model's viva scores have a reason each. Change one score: a reason is required, and it
  goes in the log.
- **Confirm** with a remark ("Good viva, finish Q3 next time").
- Student window (or phone): **My marks**: the marks per question, the viva feedback, and the
  remark in red pen. **"The student sees marks only after the teacher confirms them."**

**"So: a unique question for every student, hidden tests, and a viva on their own code. The
copy check and the detector only point the teacher at answers worth a look."**

## If something goes wrong

| What | Say, and do |
| --- | --- |
| The viva questions take more than a minute | "If the model is slow or down, the teacher's own questions take over after a minute." They appear by themselves. Carry on. |
| The microphone doesn't record | Type the answer: "Typing is always there as a fallback." |
| The sandbox or a page stalls | Refresh: everything is saved on the server, and the student comes back to the same screen and clock. |
| Anything worse | Play the backup video (#28), from 2:15 on if the live part already ran. |

## Questions the examiner may ask

- **"Can't a student look the answer up?"** They can, but they then have to explain that code
  in the viva, with an input they have never seen. That is the point of the viva.
- **"What if the AI detector is wrong?"** It is only a hint. On real student code (POJ-104) it
  flagged 2.5%, and it never changes a mark: everyone gets the same viva.
- **"Where do the versions come from?"** The teacher writes them, or Qwen drafts them and each
  draft is checked by running its own solution on its own tests; the teacher approves the pool.
  In practice the model drafts few usable versions, so the teacher stays in charge.
- **"Does any code or speech leave the college?"** No. Qwen, Whisper, the detector and JPlag all
  run on the lab server.
- **"Why 5 versions?"** The seat pattern gives the seat to the right the next version and the
  seat behind three on. With 5, all eight neighbours differ.

## Afterwards

Put the DBMS paper back for the next run with the commands in "The day before".
