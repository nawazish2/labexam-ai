"""Database Management Systems lab: two SQL questions on two schemas, and a program on
functional dependencies (closures and keys, from normalisation).

An SQL test's input is the script that creates and fills the tables, so each hidden test is its
own database: a query that only works on the sample data fails the others."""

import random

from app.practicals import Paper, Question, Version

FIRST = [
    "Aarav",
    "Diya",
    "Kabir",
    "Isha",
    "Rohan",
    "Tara",
    "Veer",
    "Anika",
    "Kiran",
    "Meera",
    "Arjun",
    "Sana",
    "Dev",
    "Nisha",
    "Yash",
    "Pooja",
    "Neel",
    "Riya",
    "Om",
    "Zara",
]
DEPARTMENTS = [
    ("Accounts", "Delhi"),
    ("Design", "Pune"),
    ("HR", "Delhi"),
    ("Research", "Bengaluru"),
    ("Sales", "Mumbai"),
    ("Support", "Pune"),
    ("Testing", "Chandigarh"),
    ("Training", "Mumbai"),
]

COMPANY_SCHEMA = (
    "The database (SQLite) has two tables:\n"
    "  dept(dept_id INTEGER PRIMARY KEY, name TEXT, city TEXT)\n"
    "  emp(emp_id INTEGER PRIMARY KEY, name TEXT, dept_id INTEGER, salary INTEGER, "
    "manager_id INTEGER)\n"
    "emp.dept_id refers to dept, and emp.manager_id to another employee (NULL for none). "
    "Employee and department names are unique.\n\n"
)


def company(seed: int, departments: int, employees: int, empty_department: bool = True) -> str:
    rng = random.Random(seed)
    chosen = rng.sample(DEPARTMENTS, departments)
    lines = [
        "CREATE TABLE dept(dept_id INTEGER PRIMARY KEY, name TEXT, city TEXT);",
        "CREATE TABLE emp(emp_id INTEGER PRIMARY KEY, name TEXT, dept_id INTEGER, "
        "salary INTEGER, manager_id INTEGER);",
    ]
    for i, (name, city) in enumerate(chosen, start=1):
        lines.append(f"INSERT INTO dept VALUES ({i}, '{name}', '{city}');")
    # The last department may stay empty, for the LEFT JOIN questions
    staffed = departments - 1 if empty_department and departments > 1 else departments
    names = rng.sample(FIRST, min(employees, len(FIRST)))
    names += [f"{rng.choice(FIRST)} {i}" for i in range(employees - len(names))]
    for i, name in enumerate(names, start=1):
        manager = rng.randint(1, i - 1) if i > 1 and rng.random() < 0.8 else None
        lines.append(
            f"INSERT INTO emp VALUES ({i}, '{name}', {rng.randint(1, staffed)}, "
            f"{rng.randint(25, 150) * 1000}, {manager if manager else 'NULL'});"
        )
    return "\n".join(lines) + "\n"


COMPANY_SAMPLE = """CREATE TABLE dept(dept_id INTEGER PRIMARY KEY, name TEXT, city TEXT);
CREATE TABLE emp(emp_id INTEGER PRIMARY KEY, name TEXT, dept_id INTEGER, salary INTEGER, manager_id INTEGER);
INSERT INTO dept VALUES (1, 'Sales', 'Mumbai'), (2, 'Research', 'Pune'), (3, 'HR', 'Mumbai');
INSERT INTO emp VALUES (1, 'Asha', 2, 90000, NULL), (2, 'Ravi', 1, 50000, 1), (3, 'Meena', 2, 60000, 1),
  (4, 'Imran', 1, 45000, 2);
"""


def company_inputs(seed: int) -> list[str]:
    return [
        COMPANY_SAMPLE,
        company(seed, 3, 6),
        company(seed + 1, 5, 14),
        company(seed + 2, 8, 30),
        company(seed + 3, 2, 5, empty_department=False),
        company(seed + 4, 6, 20),
    ]


