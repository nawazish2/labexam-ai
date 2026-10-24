# Future scope: other branches and beyond

As of 24 Oct 2026. Nothing here is in the 15 Nov build, which covers C++, Java and Python labs. This page feeds the report's future-scope chapter and answers the viva question "can other departments use it?"

## What already carries over

Three of the four parts don't care which subject the lab is:

- **Unique question per student.** The LLM makes variants of any base problem the teacher writes, and the teacher approves them.
- **Viva on the student's own work.** The LLM asks about whatever the student submitted.
- **Copy checker.** JPlag supports C, C++, Java, Python, C#, Kotlin, Go, Rust, Scala, Swift, R and more.

Only the **hidden tests** depend on the subject, because the sandbox needs a compiler or interpreter for it. Adding a language is one line in `sandbox/Dockerfile` and one entry in `backend/app/sandbox.py` (see `sandbox/README.md`).

## By branch

| Branch | Lab work that fits | What it would need |
| --- | --- | --- |
| CSE, IT, BCA, MCA | Programming in C, C++, Java and Python, data structures, DBMS (SQL), OS (shell scripts) | Programming labs work today. SQL: run the student's queries on a throwaway SQLite or PostgreSQL database in the sandbox and compare the result table. Shell: bash is already in the sandbox. |
| ECE | Embedded C, digital design in Verilog or VHDL, signal processing in MATLAB | Verilog through Icarus Verilog, with the teacher's testbench as the hidden test. MATLAB-style scripts through GNU Octave. Embedded C tested as plain C functions on simulated inputs; real boards stay manual. |
| EE | Circuits, control systems and power system calculations in MATLAB | Octave or Python (NumPy, SciPy, python-control) scripts, checked on numeric output within a tolerance. Simulink models can't run without a MATLAB licence, so they stay manual. |
| Mechanical, Civil | Numerical methods, thermodynamics, structural analysis, surveying and estimation calculations | Numeric problems in Python or Octave with tolerance checks. Variants come naturally: each student gets different loads, spans, dimensions or readings. CAD drawings don't fit. |

The one new piece for engineering branches is a **numeric checker** that accepts answers within a tolerance (for example ±0.5%) and in the expected units, instead of comparing text exactly.

## Labs with no code

The viva works on its own. For a physics, circuits, chemistry or workshop practical, each student gets different values (a different resistor, load or concentration), records their readings, and uploads the observation table and calculations. The viva then asks about their own readings and how they got their result, and the teacher still checks the hands-on work. This is the general idea behind the project: **a unique task, then a viva on your own work**.

## How a college would use it

1. The lab in-charge runs `docker compose up` on one machine in the lab, with any OS that runs Docker.
2. Students open that machine's address in a browser on the lab network. Nothing is installed on student PCs.
3. The local LLM and speech-to-text need about 16 GB of RAM, or a GPU, on that machine. A department can instead run them once on a shared server for all its labs.
4. Each department keeps its own problem bank, and the teacher still signs off every mark.

## Other options

- **Language packs:** one sandbox image per department (a CS pack, an ECE pack with Icarus Verilog and Octave), so each image stays small.
- **College login and gradebook:** connect to Moodle or another LMS through LTI 1.3, so students sign in with college accounts and marks go straight to the gradebook.
- **Shared problem banks:** departments, or several colleges, share reviewed base problems and variants.
- **Viva in Hindi or Punjabi:** Whisper already transcribes both, and with a multilingual LLM for the questions, students could answer in the language they think in.
- **Typed viva:** for students who can't speak or are in a noisy lab.
- **Hosted version:** one server for many colleges, each college's data kept separate.
