"""Object-Oriented Programming lab: classes and objects, inheritance, and exceptions.

The hidden tests read what the program prints, so the statements say which classes to write and
the viva asks about them: why a method is in the base class, what the constructor does."""

import random

from app.practicals import Paper, Question, Version


def commands(seed: int, count: int, make) -> str:
    rng = random.Random(seed)
    lines = [make(rng) for _ in range(count)]
    return f"{count}\n" + "\n".join(lines) + "\n"


def stack_input(seed: int, capacity: int, count: int) -> str:
    rng = random.Random(seed)
    lines = [
        rng.choice([f"push {rng.randint(-9, 99)}", "push 7", "pop", "peek"]) for _ in range(count)
    ]
    return f"{capacity} {count}\n" + "\n".join(lines) + "\n"


def bank_command(rng: random.Random) -> str:
    kind = rng.choice(["deposit", "deposit", "withdraw", "withdraw", "balance"])
    return "balance" if kind == "balance" else f"{kind} {rng.randint(1, 60) * 50}"


CLASSES = Question(
    title="Classes and objects",
    fallbacks=[
        (
            "Which data in your class is private, and why shouldn't other code change it directly?",
            "Names the fields kept private and explains encapsulation: changes go through methods "
            "that keep the object valid.",
        ),
        (
            "What does your constructor do, and what would go wrong without it?",
            "Explains that it sets the starting state, such as a zero balance or the given values.",
        ),
    ],
    versions=[
        Version(
            title="Bank account",
            statement=(
                "Write a class BankAccount with a private balance that starts at 0 and the "
                "methods deposit(amount), withdraw(amount) and getBalance(). A withdrawal larger "
                "than the balance is refused and the balance stays the same.\n\n"
                "Input: the first line has q, the number of commands (1 ≤ q ≤ 100); then q lines, "
                'each "deposit x", "withdraw x" or "balance" (x is a positive whole number).\n\n'
                'Output: for a refused withdrawal print "Insufficient balance"; for "balance" '
                "print the balance. Print nothing for the other commands."
            ),
            solution="""class BankAccount:
    def __init__(self):
        self._balance = 0

    def deposit(self, amount):
        self._balance += amount

    def withdraw(self, amount):
        if amount > self._balance:
            return False
        self._balance -= amount
        return True

    def get_balance(self):
        return self._balance


account = BankAccount()
for _ in range(int(input())):
    parts = input().split()
    if parts[0] == "deposit":
        account.deposit(int(parts[1]))
    elif parts[0] == "withdraw":
        if not account.withdraw(int(parts[1])):
            print("Insufficient balance")
    else:
        print(account.get_balance())
""",
            inputs=[
                "4\ndeposit 500\nwithdraw 200\nwithdraw 400\nbalance\n",
                "1\nbalance\n",
                "3\nwithdraw 1\ndeposit 1\nbalance\n",
                commands(201, 12, bank_command),
                commands(202, 30, bank_command),
                commands(203, 60, bank_command),
            ],
            viva_inputs=["3\ndeposit 100\nwithdraw 100\nbalance\n", "2\nwithdraw 50\nbalance\n"],
        ),
        Version(
            title="Rectangles",
            statement=(
                "Write a class Rectangle with private length and width set by the constructor, "
                "and the methods area() and perimeter(). Read the rectangles into objects.\n\n"
                "Input: the first line has n (1 ≤ n ≤ 50); then n lines, each with a length and "
                "a width (whole numbers from 1 to 1000).\n\n"
                "Output: for each rectangle a line with its area and perimeter, separated by a "
                'space; then a last line "Largest: k", where k is the number (from 1) of the '
                "rectangle with the largest area, the first one if several tie."
            ),
            solution="""class Rectangle:
    def __init__(self, length, width):
        self._length, self._width = length, width

    def area(self):
        return self._length * self._width

    def perimeter(self):
        return 2 * (self._length + self._width)


rectangles = [Rectangle(*map(int, input().split())) for _ in range(int(input()))]
for r in rectangles:
    print(r.area(), r.perimeter())
best = 0
for i, r in enumerate(rectangles):
    if r.area() > rectangles[best].area():
        best = i
print(f"Largest: {best + 1}")
""",
            inputs=[
                "3\n4 5\n2 3\n10 1\n",
                "1\n1 1\n",
                "2\n6 4\n3 8\n",
                commands(211, 8, lambda r: f"{r.randint(1, 50)} {r.randint(1, 50)}"),
                commands(212, 20, lambda r: f"{r.randint(1, 1000)} {r.randint(1, 1000)}"),
                commands(213, 6, lambda r: f"{r.randint(1, 4)} {r.randint(1, 4)}"),
            ],
            viva_inputs=["2\n3 3\n9 1\n", "2\n2 5\n5 2\n"],
        ),
        Version(
            title="Student result",
            statement=(
                "Write a class Student with a name and marks in three subjects set by the "
                "constructor, and the methods total() and grade(). The grade comes from the "
                "average: A for 75 or more, B for 60 or more, C for 40 or more, otherwise F.\n\n"
                "Input: the first line has n (1 ≤ n ≤ 50); then n lines, each a name (one word) "
                "and three marks out of 100.\n\n"
                "Output: for each student a line with the name, the total and the grade, "
                'separated by spaces; then "Topper: NAME", the student with the highest total '
                "(the first one if several tie)."
            ),
            solution="""class Student:
    def __init__(self, name, marks):
        self.name, self._marks = name, marks

    def total(self):
        return sum(self._marks)

    def grade(self):
        average = self.total() / 3
        if average >= 75:
            return "A"
        if average >= 60:
            return "B"
        if average >= 40:
            return "C"
        return "F"


students = []
for _ in range(int(input())):
    name, *marks = input().split()
    students.append(Student(name, list(map(int, marks))))
for s in students:
    print(s.name, s.total(), s.grade())
top = students[0]
for s in students:
    if s.total() > top.total():
        top = s
print(f"Topper: {top.name}")
""",
            inputs=[
                "3\nAsha 80 75 90\nRavi 50 60 55\nMeena 30 20 45\n",
                "1\nZoya 75 75 75\n",
                "2\nAmit 60 60 59\nNeha 40 40 40\n",
                commands(
                    221,
                    10,
                    lambda r: (
                        f"{r.choice(['Arjun', 'Diya', 'Kabir', 'Isha', 'Rohan', 'Tara', 'Veer', 'Anika'])}{r.randint(1, 99)} {r.randint(0, 100)} {r.randint(0, 100)} {r.randint(0, 100)}"
                    ),
                ),
                commands(
                    222,
                    25,
                    lambda r: (
                        f"S{r.randint(100, 999)} {r.randint(20, 100)} {r.randint(20, 100)} {r.randint(20, 100)}"
                    ),
                ),
                "4\nP 39 40 41\nQ 100 100 100\nR 100 100 100\nS 0 0 0\n",
            ],
            viva_inputs=["2\nA 70 80 75\nB 59 60 61\n", "1\nC 40 39 41\n"],
        ),
        Version(
            title="Complex numbers",
            statement=(
                "Write a class Complex with a real and an imaginary part (whole numbers) and the "
                "methods add(other) and multiply(other), each returning a new Complex, and a "
                "method that formats it as a+bi.\n\n"
                "Input: the first line has n (1 ≤ n ≤ 50); then n lines, each with four whole "
                "numbers a b c d, for the numbers a+bi and c+di.\n\n"
                "Output: for each line, the sum and the product separated by a space, each "
                "written as a+bi or a-bi (for example 3+4i, 2-1i, 0+0i)."
            ),
            solution="""class Complex:
    def __init__(self, real, imag):
        self.real, self.imag = real, imag

    def add(self, other):
        return Complex(self.real + other.real, self.imag + other.imag)

    def multiply(self, other):
        return Complex(
            self.real * other.real - self.imag * other.imag,
            self.real * other.imag + self.imag * other.real,
        )

    def __str__(self):
        sign = "+" if self.imag >= 0 else "-"
        return f"{self.real}{sign}{abs(self.imag)}i"


for _ in range(int(input())):
    a, b, c, d = map(int, input().split())
    x, y = Complex(a, b), Complex(c, d)
    print(x.add(y), x.multiply(y))
""",
            inputs=[
                "2\n1 2 3 4\n2 -1 0 3\n",
                "1\n0 0 0 0\n",
                "1\n-1 -1 -1 1\n",
                commands(231, 10, lambda r: " ".join(str(r.randint(-9, 9)) for _ in range(4))),
                commands(232, 25, lambda r: " ".join(str(r.randint(-100, 100)) for _ in range(4))),
            ],
            viva_inputs=["1\n1 1 1 -1\n", "1\n2 0 0 2\n"],
        ),
        Version(
            title="Time of day",
            statement=(
                "Write a class Time with hours, minutes and seconds, a method add(other) that "
                "returns a new Time, and a method that formats it as hh:mm:ss with two digits "
                "each. The clock is 24 hours, so 23:30:00 plus 01:00:00 is 00:30:00.\n\n"
                "Input: the first line has n (1 ≤ n ≤ 50); then n lines, each with six whole "
                "numbers h1 m1 s1 h2 m2 s2, two valid times of day.\n\n"
                "Output: for each line, the sum of the two times as hh:mm:ss."
            ),
            solution="""class Time:
    def __init__(self, h, m, s):
        total = (h * 3600 + m * 60 + s) % 86400
        self.h, rest = divmod(total, 3600)
        self.m, self.s = divmod(rest, 60)

    def add(self, other):
        return Time(self.h + other.h, self.m + other.m, self.s + other.s)

    def __str__(self):
        return f"{self.h:02d}:{self.m:02d}:{self.s:02d}"


for _ in range(int(input())):
    h1, m1, s1, h2, m2, s2 = map(int, input().split())
    print(Time(h1, m1, s1).add(Time(h2, m2, s2)))
""",
            inputs=[
                "2\n10 20 30 1 50 40\n23 30 0 1 0 0\n",
                "1\n0 0 0 0 0 0\n",
                "1\n23 59 59 0 0 1\n",
                commands(
                    241,
                    10,
                    lambda r: (
                        f"{r.randint(0, 23)} {r.randint(0, 59)} {r.randint(0, 59)} {r.randint(0, 23)} {r.randint(0, 59)} {r.randint(0, 59)}"
                    ),
                ),
                commands(
                    242,
                    25,
                    lambda r: (
                        f"{r.randint(0, 23)} {r.randint(0, 59)} {r.randint(0, 59)} {r.randint(0, 23)} {r.randint(0, 59)} {r.randint(0, 59)}"
                    ),
                ),
            ],
            viva_inputs=["1\n12 45 30 0 15 45\n", "1\n22 0 0 3 0 0\n"],
        ),
    ],
)