COMPANY = Question(
    title="SQL: joins and grouping",
    language="sql",
    fallbacks=[
        (
            "Why does your query use that kind of join? What rows would another join lose or add?",
            "Explains inner versus left join: which rows have no match and whether they must show.",
        ),
        (
            "Which rows does your GROUP BY make, and what does the aggregate work out for each?",
            "Says one group per department or city, and what COUNT, SUM or AVG adds up within it.",
        ),
    ],
    versions=[
        Version(
            title="Employees in each department",
            statement=(
                COMPANY_SCHEMA
                + "Write one query that lists every department's name and its number of "
                "employees, departments with no employees included with 0, ordered by "
                "department name."
            ),
            solution="""SELECT d.name, COUNT(e.emp_id)
FROM dept d LEFT JOIN emp e ON e.dept_id = d.dept_id
GROUP BY d.dept_id, d.name
ORDER BY d.name;
""",
            inputs=company_inputs(401),
            viva_inputs=[company(406, 3, 4), company(407, 4, 8)],
        ),
        Version(
            title="Paid above their department's average",
            statement=(
                COMPANY_SCHEMA
                + "Write one query that lists the names of the employees who earn more than the "
                "average salary of their own department, ordered by name."
            ),
            solution="""SELECT e.name
FROM emp e
WHERE e.salary > (SELECT AVG(x.salary) FROM emp x WHERE x.dept_id = e.dept_id)
ORDER BY e.name;
""",
            inputs=company_inputs(411),
            viva_inputs=[company(416, 3, 4), company(417, 4, 8)],
        ),
        Version(
            title="Department with the biggest salary bill",
            statement=(
                COMPANY_SCHEMA
                + "Write one query that finds the department (or departments, if several tie) "
                "with the highest total salary: its name and that total, ordered by name."
            ),
            solution="""SELECT d.name, SUM(e.salary) AS total
FROM dept d JOIN emp e ON e.dept_id = d.dept_id
GROUP BY d.dept_id, d.name
HAVING SUM(e.salary) = (SELECT MAX(t) FROM (SELECT SUM(salary) AS t FROM emp GROUP BY dept_id))
ORDER BY d.name;
""",
            inputs=company_inputs(421),
            viva_inputs=[company(426, 3, 4), company(427, 4, 8)],
        ),
        Version(
            title="Employees and their managers",
            statement=(
                COMPANY_SCHEMA
                + "Write one query that lists every employee's name with the name of their "
                "manager (NULL for an employee with no manager), ordered by employee name."
            ),
            solution="""SELECT e.name, m.name
FROM emp e LEFT JOIN emp m ON m.emp_id = e.manager_id
ORDER BY e.name;
""",
            inputs=company_inputs(431),
            viva_inputs=[company(436, 3, 4), company(437, 4, 8)],
        ),
        Version(
            title="Salary bill by city",
            statement=(
                COMPANY_SCHEMA
                + "Write one query that lists each city that has employees, with the number of "
                "employees and the total salary of the employees working there, ordered by the "
                "total from highest to lowest, then by city."
            ),
            solution="""SELECT d.city, COUNT(*), SUM(e.salary) AS total
FROM dept d JOIN emp e ON e.dept_id = d.dept_id
GROUP BY d.city
ORDER BY total DESC, d.city;
""",
            inputs=company_inputs(441),
            viva_inputs=[company(446, 3, 4), company(447, 4, 8)],
        ),
    ],
)


COLLEGE_SCHEMA = (
    "The database (SQLite) has three tables:\n"
    "  student(roll TEXT PRIMARY KEY, name TEXT, branch TEXT)\n"
    "  course(code TEXT PRIMARY KEY, title TEXT, credits INTEGER)\n"
    "  enrolment(roll TEXT, code TEXT, grade_points INTEGER, PRIMARY KEY (roll, code))\n"
    "enrolment links a student to a course they took, with grade points from 0 to 10.\n\n"
)
COURSES = [
    ("CS301", "Operating Systems", 4),
    ("CS302", "Computer Networks", 4),
    ("CS303", "DBMS", 4),
    ("CS304", "Software Engineering", 3),
    ("CS305", "Compilers", 4),
    ("HS301", "Economics", 2),
    ("CS306", "Machine Learning", 3),
    ("MA301", "Statistics", 3),
]
BRANCHES = ["CSE", "IT", "ECE", "AIML"]


def college(seed: int, students: int, courses: int, keen: float = 0.6) -> str:
    rng = random.Random(seed)
    chosen = rng.sample(COURSES, courses)
    lines = [
        "CREATE TABLE student(roll TEXT PRIMARY KEY, name TEXT, branch TEXT);",
        "CREATE TABLE course(code TEXT PRIMARY KEY, title TEXT, credits INTEGER);",
        "CREATE TABLE enrolment(roll TEXT, code TEXT, grade_points INTEGER, "
        "PRIMARY KEY (roll, code));",
    ]
    for code, title, credits in chosen:
        lines.append(f"INSERT INTO course VALUES ('{code}', '{title}', {credits});")
    for i in range(students):
        roll = f"23{rng.randint(10, 99)}{i:03d}"
        lines.append(
            f"INSERT INTO student VALUES ('{roll}', '{rng.choice(FIRST)}', '{rng.choice(BRANCHES)}');"
        )
        # Some students take nearly everything, some nothing
        chance = rng.choice([0, keen, keen, 0.95])
        for code, _, _ in chosen:
            if rng.random() < chance:
                lines.append(
                    f"INSERT INTO enrolment VALUES ('{roll}', '{code}', {rng.randint(0, 10)});"
                )
    return "\n".join(lines) + "\n"


