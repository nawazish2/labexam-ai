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

# Teacher problems and tests (issue #9)

Plan: scratchpad `problems-9/plan.html`. All four decisions kept as proposed.

- [x] `api/problem_admin.py`: list, create, read, change, delete problems; add, change, delete tests; lock after first submission
- [x] Register the router in `main.py`
- [x] Backend tests (guard, ranges, lock, hidden-test privacy)
- [x] Frontend: `apiPatch`/`apiDelete`, problem list on the teacher dashboard, `ProblemEditor` page and route
- [x] Run: pytest, ruff, `bun run build`, `bun run lint`, then add a problem and tests in the browser