INHERITANCE = Question(
    title="Inheritance and polymorphism",
    checker="close",
    tolerance=0.01,
    fallbacks=[
        (
            "Why is the method declared in the base class and written again in each subclass?",
            "Explains overriding and polymorphism: code that holds base-class references calls the "
            "right subclass method at run time.",
        ),
        (
            "Could the base class be abstract here? What would that change?",
            "Yes: it has no meaning on its own, so it can't be created and every subclass must "
            "write the method.",
        ),
    ],
    versions=[
        Version(
            title="Shapes and their areas",
            statement=(
                "Write an abstract class Shape with a method area(), and the subclasses Circle "
                "(radius), Rectangle (width, height) and Triangle (base, height) that override "
                "it. Keep every shape in one list (or array) of Shape and work out the areas by "
                "calling area() on each. Use pi = 3.14159.\n\n"
                'Input: the first line has n (1 ≤ n ≤ 50); then n lines, each "circle r", '
                '"rectangle w h" or "triangle b h" with whole numbers up to 1000.\n\n'
                'Output: each shape\'s area with two decimals, one per line, then "Total: " and '
                "the sum of the areas with two decimals."
            ),
            solution="""class Shape:
    def area(self):
        raise NotImplementedError


class Circle(Shape):
    def __init__(self, r):
        self.r = r

    def area(self):
        return 3.14159 * self.r * self.r


class Rectangle(Shape):
    def __init__(self, w, h):
        self.w, self.h = w, h

    def area(self):
        return self.w * self.h


class Triangle(Shape):
    def __init__(self, b, h):
        self.b, self.h = b, h

    def area(self):
        return 0.5 * self.b * self.h


KINDS = {"circle": Circle, "rectangle": Rectangle, "triangle": Triangle}
shapes = []
for _ in range(int(input())):
    kind, *sizes = input().split()
    shapes.append(KINDS[kind](*map(int, sizes)))
for shape in shapes:
    print(f"{shape.area():.2f}")
print(f"Total: {sum(shape.area() for shape in shapes):.2f}")
""",
            inputs=[
                "3\ncircle 1\nrectangle 4 5\ntriangle 3 4\n",
                "1\ncircle 10\n",
                "2\ntriangle 7 3\nrectangle 1 1\n",
                commands(
                    251,
                    10,
                    lambda r: r.choice(
                        [
                            f"circle {r.randint(1, 50)}",
                            f"rectangle {r.randint(1, 99)} {r.randint(1, 99)}",
                            f"triangle {r.randint(1, 99)} {r.randint(1, 99)}",
                        ]
                    ),
                ),
                commands(
                    252,
                    30,
                    lambda r: r.choice(
                        [
                            f"circle {r.randint(1, 1000)}",
                            f"rectangle {r.randint(1, 1000)} {r.randint(1, 1000)}",
                            f"triangle {r.randint(1, 1000)} {r.randint(1, 1000)}",
                        ]
                    ),
                ),
            ],
            viva_inputs=["2\ncircle 2\ntriangle 4 4\n", "1\nrectangle 3 7\n"],
        ),
        Version(
            title="Employee pay",
            statement=(
                "Write a base class Employee with a name and a method pay(), and the subclasses "
                "Manager (salary plus bonus), Engineer (salary plus 500 for each hour of "
                "overtime) and Intern (a fixed stipend) that override pay(). Keep everyone in "
                "one list (or array) of Employee.\n\n"
                'Input: the first line has n (1 ≤ n ≤ 50); then n lines, each "manager NAME '
                'salary bonus", "engineer NAME salary hours" or "intern NAME stipend".\n\n'
                'Output: one line per employee, "NAME pay"; then "Total: " and the sum of '
                "all the pay."
            ),
            solution="""class Employee:
    def __init__(self, name):
        self.name = name

    def pay(self):
        raise NotImplementedError


class Manager(Employee):
    def __init__(self, name, salary, bonus):
        super().__init__(name)
        self.salary, self.bonus = salary, bonus

    def pay(self):
        return self.salary + self.bonus


class Engineer(Employee):
    def __init__(self, name, salary, hours):
        super().__init__(name)
        self.salary, self.hours = salary, hours

    def pay(self):
        return self.salary + 500 * self.hours


class Intern(Employee):
    def __init__(self, name, stipend):
        super().__init__(name)
        self.stipend = stipend

    def pay(self):
        return self.stipend


KINDS = {"manager": Manager, "engineer": Engineer, "intern": Intern}
staff = []
for _ in range(int(input())):
    kind, name, *numbers = input().split()
    staff.append(KINDS[kind](name, *map(int, numbers)))
for person in staff:
    print(person.name, person.pay())
print(f"Total: {sum(person.pay() for person in staff)}")
""",
            inputs=[
                "3\nmanager Priya 90000 15000\nengineer Arun 60000 6\nintern Sam 15000\n",
                "1\nintern Lee 0\n",
                "2\nengineer Ana 50000 0\nmanager Bo 70000 0\n",
                commands(
                    261,
                    10,
                    lambda r: r.choice(
                        [
                            f"manager M{r.randint(1, 99)} {r.randint(50, 150) * 1000} {r.randint(0, 30) * 1000}",
                            f"engineer E{r.randint(1, 99)} {r.randint(30, 100) * 1000} {r.randint(0, 40)}",
                            f"intern I{r.randint(1, 99)} {r.randint(5, 25) * 1000}",
                        ]
                    ),
                ),
                commands(
                    262,
                    30,
                    lambda r: r.choice(
                        [
                            f"manager M{r.randint(1, 99)} {r.randint(50, 150) * 1000} {r.randint(0, 30) * 1000}",
                            f"engineer E{r.randint(1, 99)} {r.randint(30, 100) * 1000} {r.randint(0, 40)}",
                            f"intern I{r.randint(1, 99)} {r.randint(5, 25) * 1000}",
                        ]
                    ),
                ),
            ],
            viva_inputs=["2\nmanager A 1000 100\nintern B 50\n", "1\nengineer C 2000 3\n"],
        ),
        Version(
            title="Vehicle rental bill",
            statement=(
                "Write a base class Vehicle with a number plate and a method rent(days, km), and "
                "the subclasses Car (1500 a day), Bike (400 a day, and 0.5 for each km) and "
                "Truck (2500 a day and 12 for each km) that override it. Keep the vehicles in "
                "one list (or array) of Vehicle.\n\n"
                'Input: the first line has n (1 ≤ n ≤ 50); then n lines, each "car|bike|truck '
                'PLATE days km" with whole numbers.\n\n'
                'Output: one line per vehicle, "PLATE rent" with the rent to two decimals; then '
                '"Total: " and the total rent to two decimals.'
            ),
            solution="""class Vehicle:
    def __init__(self, plate):
        self.plate = plate

    def rent(self, days, km):
        raise NotImplementedError


class Car(Vehicle):
    def rent(self, days, km):
        return 1500 * days


class Bike(Vehicle):
    def rent(self, days, km):
        return 400 * days + 0.5 * km


class Truck(Vehicle):
    def rent(self, days, km):
        return 2500 * days + 12 * km


KINDS = {"car": Car, "bike": Bike, "truck": Truck}
total = 0
for _ in range(int(input())):
    kind, plate, days, km = input().split()
    amount = KINDS[kind](plate).rent(int(days), int(km))
    total += amount
    print(f"{plate} {amount:.2f}")
print(f"Total: {total:.2f}")
""",
            inputs=[
                "3\ncar PB10AB1234 2 300\nbike PB65XY0001 3 121\ntruck HR26T9999 1 450\n",
                "1\nbike B1 0 0\n",
                "2\ncar C1 7 0\ntruck T1 2 1\n",
                commands(
                    271,
                    10,
                    lambda r: (
                        f"{r.choice(['car', 'bike', 'truck'])} PB{r.randint(10, 99)}{r.choice('ABCDEFGH')}{r.randint(1000, 9999)} {r.randint(1, 15)} {r.randint(0, 2000)}"
                    ),
                ),
                commands(
                    272,
                    30,
                    lambda r: (
                        f"{r.choice(['car', 'bike', 'truck'])} DL{r.randint(10, 99)}{r.choice('ABCDEFGH')}{r.randint(1000, 9999)} {r.randint(1, 30)} {r.randint(0, 5000)}"
                    ),
                ),
            ],
            viva_inputs=["2\nbike X 1 10\ncar Y 1 10\n", "1\ntruck Z 2 100\n"],
        ),
        Version(
            title="Savings and current accounts",
            statement=(
                "Write a base class Account with a holder's name, a balance and a method "
                "afterYears(years), and the subclasses Savings (simple interest of 4% of the "
                "starting balance each year) and Current (no interest, and a fee of 250 each "
                "year, but the balance never goes below 0) that override it. Keep the accounts "
                "in one list (or array) of Account.\n\n"
                'Input: the first line has n (1 ≤ n ≤ 50); then n lines, each "savings|current '
                'NAME balance years" with whole numbers.\n\n'
                'Output: one line per account, "NAME balance" with the balance after those '
                "years to two decimals."
            ),
            solution="""class Account:
    def __init__(self, name, balance):
        self.name, self.balance = name, balance

    def after_years(self, years):
        raise NotImplementedError


class Savings(Account):
    def after_years(self, years):
        return self.balance + self.balance * 0.04 * years


class Current(Account):
    def after_years(self, years):
        return max(0, self.balance - 250 * years)


KINDS = {"savings": Savings, "current": Current}
for _ in range(int(input())):
    kind, name, balance, years = input().split()
    account = KINDS[kind](name, int(balance))
    print(f"{name} {account.after_years(int(years)):.2f}")
""",
            inputs=[
                "2\nsavings Asha 10000 3\ncurrent Ravi 1000 2\n",
                "1\ncurrent Low 100 1\n",
                "2\nsavings Zero 0 10\nsavings One 1 1\n",
                commands(
                    281,
                    10,
                    lambda r: (
                        f"{r.choice(['savings', 'current'])} A{r.randint(1, 999)} {r.randint(0, 200) * 100} {r.randint(0, 20)}"
                    ),
                ),
                commands(
                    282,
                    30,
                    lambda r: (
                        f"{r.choice(['savings', 'current'])} B{r.randint(1, 999)} {r.randint(0, 99999)} {r.randint(0, 30)}"
                    ),
                ),
            ],
            viva_inputs=["2\nsavings A 5000 2\ncurrent B 600 3\n", "1\nsavings C 2500 1\n"],
        ),
        Version(
            title="Animals and their sounds",
            statement=(
                "Write an abstract class Animal with a name and the methods sound() and legs(), "
                "and the subclasses Dog (Woof, 4 legs), Cat (Meow, 4 legs), Cow (Moo, 4 legs) "
                "and Hen (Cluck, 2 legs) that override them. Keep the animals in one list (or "
                "array) of Animal.\n\n"
                'Input: the first line has n (1 ≤ n ≤ 50); then n lines, each "dog|cat|cow|hen '
                'NAME".\n\n'
                'Output: one line per animal, "NAME says SOUND"; then "Legs: " and the total '
                "number of legs."
            ),
            solution="""class Animal:
    def __init__(self, name):
        self.name = name

    def sound(self):
        raise NotImplementedError

    def legs(self):
        return 4


class Dog(Animal):
    def sound(self):
        return "Woof"


class Cat(Animal):
    def sound(self):
        return "Meow"


class Cow(Animal):
    def sound(self):
        return "Moo"


class Hen(Animal):
    def sound(self):
        return "Cluck"

    def legs(self):
        return 2


KINDS = {"dog": Dog, "cat": Cat, "cow": Cow, "hen": Hen}
animals = []
for _ in range(int(input())):
    kind, name = input().split()
    animals.append(KINDS[kind](name))
for animal in animals:
    print(f"{animal.name} says {animal.sound()}")
print(f"Legs: {sum(animal.legs() for animal in animals)}")
""",
            inputs=[
                "3\ndog Bruno\nhen Chiku\ncow Gauri\n",
                "1\ncat Kitty\n",
                "2\nhen A\nhen B\n",
                commands(
                    291,
                    10,
                    lambda r: f"{r.choice(['dog', 'cat', 'cow', 'hen'])} N{r.randint(1, 99)}",
                ),
                commands(
                    292,
                    30,
                    lambda r: f"{r.choice(['dog', 'cat', 'cow', 'hen'])} M{r.randint(1, 99)}",
                ),
            ],
            viva_inputs=["2\ndog Tom\nhen Jerry\n", "1\ncow Moti\n"],
        ),
    ],
)


