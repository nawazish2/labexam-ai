"""What the test round (app/rounds.py) asks and answers: two problems with five versions each,
and for every language the answers the round's students hand in and say in their viva.

The code problem is "count and add up the numbers divisible by K", with K different in each
version, so neighbours get different questions. The SQL problem is "students whose total is
at least T". Each language has four answers, written once and reused every round so rounds
compare: two honest ones in different styles, one in the style an AI assistant writes
(docstrings, comments on every step, a helper function), and a copy of the first honest one
with the names, spacing and order changed, as a student copying from a neighbour would.
`{k}` (or `{t}`) is the student's own version's number, so every answer is right and passes
the hidden tests; the checks are about who wrote it, not whether it works.
"""

import re
from dataclasses import dataclass

from app import sql_runner

# K for the original and its four versions; T for the SQL problem's
DIVISORS = [3, 2, 4, 5, 7]
THRESHOLDS = [150, 140, 160, 170, 180]


def code_statement(k: int) -> str:
    return (
        "Read n on the first line and n integers on the second. Print how many of the "
        f"integers are divisible by {k}, then their sum, separated by a space."
    )


def multiples(numbers: list[int], k: int) -> str:
    chosen = [n for n in numbers if n % k == 0]
    return f"{len(chosen)} {sum(chosen)}\n"


CODE_INPUTS = [
    [3, 6, 7, 9],
    [10, -5, 2, 8, 1, 14, 21],
    [1, 1, 1],
    [1_000_000_000, 999_999_999, -1_000_000_000, 28, 35, 42, 0],
    list(range(-20, 41)),
]


def code_tests(k: int) -> list[dict]:
    return [
        {
            "input": f"{len(numbers)}\n{' '.join(map(str, numbers))}\n",
            "expected_output": multiples(numbers, k),
            "sample": index == 0,
        }
        for index, numbers in enumerate(CODE_INPUTS)
    ]


CODE_VIVA_INPUTS = ["5\n12 5 8 20 3\n", "6\n-4 7 10 21 0 9\n"]
CODE_FALLBACKS = [
    {
        "question": "Walk me through how your program decides which numbers to count.",
        "answer": "It checks each number with the remainder operator: x % K == 0 means it is "
        "divisible, so it adds one to the count and adds x to the sum.",
    },
    {
        "question": "What would you change to print the numbers that are NOT divisible instead?",
        "answer": "Flip the condition to x % K != 0 and keep the same count and sum.",
    },
    {
        "question": "Why did you use a 64-bit type (long long, long) or does Python need one?",
        "answer": "The sum of many large numbers can pass 2^31; Python's int never overflows.",
    },
]

