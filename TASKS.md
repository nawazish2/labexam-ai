# Auth and grading (issues #10 and #8)

Plan: scratchpad `auth-grading/plan.html`. All five decisions kept as proposed.

- [x] Dependencies (PyJWT, pwdlib) and `secret_key` setting
- [x] Models and Alembic migration (problems, test_cases, submissions, judge_results, jobs)
- [x] `security.py` and `api/auth.py` (login, logout, me, role guards)
- [x] `SandboxClient.run_tests` (compile once)
- [x] `grading.py`, `api/problems.py`, `api/submissions.py`
- [x] `seed.py`
- [x] Backend tests (auth, grading, access rules)
- [x] Frontend: api client, sign-in, route guard, student submit and result
- [x] Run: pytest, ruff, `bun run build`, `bun run lint`, then sign in and grade in the running stack
- [x] Resume grading jobs cut off by an API restart
- [x] Sign out on any 401 from the API
