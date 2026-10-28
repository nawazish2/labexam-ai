# sandbox/

The code sandbox that runs every student program: [go-judge](https://github.com/criyle/go-judge) with GCC, G++, OpenJDK 21 and Python 3 installed, plus numpy, pandas and scikit-learn for the ML labs. The lab uses C++, Java and Python; C comes free with G++.

Each program runs in its own locked-down container inside the sandbox:

- no network (a connection attempt fails with "Network is unreachable")
- only system folders such as `/bin`, `/lib` and `/usr` are visible, read-only, plus an empty working folder (`/etc/passwd` is not even there)
- CPU time, wall time, memory and process limits per run (a fork bomb or an infinite loop is stopped)

Why go-judge instead of Judge0: Judge0 1.13.1 (its latest release) needs cgroup v1, but Docker Desktop on Windows and macOS and current Linux use cgroup v2, where Judge0 fails with "Internal Error". go-judge supports both, and it is one container instead of four.

## Check it works

```bash
docker compose up -d
docker compose exec api python -m app.sandbox
```

You should see `ok` for c, cpp, java, python, sql and ml (the ML libraries loading and reading a data file). The backend talks to the sandbox through `backend/app/sandbox.py`.

## Adding a language

Install the compiler in `Dockerfile`, then add an entry to `LANGUAGES` in `backend/app/sandbox.py` and a hello program to `HELLO` so CI checks it.

## SQL notes

- DBMS labs use SQLite through Python's built-in `sqlite3`, so the image needs nothing extra. `backend/app/sql_runner.py` is copied in next to the student's `main.sql`.
- Each test's input is the SQL that creates and fills the tables, and every run starts from an empty database in memory.
- The runner prints the rows of every statement that returns rows, one per line, with values split by ` | ` and NULL written as NULL. Rows are sorted unless the statement has an ORDER BY, so a correct query never fails because of row order.
- A mistake in the query exits with `SQL error: …` on stderr. A broken test database says so instead, because that one is the teacher's to fix.

## ML notes

- numpy, pandas and scikit-learn come from Debian's packages, compiled to bytecode at install time. The sandbox's file system is read-only, so libraries without their `.pyc` files would be compiled again on every run.
- `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS` and `MKL_NUM_THREADS` are 1, so numpy doesn't start a thread per core and pass the process limit, and `JOBLIB_MULTIPROCESSING=0` keeps scikit-learn in one process (there is no shared memory for workers).
- Loading pandas and scikit-learn takes about 1.5 s of CPU and 100 MB, so ML problems want limits of about 5 s and 512 MB.
- A problem's data files are uploaded to go-judge's file store once per batch and copied in next to the program on every run, then deleted.

## Java notes

- Students can name their class anything. The backend names the file after the public class and starts the class that has `main()`, and a `package` line works too.
- The JVM gets 64 MB on top of the problem's memory limit (the heap itself is capped at the limit with `-Xmx`), twice the time limit, and more threads. Running out of heap is reported as "Memory Limit Exceeded".
- `javac` writes one `.class` file per class, so the compile step packs them into `main.jar`.

## Safety

The sandbox runs in privileged mode (go-judge needs it to build a container per program) and has no login. `docker-compose.yml` binds it to 127.0.0.1 only. Never publish its port on the Wi-Fi; only the backend talks to it.