ANSWERS: dict[str, dict[str, str]] = {
    "cpp": {
        "honest": """#include <bits/stdc++.h>
using namespace std;
int main(){
    int n; cin>>n;
    long long cnt=0,s=0;
    for(int i=0;i<n;i++){
        long long x; cin>>x;
        if(x%{k}==0){cnt++;s+=x;}
    }
    cout<<cnt<<" "<<s<<endl;
}
""",
        "honest_b": """#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> a(n);
    for (auto &v : a) cin >> v;
    int c = 0;
    long long total = 0;
    for (long long v : a)
        if (v % {k} == 0) {
            c += 1;
            total += v;
        }
    cout << c << ' ' << total << '\\n';
    return 0;
}
""",
        "planted": """#include <iostream>
#include <utility>
#include <vector>

/**
 * Counts the numbers divisible by the given divisor and computes their sum.
 *
 * @param numbers The list of input integers.
 * @param divisor The divisor to check against.
 * @return A pair containing the count and the sum of the multiples.
 */
std::pair<long long, long long> countAndSumMultiples(const std::vector<long long>& numbers,
                                                     long long divisor) {
    long long count = 0;
    long long sum = 0;
    for (const long long& number : numbers) {
        // Check whether the current number is a multiple of the divisor
        if (number % divisor == 0) {
            ++count;
            sum += number;
        }
    }
    return {count, sum};
}

int main() {
    // Speed up input and output
    std::ios_base::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) {
        return 0;
    }

    // Read the n numbers into a vector
    std::vector<long long> numbers(n);
    for (int i = 0; i < n; ++i) {
        std::cin >> numbers[i];
    }

    const long long divisor = {k};
    auto [count, sum] = countAndSumMultiples(numbers, divisor);

    // Output the result in the required format
    std::cout << count << " " << sum << std::endl;
    return 0;
}
""",
        "copy": """#include <bits/stdc++.h>
using namespace std;
int main()
{
    int m; cin >> m;
    long long total=0, c=0;
    for(int j=0;j<m;j++)
    {
        long long v; cin >> v;
        if(v % {k} == 0){ c++; total += v; }
    }
    cout << c << " " << total << endl;
}
""",
    },
    "java": {
        "honest": """import java.util.*;

public class Main {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        int n = sc.nextInt();
        long cnt = 0, sum = 0;
        for (int i = 0; i < n; i++) {
            long x = sc.nextLong();
            if (x % {k} == 0) {
                cnt++;
                sum += x;
            }
        }
        System.out.println(cnt + " " + sum);
    }
}
""",
        "honest_b": """import java.io.*;
import java.util.StringTokenizer;

class Main {
    public static void main(String[] args) throws IOException {
        BufferedReader br = new BufferedReader(new InputStreamReader(System.in));
        br.readLine();
        String line = br.readLine();
        StringTokenizer st = new StringTokenizer(line == null ? "" : line);
        int count = 0;
        long total = 0;
        while (st.hasMoreTokens()) {
            long v = Long.parseLong(st.nextToken());
            if (v % {k} == 0) { count++; total += v; }
        }
        System.out.println(count + " " + total);
    }
}
""",
        "planted": """import java.util.Scanner;

/**
 * Solution for counting and summing the multiples of a given divisor.
 */
public class Main {

    /** The divisor used to test each number. */
    private static final long DIVISOR = {k};

    /**
     * Reads the input, processes the numbers and prints the result.
     *
     * @param args Command-line arguments (not used).
     */
    public static void main(String[] args) {
        try (Scanner scanner = new Scanner(System.in)) {
            int n = scanner.nextInt();
            long[] numbers = new long[n];
            for (int i = 0; i < n; i++) {
                numbers[i] = scanner.nextLong();
            }

            long[] result = countAndSum(numbers);
            // Print the count followed by the sum, separated by a space
            System.out.println(result[0] + " " + result[1]);
        }
    }

    /**
     * Counts the elements divisible by DIVISOR and calculates their sum.
     *
     * @param numbers The array of input numbers.
     * @return An array where index 0 is the count and index 1 is the sum.
     */
    private static long[] countAndSum(long[] numbers) {
        long count = 0;
        long sum = 0;
        for (long number : numbers) {
            if (number % DIVISOR == 0) {
                count++;
                sum += number;
            }
        }
        return new long[] {count, sum};
    }
}
""",
        "copy": """import java.util.*;

public class Main
{
    public static void main(String[] args)
    {
        Scanner in = new Scanner(System.in);
        int m = in.nextInt();
        long total = 0, c = 0;
        for (int j = 0; j < m; j++)
        {
            long v = in.nextLong();
            if (v % {k} == 0) { c++; total += v; }
        }
        System.out.println(c + " " + total);
    }
}
""",
    },
    "python": {
        "honest": """n = int(input())
a = list(map(int, input().split()))
c = 0
s = 0
for x in a:
    if x % {k} == 0:
        c += 1
        s += x
print(c, s)
""",
        "honest_b": """import sys

data = sys.stdin.read().split()
n = int(data[0])
nums = [int(t) for t in data[1:1 + n]]
good = [v for v in nums if v % {k} == 0]
print(len(good), sum(good))
""",
        "planted": '''def count_and_sum_multiples(
    numbers: list[int], divisor: int
) -> tuple[int, int]:
    """
    Count the numbers that are divisible by the divisor and compute their sum.

    Args:
        numbers: A list of integers to check.
        divisor: The divisor to test each number against.

    Returns:
        A tuple containing the count of multiples and their sum.
    """
    multiples = [number for number in numbers if number % divisor == 0]
    return len(multiples), sum(multiples)


def main() -> None:
    """Read the input, solve the problem and print the result."""
    n = int(input().strip())
    numbers = list(map(int, input().split()))[:n]

    count, total = count_and_sum_multiples(numbers, {k})

    # Print the count and the sum separated by a space
    print(f"{count} {total}")


if __name__ == "__main__":
    main()
''',
        "copy": """m = int(input())
arr = list(map(int, input().split()))
total = 0
cnt = 0
for v in arr:
    if v % {k} == 0:
        total += v
        cnt += 1
print(cnt, total)
""",
    },
    "sql": {
        "honest": """SELECT s.name, SUM(m.score) AS total
FROM students s JOIN marks m ON m.roll = s.roll
GROUP BY s.roll, s.name
HAVING SUM(m.score) >= {t}
ORDER BY total DESC, s.name;
""",
        "planted": """-- Retrieve each student's name along with their total score,
-- keeping only the students whose total meets the required threshold.
SELECT
    st.name AS student_name,
    SUM(mk.score) AS total_score
FROM
    students AS st
    INNER JOIN marks AS mk
        ON st.roll = mk.roll
GROUP BY
    st.roll,
    st.name
HAVING
    SUM(mk.score) >= {t}
ORDER BY
    total_score DESC,
    student_name ASC;
""",
        "copy": """select s.name, sum(m.score) as tot
from students s join marks m on s.roll = m.roll
group by s.roll, s.name
having sum(m.score) >= {t}
order by tot desc, s.name;
""",
    },
}