EXCEPTIONS = Question(
    title="Exception handling",
    fallbacks=[
        (
            "Where does your code throw the exception and where does it catch it? Why there?",
            "Points to the throw at the point of the error and the catch where it can be reported "
            "and the program can carry on.",
        ),
        (
            "Why write your own exception class instead of printing an error at once?",
            "It separates finding the error from handling it, and the caller can decide what to do.",
        ),
    ],
    versions=[
        Version(
            title="Safe division",
            statement=(
                "Divide pairs of whole numbers. Write a function divide(a, b) that throws (raises) "
                "an exception when b is 0, and catch it where you print, so one bad pair doesn't "
                "stop the program. Use whole-number division rounded towards zero (-7 / 2 is "
                "-3).\n\n"
                "Input: the first line has n (1 ≤ n ≤ 100); then n lines, each with a and b.\n\n"
                'Output: one line per pair: the quotient, or "Error: division by zero".'
            ),
            solution="""class DivisionByZero(Exception):
    pass


def divide(a, b):
    if b == 0:
        raise DivisionByZero()
    quotient = abs(a) // abs(b)
    return quotient if (a < 0) == (b < 0) else -quotient


for _ in range(int(input())):
    a, b = map(int, input().split())
    try:
        print(divide(a, b))
    except DivisionByZero:
        print("Error: division by zero")
""",
            inputs=[
                "3\n10 2\n7 0\n-7 2\n",
                "1\n0 0\n",
                "2\n0 5\n-9 -4\n",
                commands(301, 12, lambda r: f"{r.randint(-100, 100)} {r.randint(-3, 3)}"),
                commands(302, 40, lambda r: f"{r.randint(-(10**6), 10**6)} {r.randint(-50, 50)}"),
            ],
            viva_inputs=["2\n9 3\n1 0\n", "1\n-8 3\n"],
        ),
        Version(
            title="Age check",
            statement=(
                "Check voters' ages. Write your own exception class InvalidAgeException and a "
                "function that throws it when an age is below 0 or above 150; catch it where you "
                "print. A valid age of 18 or more can vote.\n\n"
                "Input: the first line has n (1 ≤ n ≤ 100); then n lines, each a name (one word) "
                "and an age (a whole number).\n\n"
                'Output: one line per person: "NAME can vote", "NAME cannot vote yet", or '
                '"Invalid age for NAME".'
            ),
            solution="""class InvalidAgeException(Exception):
    pass


def check(age):
    if age < 0 or age > 150:
        raise InvalidAgeException()
    return age >= 18


for _ in range(int(input())):
    name, age = input().split()
    try:
        print(f"{name} can vote" if check(int(age)) else f"{name} cannot vote yet")
    except InvalidAgeException:
        print(f"Invalid age for {name}")
""",
            inputs=[
                "4\nAsha 20\nRavi 17\nOld 151\nNeg -1\n",
                "1\nEdge 18\n",
                "3\nA 0\nB 150\nC 149\n",
                commands(311, 12, lambda r: f"P{r.randint(1, 99)} {r.randint(-20, 170)}"),
                commands(312, 40, lambda r: f"Q{r.randint(1, 99)} {r.randint(-5, 160)}"),
            ],
            viva_inputs=["2\nX 18\nY 200\n", "1\nZ -3\n"],
        ),
        Version(
            title="Array index check",
            statement=(
                "Read an array, then answer questions about it. Reading a position outside the "
                "array must throw (raise) an exception that you catch where you print; don't "
                "check the position before reading.\n\n"
                "Input: the first line has n (1 ≤ n ≤ 100), the second line n whole numbers, the "
                "third line q (1 ≤ q ≤ 100), then q lines each with a position (from 0, may be "
                "negative or too large).\n\n"
                'Output: one line per question: the value at that position, or "Index out of '
                'range".'
            ),
            solution="""class OutOfRange(Exception):
    pass


def at(values, i):
    if i < 0 or i >= len(values):
        raise OutOfRange()
    return values[i]


n = int(input())
values = list(map(int, input().split()))
for _ in range(int(input())):
    try:
        print(at(values, int(input())))
    except OutOfRange:
        print("Index out of range")
""",
            inputs=[
                "3\n10 20 30\n4\n0\n2\n3\n-1\n",
                "1\n5\n1\n0\n",
                "2\n1 2\n2\n2\n100\n",
                "5\n9 8 7 6 5\n6\n4\n5\n-5\n1\n0\n3\n",
                "10\n"
                + " ".join(str(i * i) for i in range(10))
                + "\n12\n"
                + "\n".join(str(i) for i in range(-1, 11))
                + "\n",
            ],
            viva_inputs=["2\n4 8\n2\n1\n2\n", "3\n1 2 3\n1\n-1\n"],
        ),
        Version(
            title="Reading numbers safely",
            statement=(
                "Add up the whole numbers in a list of words. Converting a word that isn't a "
                "whole number must throw an exception (for example NumberFormatException in "
                "Java) that you catch, report and skip.\n\n"
                "Input: the first line has n (1 ≤ n ≤ 100), the second line n words separated "
                "by spaces.\n\n"
                'Output: for each word that isn\'t a whole number, a line "Not a number: WORD", '
                'in order; then "Sum: " and the sum of the others.'
            ),
            solution="""def number(word):
    sign = word[1:] if word[:1] in "+-" else word
    if not sign.isdigit() or not sign.isascii():
        raise ValueError(word)
    return int(word)


input()
total = 0
for word in input().split():
    try:
        total += number(word)
    except ValueError:
        print(f"Not a number: {word}")
print(f"Sum: {total}")
""",
            inputs=[
                "5\n10 abc 20 3.5 -4\n",
                "1\n7\n",
                "3\nx y z\n",
                "6\n+5 -0 12a 0012 - 9\n",
                "8\n100 200 three 400 5e2 -600 seven 800\n",
            ],
            viva_inputs=["3\n1 two 3\n", "2\n-1 1.0\n"],
        ),
        Version(
            title="Stack with overflow and underflow",
            statement=(
                "Write a Stack class of a fixed capacity, stored in an array. push on a full "
                "stack throws a StackOverflow exception, and pop or peek on an empty one throws "
                "StackUnderflow; catch them where you print.\n\n"
                "Input: the first line has the capacity c and the number of commands q "
                '(1 ≤ c, q ≤ 100); then q lines, each "push x", "pop" or "peek".\n\n'
                'Output: for pop and peek, the value; for a full push "Stack overflow"; for an '
                'empty pop or peek "Stack underflow". Print nothing for a push that works.'
            ),
            solution="""class StackOverflow(Exception):
    pass


class StackUnderflow(Exception):
    pass


class Stack:
    def __init__(self, capacity):
        self.items, self.capacity = [], capacity

    def push(self, x):
        if len(self.items) == self.capacity:
            raise StackOverflow()
        self.items.append(x)

    def pop(self):
        if not self.items:
            raise StackUnderflow()
        return self.items.pop()

    def peek(self):
        if not self.items:
            raise StackUnderflow()
        return self.items[-1]


c, q = map(int, input().split())
stack = Stack(c)
for _ in range(q):
    parts = input().split()
    try:
        if parts[0] == "push":
            stack.push(int(parts[1]))
        elif parts[0] == "pop":
            print(stack.pop())
        else:
            print(stack.peek())
    except StackOverflow:
        print("Stack overflow")
    except StackUnderflow:
        print("Stack underflow")
""",
            inputs=[
                "2 6\npush 1\npush 2\npush 3\npop\npeek\npop\n",
                "1 1\npop\n",
                "3 4\npeek\npush 5\npeek\npop\n",
                stack_input(321, 2, 15),
                stack_input(322, 5, 40),
            ],
            viva_inputs=["1 3\npush 4\npush 5\npop\n", "2 2\npeek\npush 1\n"],
        ),
    ],
)

PAPER = Paper(
    subject="OOP",
    title="OOP Lab · Practical exam",
    languages=["java", "cpp", "python"],
    questions=[CLASSES, INHERITANCE, EXCEPTIONS],
    duration_minutes=120,
)