COLLEGE_SAMPLE = """CREATE TABLE student(roll TEXT PRIMARY KEY, name TEXT, branch TEXT);
CREATE TABLE course(code TEXT PRIMARY KEY, title TEXT, credits INTEGER);
CREATE TABLE enrolment(roll TEXT, code TEXT, grade_points INTEGER, PRIMARY KEY (roll, code));
INSERT INTO student VALUES ('2301', 'Asha', 'CSE'), ('2302', 'Ravi', 'IT'), ('2303', 'Meena', 'CSE');
INSERT INTO course VALUES ('CS301', 'Operating Systems', 4), ('CS304', 'Software Engineering', 3);
INSERT INTO enrolment VALUES ('2301', 'CS301', 9), ('2301', 'CS304', 8), ('2302', 'CS301', 6);
"""


def college_inputs(seed: int) -> list[str]:
    return [
        COLLEGE_SAMPLE,
        college(seed, 4, 3),
        college(seed + 1, 8, 5),
        college(seed + 2, 15, 8),
        college(seed + 3, 6, 4, keen=0.9),
        college(seed + 4, 12, 6),
    ]


COLLEGE = Question(
    title="SQL: subqueries and aggregates",
    language="sql",
    fallbacks=[
        (
            "Could your subquery be written as a join instead? What would change?",
            "Shows the join version and says what it does with duplicates or missing rows.",
        ),
        (
            "What is the difference between WHERE and HAVING in a query like yours?",
            "WHERE filters rows before grouping; HAVING filters the groups after the aggregates.",
        ),
    ],
    versions=[
        Version(
            title="Students who took no course",
            statement=(
                COLLEGE_SCHEMA
                + "Write one query that lists the roll number and name of every student who "
                "isn't enrolled in any course, ordered by roll number."
            ),
            solution="""SELECT s.roll, s.name
FROM student s
WHERE NOT EXISTS (SELECT 1 FROM enrolment e WHERE e.roll = s.roll)
ORDER BY s.roll;
""",
            inputs=college_inputs(501),
            viva_inputs=[college(506, 3, 2), college(507, 5, 3)],
        ),
        Version(
            title="Popular courses",
            statement=(
                COLLEGE_SCHEMA
                + "Write one query that lists, for each course with at least two students, its "
                "title, the number of students and the highest grade points, ordered by title."
            ),
            solution="""SELECT c.title, COUNT(*), MAX(e.grade_points)
FROM course c JOIN enrolment e ON e.code = c.code
GROUP BY c.code, c.title
HAVING COUNT(*) >= 2
ORDER BY c.title;
""",
            inputs=college_inputs(511),
            viva_inputs=[college(516, 3, 2), college(517, 5, 3)],
        ),
        Version(
            title="Credits taken by each student",
            statement=(
                COLLEGE_SCHEMA
                + "Write one query that lists each student who takes at least one course: roll "
                "number, name and the total credits of their courses, ordered by total credits "
                "from highest to lowest, then by roll number."
            ),
            solution="""SELECT s.roll, s.name, SUM(c.credits) AS total
FROM student s
JOIN enrolment e ON e.roll = s.roll
JOIN course c ON c.code = e.code
GROUP BY s.roll, s.name
ORDER BY total DESC, s.roll;
""",
            inputs=college_inputs(521),
            viva_inputs=[college(526, 3, 2), college(527, 5, 3)],
        ),
        Version(
            title="Students who took every core course",
            statement=(
                COLLEGE_SCHEMA
                + "A core course has 4 credits or more. Write one query that lists the roll "
                "number and name of every student enrolled in every core course, ordered by "
                "roll number. (This is relational division.)"
            ),
            solution="""SELECT s.roll, s.name
FROM student s
WHERE NOT EXISTS (
  SELECT 1 FROM course c
  WHERE c.credits >= 4
    AND NOT EXISTS (SELECT 1 FROM enrolment e WHERE e.roll = s.roll AND e.code = c.code)
)
ORDER BY s.roll;
""",
            inputs=college_inputs(531),
            viva_inputs=[college(536, 3, 2, keen=0.9), college(537, 5, 3, keen=0.9)],
        ),
        Version(
            title="SGPA of each student",
            statement=(
                COLLEGE_SCHEMA
                + "A student's SGPA is the credit-weighted average of their grade points: the "
                "sum of credits × grade points over their courses, divided by the sum of their "
                "credits. Write one query that lists each student who takes at least one course: "
                "roll number, name and SGPA rounded to 2 decimals, ordered by SGPA from highest "
                "to lowest, then by roll number."
            ),
            solution="""SELECT s.roll, s.name,
       ROUND(SUM(c.credits * e.grade_points) * 1.0 / SUM(c.credits), 2) AS sgpa
FROM student s
JOIN enrolment e ON e.roll = s.roll
JOIN course c ON c.code = e.code
GROUP BY s.roll, s.name
ORDER BY sgpa DESC, s.roll;
""",
            inputs=college_inputs(541),
            viva_inputs=[college(546, 3, 2), college(547, 5, 3)],
        ),
    ],
)