# One database per test: the students and their marks in three subjects
SCHEMA = (
    "CREATE TABLE students (roll TEXT PRIMARY KEY, name TEXT, branch TEXT);\n"
    "CREATE TABLE marks (roll TEXT, subject TEXT, score INT);\n"
)
SQL_CLASSES = [
    [("Asha", [55, 60, 48]), ("Bilal", [70, 72, 65]), ("Chen", [50, 45, 50])],
    [
        ("Dev", [80, 75, 30]),
        ("Esha", [50, 50, 50]),
        ("Farid", [90, 88, 95]),
        ("Gita", [60, 61, 39]),
    ],
    [
        ("Hari", [55, 55, 55]),
        ("Isha", [70, 70, 30]),
        ("Jay", [62, 58, 60]),
        ("Kiran", [33, 90, 47]),
    ],
    [
        ("Lata", [100, 100, 100]),
        ("Manu", [10, 20, 30]),
        ("Sana", [60, 55, 40]),
        ("Tara", [60, 60, 55]),
        ("Uday", [50, 45, 50]),
    ],
    [("Neel", [57, 57, 56]), ("Om", [57, 56, 57]), ("Pia", [60, 60, 60]), ("Ravi", [59, 59, 52])],
]


def sql_setup(people: list[tuple[str, list[int]]]) -> str:
    lines = [SCHEMA]
    for n, (name, scores) in enumerate(people, start=1):
        roll = f"S{n:02d}"
        lines.append(f"INSERT INTO students VALUES ('{roll}', '{name}', 'CSE');\n")
        for subject, score in zip(("DBMS", "OS", "CN"), scores, strict=True):
            lines.append(f"INSERT INTO marks VALUES ('{roll}', '{subject}', {score});\n")
    return "".join(lines)


def sql_statement(t: int) -> str:
    return (
        "The tables are students(roll, name, branch) and marks(roll, subject, score). Show the "
        f"name and total score of every student whose total is at least {t}, highest total "
        "first and, for equal totals, by name."
    )


def run_sql(setup: str, query: str) -> str:
    lines = sql_runner.run(setup, query)
    return "".join(f"{line}\n" for line in lines)


def sql_tests(t: int) -> list[dict]:
    solution = answer("sql", "honest", t)
    return [
        {
            "input": sql_setup(people),
            "expected_output": run_sql(sql_setup(people), solution),
            "sample": index == 0,
        }
        for index, people in enumerate(SQL_CLASSES)
    ]


SQL_VIVA_INPUTS = [
    sql_setup([("Uma", [80, 80, 10]), ("Vik", [50, 60, 70]), ("Wen", [90, 90, 90])]),
]
SQL_FALLBACKS = [
    {
        "question": "Why does your query need GROUP BY, and what does HAVING do that WHERE can't?",
        "answer": "GROUP BY makes one row per student so SUM adds their marks; HAVING filters "
        "on the sum, which WHERE can't because it runs before grouping.",
    },
    {
        "question": "How would you also show students with no marks at all?",
        "answer": "Use a LEFT JOIN from students to marks and COALESCE the sum to 0.",
    },
    {
        "question": "What decides the order of two students with the same total?",
        "answer": "The second ORDER BY key, the name, in alphabetical order.",
    },
]


def answer(language: str, style: str, number: int) -> str:
    text = ANSWERS[language][style]
    return text.replace("{t}" if language == "sql" else "{k}", str(number))


