# LabExam AI Build Plan

Last updated 7 Nov 2026 · Owner: Nawazish Khan

> **Solo build (7 Nov 2026).** Nawazish builds everything alone; Sharanjit and Shreya are not building. Every task below is owned by Nawazish. The due dates came from the two-person plan and are not binding; the real submission date is not set yet. Work goes in order of dependency, not by date. The exam core, variants, viva, copy checker and detector hook are already built; what is left is training the detector on Kaggle (PR #57), the fallback drills (#26), the trial, the backup video and the report.

## Summary

Everything is done by 15 Nov 2026: three one-week sprints after a 3 day setup, feature freeze on 10 Nov, a team trial on 11 Nov, and the report by 14 Nov. That is tight for two people, so Claude writes most of the code while you review and test it, and each part is built at its simplest working version and the copy checker uses JPlag instead of custom code.

- **Build order stays:** sandbox and grading, then problem variants, then detector, then viva. Detector data is prepared in sprint 1 so it is ready when the build reaches it.
- **Done means:** a live demo of the full flow, a detector with F1 against MOSS, a team trial (about 15 sessions on different laptops, including planted AI-code and copy cases), and the final report (Claude writes it from your collected material).
- **Rule for every sprint:** something runs end to end by Sunday, even if rough. Never leave integration to the last days.

## Setup (24 to 26 Oct)

Finish these before writing any feature code. Nawazish owns steps 1 to 6; both of you do step 7 on your own laptops.

1. **Repo:** create one GitHub repo `labexam-ai` and add Sharanjit as a collaborator. Use a monorepo layout:
   - `backend/` (FastAPI), `frontend/` (Vite + React), `detector/` (training notebooks and model code), `sandbox/` (code sandbox image), `docs/` (report drafts, diagrams), `data/` (gitignored, with a README saying where data lives).
2. **Branch rules:** `main` always runs. Each person works on a branch and merges by pull request that one teammate reviews.
3. **Docker and the code sandbox:** install OrbStack on Nawazish's Mac and Docker Desktop with WSL2 on Sharanjit's Windows laptop (steps in the README). Build the go-judge sandbox image, then run a C++, a Java and a Python program through it and confirm the output comes back.
4. **Postgres:** add a Postgres service to one root `docker-compose.yml` beside the sandbox, so `docker compose up` starts everything.
5. **FastAPI skeleton:** a `/health` route, SQLAlchemy plus Alembic for migrations, and a `.env.example`. First tables: users (teacher, student), problems, variants, test cases, exams, submissions, viva sessions.
6. **Frontend skeleton:** `bun create vite` with the React + TypeScript template, then add Tailwind, shadcn/ui, React Router and TanStack Query. Build a login page, and empty teacher and student dashboards that call `/health`.
7. **Each laptop:** check RAM and GPU. Ollama with Qwen2.5-Coder 7B needs about 8 GB RAM; if no laptop can run it, use the 1.5B or 3B model for development and the strongest laptop for the demo. Detector training runs on free Kaggle or Colab GPUs.
8. **Team habits:** one 20 minute call every Monday and Thursday, the [GitHub Issues tracker](https://github.com/nawazish2/labexam-ai/milestones), and a `docs/weekly-log.md` where each person adds three lines per week. The log feeds the report later.

This file is the schedule. How the system is built (stack, architecture, exam flow, design rules, failure handling, data model, how each part works) is in [architecture.md](architecture.md). How the detector is trained and tested is in [detector-training.md](detector-training.md).

## Phases and tracker

Three one-week sprints after a short setup. Each sprint ends in something you can show.

- **Setup, 24 to 26 Oct:** repo, Docker, skeletons, laptops for the trial counted.
- **Sprint 1, 27 Oct to 1 Nov (core exam):** a student logs in, submits code and sees marks. Detector data collected.
- **Sprint 2, 2 to 8 Nov (variants, detector, viva):** each student gets a different question and does a voice viva on their code. Detector numbers in.
- **Sprint 3, 9 to 15 Nov (trial and finish):** freeze on 10 Nov, team trial on 11 Nov, results by 12 Nov, report by 14 Nov, final review on 15 Nov.

**How to track:** every task below is a GitHub issue in one of four [milestones](https://github.com/nawazish2/labexam-ai/milestones), and each milestone page shows a progress bar. The same issues sit on the [project board](https://github.com/users/nawazish2/projects/2): drag yours to In progress when you start it, and a merged pull request moves it to Done. Close it from the pull request that finishes it by writing `Closes #N` in the description; close non-code tasks by hand. In the Monday and Thursday calls, open the current milestone and read the open issues first. A task past its due date that is not done gets moved or cut that same day. You can also tell Claude what is done and it will close the issue.

| Task | Owner | Due | Issue |
| --- | --- | --- | --- |
| Repo, folders, branch rules, collaborators added | Nawazish | 24 Oct | [#1](https://github.com/nawazish2/labexam-ai/issues/1) |
| Docker Compose running the code sandbox and Postgres | Nawazish | 25 Oct | [#2](https://github.com/nawazish2/labexam-ai/issues/2) |
| FastAPI and Vite skeletons talking through /health | Nawazish | 26 Oct | [#3](https://github.com/nawazish2/labexam-ai/issues/3) |
| Laptops checked for Ollama and Whisper, Colab ready | Nawazish | 26 Oct | [#4](https://github.com/nawazish2/labexam-ai/issues/4) |
| Count laptops and browsers available for the trial (2 or 3 besides the server) | Nawazish | 26 Oct | [#5](https://github.com/nawazish2/labexam-ai/issues/5) |
| MOSS account registered for the baseline | Nawazish | 26 Oct | [#6](https://github.com/nawazish2/labexam-ai/issues/6) |
| Datasets downloaded, 10 to 15 lab problems picked | Nawazish | 29 Oct | [#7](https://github.com/nawazish2/labexam-ai/issues/7) |
| Hidden-test grading through the sandbox, marks stored, jobs table with status | Nawazish | 30 Oct | [#8](https://github.com/nawazish2/labexam-ai/issues/8) |
| Teacher pages for problems and tests | Nawazish | 30 Oct | [#9](https://github.com/nawazish2/labexam-ai/issues/9) |
| Login with teacher and student roles | Nawazish | 1 Nov | [#10](https://github.com/nawazish2/labexam-ai/issues/10) |
| Student Monaco editor with integrity logging and 10 second autosave | Nawazish | 1 Nov | [#11](https://github.com/nawazish2/labexam-ai/issues/11) |
| Own AI samples generated, full pipeline run, data card written | Nawazish | 1 Nov | [#12](https://github.com/nawazish2/labexam-ai/issues/12) |
| Architecture and exam-flow diagrams | Nawazish | 1 Nov | [#13](https://github.com/nawazish2/labexam-ai/issues/13) |
| Variant generation with auto-checks | Nawazish | 4 Nov | [#14](https://github.com/nawazish2/labexam-ai/issues/14) |
| Viva prompts and scoring rubric | Nawazish | 4 Nov | [#15](https://github.com/nawazish2/labexam-ai/issues/15) |
| Variant review screen and seat assignment | Nawazish | 5 Nov | [#16](https://github.com/nawazish2/labexam-ai/issues/16) |
| Load test: 30 simultaneous submissions | Nawazish | 5 Nov | [#17](https://github.com/nawazish2/labexam-ai/issues/17) |
| Trial scenarios and results sheet | Nawazish | 6 Nov | [#18](https://github.com/nawazish2/labexam-ai/issues/18) |
| UniXcoder, ModernBERT and Qwen2.5-Coder-1.5B trained, winner calibrated | Nawazish | 7 Nov | [#19](https://github.com/nawazish2/labexam-ai/issues/19) |
| Viva backend: questions, sandbox output check, Whisper, scoring, teacher override, fallback questions, audit log | Nawazish | 8 Nov | [#20](https://github.com/nawazish2/labexam-ai/issues/20) |
| Viva page with typed-answer fallback, teacher result view | Nawazish | 8 Nov | [#21](https://github.com/nawazish2/labexam-ai/issues/21) |
| Server-side deadline, WebSocket timer, auto-submit, resume after refresh | Nawazish | 9 Nov | [#22](https://github.com/nawazish2/labexam-ai/issues/22) |
| Six test sets and baselines evaluated, detector API endpoint | Nawazish | 9 Nov | [#23](https://github.com/nawazish2/labexam-ai/issues/23) |
| Copy checker using JPlag | Nawazish | 10 Nov | [#24](https://github.com/nawazish2/labexam-ai/issues/24) |
| AI-written solutions for the 5 planted sessions | Nawazish | 10 Nov | [#25](https://github.com/nawazish2/labexam-ai/issues/25) |
| Feature freeze, deploy on Nawazish's laptop as the server, audio auto-delete, seed script, test every fallback | Nawazish | 10 Nov | [#26](https://github.com/nawazish2/labexam-ai/issues/26) |
| Team trial: about 15 sessions across 2 or 3 laptops | Nawazish | 11 Nov | [#27](https://github.com/nawazish2/labexam-ai/issues/27) |
| Backup demo video | Nawazish | 12 Nov | [#28](https://github.com/nawazish2/labexam-ai/issues/28) |
| Results: viva catch rate, F1 vs MOSS, variant fairness, load test, feedback | Nawazish | 12 Nov | [#29](https://github.com/nawazish2/labexam-ai/issues/29) |
| Screenshots, trial results sheet, all material in docs/ | Nawazish | 12 Nov | [#30](https://github.com/nawazish2/labexam-ai/issues/30) |
| Final report written by Claude from docs/ | Nawazish | 14 Nov | [#31](https://github.com/nawazish2/labexam-ai/issues/31) |
| Report review, slides, demo rehearsal | Nawazish | 15 Nov | [#32](https://github.com/nawazish2/labexam-ai/issues/32) |

## Who owns what

Nawazish Khan owns every part end to end: architecture, code sandbox, grading, variants, viva, all frontend screens, the dataset, the AI-code detector and baselines, the copy checker, the team trial and the results. Nawazish reviews every report section. Sharanjit Kaur and Shreya Gupta are listed as team members on the report. Both should read the full report and see the demo before the final viva, because examiners usually question every member listed.

## Docs and the final report

Claude writes the final report at the end from what you collect, so during the build you only keep raw material in `docs/`. Report writing starts on 12 Nov, once the trial results are in.

| What | Where | Owner | Keep up |
| --- | --- | --- | --- |
| Weekly log, 3 lines per person | `docs/weekly-log.md` | Nawazish | Every Sunday |
| Diagrams: architecture, exam flow, ER, detector pipeline | HTML sources and PNG exports in `docs/diagrams/`, shown in `docs/architecture.md` | Nawazish | First version 1 Nov, final 10 Nov |
| Papers for the literature survey, 15 to 20 | `docs/references.bib` | Nawazish | By 8 Nov |
| Results: metrics, charts, load test, trial data | `docs/results/` (CSV + PNG) | Nawazish | 5 to 12 Nov |
| Screenshots of every screen | `docs/screenshots/` | Nawazish | 12 Nov |
| Trial scenarios and session results | `docs/trial/` | Nawazish | 11 Nov |

**Review milestones:**

- [ ] 26 Oct: show the synopsis and plan to your guide
- [ ] 1 Nov: core exam demo to your guide
- [ ] 8 Nov: variants, viva and detector numbers shown to your guide
- [ ] 12 Nov: trial results shown to your guide
- [ ] 15 Nov: final report, slides and demo ready

## Minimum demo if time runs short

If sprint 2 slips, cut down to this and still have a complete story. Decide on 5 Nov.

- **Keep:** sandbox grading with hidden tests, a pool of variants (can be pre-generated and approved offline), the trained detector with its F1 vs MOSS table, and a text-based viva (typed answers) on the student's own code.
- **Simplify:** voice becomes optional (Whisper only if it works by 8 Nov); copy checker can use JPlag or a simple token similarity script; seat map can be a random assignment.
- **Trial:** even 6 sessions (2 of each kind) show the idea. Record the screen.
- **Always have:** a backup demo video and a local-only setup (no internet needed) in case the network fails.

## Risks and open questions

| Risk | What to do |
| --- | --- |
| Laptops too weak for Ollama and Whisper | Use smaller models (Qwen2.5-Coder 3B, Whisper small) or the team's strongest laptop |
| LLM variants fail their own tests | The auto-check rejects them; keep the teacher's base problem plus hand-edited variants as backup |
| Not enough AI-written samples | Generate more with several LLMs and prompt styles by 1 Nov; aim for at least 2,000 per class |
| Too few laptops for the trial | Use several browsers or incognito windows per laptop; each one counts as a student session |
| Setup differs between the Mac and Windows | Everything runs in Docker with the same `docker compose up` on both, the repo lives inside WSL2 on Windows, and CI checks the setup on every pull request. If Windows still fails, run the stack on the Mac and call it over the network |

**Open questions for you:**

- [ ] Does your college have a review before 15 Nov? If so, show the latest sprint checkpoint
- [x] Lab languages: C++, Java and Python (C works too). The sandbox runs all four.
- [ ] How many laptops can the team bring for the trial (2 or 3 besides the server is enough)?