def fds(seed: int, attributes: int, count: int, queries: list[str] | int = 0) -> str:
    """A relation's attributes, some functional dependencies, then queries if any."""
    rng = random.Random(seed)
    letters = "ABCDEFGH"[:attributes]
    lines = [letters, str(count)]
    for _ in range(count):
        left = "".join(sorted(rng.sample(letters, rng.choice([1, 1, 2]))))
        right = "".join(
            sorted(rng.sample([x for x in letters if x not in left], rng.choice([1, 1, 2])))
        )
        lines.append(f"{left}->{right}")
    if isinstance(queries, int):
        queries = ["".join(sorted(rng.sample(letters, rng.randint(1, 3)))) for _ in range(queries)]
    if queries:
        lines += [str(len(queries)), *queries]
    return "\n".join(lines) + "\n"


FD_INPUT = (
    "Input: the first line has the relation's attributes, single capital letters such as "
    "ABCDE (at most 8); the second line the number m of functional dependencies; then m lines "
    "like AB->C or A->BD"
)
READ_FDS = """attributes = input().strip()
fds = []
for _ in range(int(input())):
    left, right = input().strip().split("->")
    fds.append((set(left), set(right)))


def closure(x):
    result = set(x)
    changed = True
    while changed:
        changed = False
        for left, right in fds:
            if left <= result and not right <= result:
                result |= right
                changed = True
    return result
"""
CANDIDATE_KEYS = """from itertools import combinations


def candidate_keys():
    keys = []
    for size in range(1, len(attributes) + 1):
        for combo in combinations(attributes, size):
            if closure(combo) >= set(attributes) and not any(set(k) <= set(combo) for k in keys):
                keys.append("".join(combo))
    return keys
"""