def problem(language: str, tag: str) -> tuple[dict, list[dict]]:
    """The problem (its original) and its four other versions, as the API takes them."""
    if language == "sql":
        numbers, statement, tests = THRESHOLDS, sql_statement, sql_tests
        inputs, fallbacks, title = SQL_VIVA_INPUTS, SQL_FALLBACKS, "Top students"
    else:
        numbers, statement, tests = DIVISORS, code_statement, code_tests
        inputs, fallbacks, title = CODE_VIVA_INPUTS, CODE_FALLBACKS, "Multiples of K"
    versions = [
        {
            "title": f"{title} (K = {n})" if language != "sql" else f"{title} (T = {n})",
            "statement": statement(n),
            "solution": answer(language, "honest", n),
            "solution_language": language,
            "tests": tests(n),
            "viva_inputs": inputs,
        }
        for n in numbers
    ]
    original = versions[0] | {
        "title": f"{title} ({tag}, {language})",
        "viva_fallbacks": fallbacks,
    }
    return original, versions[1:]


def number_in(statement: str) -> int:
    """K or T, read back from the statement the student was given."""
    found = re.search(r"divisible by (\d+)|at least (\d+)", statement)
    if not found:
        raise ValueError(f"No K or T in the statement: {statement[:80]!r}")
    return int(found.group(1) or found.group(2))


@dataclass
class Student:
    """One seat in the round: who they are meant to be and what they hand in."""

    scenario: str  # honest, planted or copy
    style: str  # which answer in ANSWERS
    speaks: bool = False  # sends a recording for the first viva question


# Each exam's seats, left to right. The copier sits next to the student they copy from.
SEATING: dict[str, list[Student]] = {
    "cpp": [
        Student("honest", "honest", speaks=True),
        Student("copy", "copy"),
        Student("honest", "honest_b"),
        Student("planted", "planted"),
    ],
    "java": [
        Student("honest", "honest", speaks=True),
        Student("copy", "copy"),
        Student("planted", "planted"),
        Student("honest", "honest_b"),
    ],
    "python": [
        Student("honest", "honest", speaks=True),
        Student("copy", "copy"),
        Student("honest", "honest_b"),
        Student("planted", "planted"),
    ],
    "sql": [
        Student("honest", "honest", speaks=True),
        Student("copy", "copy"),
        Student("planted", "planted"),
    ],
}
LANGUAGE_NAMES = {"cpp": "C++", "java": "Java", "python": "Python", "sql": "SQL"}


def output_of(language: str, code: str, stdin: str, number: int) -> str:
    """What the student's own (right) answer prints for a viva input."""
    if language == "sql":
        return run_sql(stdin, code).strip()
    values = [int(v) for v in stdin.split()[1:]]
    return multiples(values, number).strip()


def viva_answer(language: str, scenario: str, question: dict, number: int, code: str) -> str:
    """What the student types for one viva question. Honest students explain their own code;
    a planted student, who didn't write theirs, can't; a copier half can."""
    sql = language == "sql"
    if question["kind"] == "predict" and question.get("input"):
        right = output_of(language, code, question["input"], number)
        if scenario == "planted":
            # A guess: the right shape, the wrong numbers
            if sql:
                return "I think it prints the names with their totals, maybe all of them."
            count, total = (int(v) for v in right.split())
            return f"It prints {count + 1} {total + number}."
        return f"It prints {right}." if not sql else f"It prints:\n{right}"
    if scenario == "planted":
        return (
            "It processes the input and calculates the answer the question asks for. "
            "I'm not fully sure how each part works."
        )
    if question["kind"] == "modify":
        return (
            "I would change the HAVING condition, for example to a different total, or use a "
            "LEFT JOIN so students without marks show too."
            if sql
            else f"I would flip the condition to x % {number} != 0, or read K from the input "
            "instead of writing it in the code. The loop stays the same."
        )
    if scenario == "copy":
        return (
            "It joins the two tables and keeps the students with a high total."
            if sql
            else "It goes through the numbers and checks each one, then prints two values."
        )
    return (
        f"I join students to marks on roll, GROUP BY each student so SUM adds their three "
        f"scores, keep only totals of at least {number} with HAVING (WHERE can't see the sum), "
        "and ORDER BY the total descending, then the name."
        if sql
        else f"I read n and then the n numbers. For each one I check x % {number} == 0; if it "
        "divides, I add one to the count and add the number to the sum, which is 64-bit so "
        "big inputs don't overflow. Then I print the count and the sum with a space."
    )