FUNCTIONAL_DEPENDENCIES = Question(
    title="Functional dependencies",
    fallbacks=[
        (
            "How does your closure loop know when to stop?",
            "It repeats until a full pass over the dependencies adds no new attribute.",
        ),
        (
            "What is the difference between a superkey and a candidate key, using your output?",
            "A superkey's closure is every attribute; a candidate key is a minimal superkey.",
        ),
    ],
    versions=[
        Version(
            title="Attribute closure",
            statement=(
                "Work out the closure X+ of a set of attributes X under a set of functional "
                "dependencies: every attribute X determines.\n\n"
                + FD_INPUT
                + "; then a line q and q lines, each a set of attributes X such as "
                "AC.\n\nOutput: for each X, its closure as letters in alphabetical order."
            ),
            solution=READ_FDS
            + """for _ in range(int(input())):
    print("".join(sorted(closure(input().strip()))))
""",
            inputs=[
                "ABCDE\n3\nA->B\nB->C\nCD->E\n2\nA\nAD\n",
                "AB\n0\n1\nA\n",
                fds(601, 5, 4, 3),
                fds(602, 6, 5, 4),
                fds(603, 7, 6, 4),
                fds(604, 8, 7, 5),
            ],
            viva_inputs=["ABCD\n2\nA->B\nB->C\n1\nA\n", "ABC\n1\nAB->C\n1\nB\n"],
        ),
        Version(
            title="Is it a superkey?",
            statement=(
                "Decide whether each given set of attributes is a superkey of the relation: "
                "whether its closure under the functional dependencies is every attribute.\n\n"
                + FD_INPUT
                + "; then a line q and q lines, each a set of attributes X.\n\n"
                "Output: for each X, its closure in alphabetical order, a space, and YES if X is "
                "a superkey or NO if not."
            ),
            solution=READ_FDS
            + """for _ in range(int(input())):
    x = closure(input().strip())
    print("".join(sorted(x)), "YES" if x >= set(attributes) else "NO")
""",
            inputs=[
                "ABCDE\n3\nA->B\nB->C\nCD->E\n2\nAD\nAB\n",
                "A\n0\n1\nA\n",
                fds(611, 5, 4, 3),
                fds(612, 6, 6, 4),
                fds(613, 7, 7, 4),
                fds(614, 8, 9, 5),
            ],
            viva_inputs=["ABC\n2\nA->B\nB->C\n1\nA\n", "ABCD\n1\nAB->CD\n1\nA\n"],
        ),
        Version(
            title="Candidate keys",
            statement=(
                "Find every candidate key of the relation: each minimal set of attributes whose "
                "closure is every attribute.\n\n"
                + FD_INPUT
                + ".\n\nOutput: each candidate key on its own line with its letters "
                "in alphabetical order, shorter keys first and keys of the same length in "
                "alphabetical order."
            ),
            solution=READ_FDS
            + CANDIDATE_KEYS
            + """for key in candidate_keys():
    print(key)
""",
            inputs=[
                "ABCDE\n3\nA->B\nB->C\nCD->E\n",
                "AB\n0\n",
                "ABC\n3\nA->B\nB->C\nC->A\n",
                fds(621, 5, 4),
                fds(622, 6, 5),
                fds(623, 7, 7),
                fds(624, 8, 8),
            ],
            viva_inputs=["ABC\n1\nA->BC\n", "ABCD\n2\nAB->C\nC->D\n"],
        ),
        Version(
            title="Does a dependency follow?",
            statement=(
                "Decide whether each given functional dependency X->Y follows from the set: it "
                "does exactly when Y is inside the closure of X.\n\n"
                + FD_INPUT
                + "; then a line q and q lines, each a dependency X->Y to check.\n\n"
                "Output: for each, YES if it follows or NO if it doesn't."
            ),
            solution=READ_FDS
            + """for _ in range(int(input())):
    left, right = input().strip().split("->")
    print("YES" if set(right) <= closure(left) else "NO")
""",
            inputs=[
                "ABCDE\n3\nA->B\nB->C\nCD->E\n3\nA->C\nAD->E\nC->A\n",
                "AB\n0\n1\nA->A\n",
                fds(631, 5, 4, ["A->E", "AB->CD", "C->B", "DE->A"]),
                fds(632, 6, 5, ["AB->F", "C->D", "AF->BE", "E->A", "BD->C"]),
                fds(633, 7, 7, ["A->G", "BC->DE", "F->A", "AD->BCF", "G->C"]),
                fds(634, 8, 8, ["AB->H", "C->DG", "EF->A", "H->B", "AD->CEFG", "G->H"]),
            ],
            viva_inputs=["ABC\n2\nA->B\nB->C\n1\nA->C\n", "ABC\n1\nAB->C\n1\nA->C\n"],
        ),
        Version(
            title="Prime and non-prime attributes",
            statement=(
                "An attribute is prime if it belongs to at least one candidate key, and "
                "non-prime otherwise; second normal form is about the non-prime ones. Find "
                "both.\n\n"
                + FD_INPUT
                + '.\n\nOutput: "Prime: " and the prime attributes in alphabetical '
                'order, then on the next line "Non-prime: " and the others in alphabetical '
                'order, or "Non-prime: -" if there are none.'
            ),
            solution=READ_FDS
            + CANDIDATE_KEYS
            + """prime = set("".join(candidate_keys()))
others = [a for a in attributes if a not in prime]
print("Prime:", "".join(sorted(prime)))
print("Non-prime:", "".join(sorted(others)) or "-")
""",
            inputs=[
                "ABCDE\n3\nA->B\nB->C\nCD->E\n",
                "AB\n0\n",
                "ABC\n3\nA->B\nB->C\nC->A\n",
                fds(641, 5, 4),
                fds(642, 6, 5),
                fds(643, 7, 7),
                fds(644, 8, 8),
            ],
            viva_inputs=["ABC\n1\nA->BC\n", "ABCD\n2\nAB->C\nC->D\n"],
        ),
    ],
)

PAPER = Paper(
    subject="DBMS",
    title="DBMS Lab · Practical exam",
    languages=["cpp", "java", "python", "sql"],
    questions=[COMPANY, COLLEGE, FUNCTIONAL_DEPENDENCIES],
    duration_minutes=120,
)
