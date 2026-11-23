"""Data Structures and Algorithms lab: sorting, a linked list and a graph."""

import random

from app.practicals import Paper, Question, Version


def numbers(seed: int, count: int, low: int = -50, high: int = 99) -> str:
    rng = random.Random(seed)
    values = [rng.randint(low, high) for _ in range(count)]
    return f"{count}\n{' '.join(map(str, values))}\n"


def lists(seed: int, low: int = 1, high: int = 12) -> list[str]:
    """Six inputs of one list: n, then n values."""
    return [
        numbers(seed * 10 + i, random.Random(seed + i).randint(low, high), 0, 30) for i in range(6)
    ]


SORT_INPUT = "Input: the first line has n (1 ≤ n ≤ 100), the second line n integers.\n"

SORTING = Question(
    title="Sorting",
    fallbacks=[
        (
            "What is the time complexity of your sort in the worst case, and when does it happen?",
            "States the worst case (for example O(n²) on a reverse-sorted array) and why.",
        ),
        (
            "Is your sort stable? Explain with two equal values.",
            "Says whether equal values keep their order, with a reason tied to the comparison used.",
        ),
    ],
    versions=[
        Version(
            title="Bubble sort with a swap count",
            statement=(
                "Sort the numbers in ascending order with bubble sort, written yourself (no "
                "library sort), and count every swap it makes.\n\n"
                + SORT_INPUT
                + "Output: the sorted numbers on one line, separated by spaces, then the number "
                "of swaps on the next line."
            ),
            solution="""n = int(input())
a = list(map(int, input().split()))
swaps = 0
for i in range(n - 1):
    for j in range(n - 1 - i):
        if a[j] > a[j + 1]:
            a[j], a[j + 1] = a[j + 1], a[j]
            swaps += 1
print(*a)
print(swaps)
""",
            inputs=[
                "5\n5 1 4 2 8\n",
                "1\n7\n",
                "4\n1 2 3 4\n",
                "6\n9 8 7 6 5 4\n",
                numbers(11, 12),
                numbers(12, 30),
                numbers(13, 8, -5, 5),
            ],
            viva_inputs=["4\n3 1 2 0\n", "3\n2 2 1\n"],
        ),
        Version(
            title="Insertion sort, largest first",
            statement=(
                "Sort the numbers in descending order (largest first) with insertion sort, "
                "written yourself, and count the shifts: each time a number moves one place to "
                "the right to make room counts as one shift.\n\n"
                + SORT_INPUT
                + "Output: the sorted numbers on one line, separated by spaces, then the number "
                "of shifts on the next line."
            ),
            solution="""n = int(input())
a = list(map(int, input().split()))
shifts = 0
for i in range(1, n):
    key = a[i]
    j = i - 1
    while j >= 0 and a[j] < key:
        a[j + 1] = a[j]
        shifts += 1
        j -= 1
    a[j + 1] = key
print(*a)
print(shifts)
""",
            inputs=[
                "5\n3 9 1 7 5\n",
                "1\n-4\n",
                "4\n10 8 6 4\n",
                "5\n1 2 3 4 5\n",
                numbers(21, 15),
                numbers(22, 40),
                numbers(23, 9, 0, 3),
            ],
            viva_inputs=["4\n1 3 2 4\n", "3\n5 5 6\n"],
        ),
        Version(
            title="Selection sort with a swap count",
            statement=(
                "Sort the numbers in ascending order with selection sort, written yourself. In "
                "pass i, find the smallest number from position i to the end (the leftmost one "
                "if it appears more than once); if it isn't already at position i, swap it there "
                "and count one swap.\n\n"
                + SORT_INPUT
                + "Output: the sorted numbers on one line, separated by spaces, then the number "
                "of swaps on the next line."
            ),
            solution="""n = int(input())
a = list(map(int, input().split()))
swaps = 0
for i in range(n - 1):
    smallest = i
    for j in range(i + 1, n):
        if a[j] < a[smallest]:
            smallest = j
    if smallest != i:
        a[i], a[smallest] = a[smallest], a[i]
        swaps += 1
print(*a)
print(swaps)
""",
            inputs=[
                "5\n64 25 12 22 11\n",
                "1\n0\n",
                "3\n1 2 3\n",
                "6\n2 1 2 1 2 1\n",
                numbers(31, 14),
                numbers(32, 35),
                numbers(33, 10, 1, 4),
            ],
            viva_inputs=["4\n4 3 2 1\n", "3\n1 3 2\n"],
        ),
        Version(
            title="Merge sort counting inversions",
            statement=(
                "Sort the numbers in ascending order with merge sort, written yourself, and use "
                "the merge step to count the inversions: pairs of positions i < j with "
                "a[i] > a[j] in the original order.\n\n"
                + SORT_INPUT
                + "Output: the sorted numbers on one line, separated by spaces, then the number "
                "of inversions on the next line."
            ),
            solution="""def sort(a):
    if len(a) <= 1:
        return a, 0
    mid = len(a) // 2
    left, x = sort(a[:mid])
    right, y = sort(a[mid:])
    merged, count, i, j = [], x + y, 0, 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            count += len(left) - i
            j += 1
    merged += left[i:] + right[j:]
    return merged, count


n = int(input())
a, inversions = sort(list(map(int, input().split())))
print(*a)
print(inversions)
""",
            inputs=[
                "5\n2 4 1 3 5\n",
                "1\n9\n",
                "4\n4 3 2 1\n",
                "5\n1 1 1 1 1\n",
                numbers(41, 16),
                numbers(42, 50),
                numbers(43, 11, -2, 2),
            ],
            viva_inputs=["4\n2 1 4 3\n", "3\n3 1 2\n"],
        ),
        Version(
            title="Evens up, odds down",
            statement=(
                "Rearrange the numbers so that every even number comes first, in ascending "
                "order, followed by every odd number in descending order. Write the sorting "
                "yourself (any algorithm, no library sort), and count how many numbers are "
                "even.\n\n"
                + SORT_INPUT
                + "Output: the rearranged numbers on one line, separated by spaces, then the "
                "count of even numbers on the next line."
            ),
            solution="""def insertion(values, before):
    for i in range(1, len(values)):
        key = values[i]
        j = i - 1
        while j >= 0 and before(key, values[j]):
            values[j + 1] = values[j]
            j -= 1
        values[j + 1] = key
    return values


n = int(input())
a = list(map(int, input().split()))
evens = insertion([x for x in a if x % 2 == 0], lambda x, y: x < y)
odds = insertion([x for x in a if x % 2 != 0], lambda x, y: x > y)
print(*(evens + odds))
print(len(evens))
""",
            inputs=[
                "6\n5 2 8 1 4 7\n",
                "1\n3\n",
                "4\n2 4 6 8\n",
                "5\n-3 -2 -1 0 1\n",
                numbers(51, 13),
                numbers(52, 33),
                numbers(53, 7, -9, 9),
            ],
            viva_inputs=["4\n1 2 3 4\n", "3\n-1 -2 5\n"],
        ),
    ],
)


LIST_INPUT = (
    "Store the numbers in a singly linked list you write yourself (a node with a value and a "
    "next pointer), and do the work on the list, not on an array.\n\n"
    "Input: the first line has n (0 ≤ n ≤ 100), the second line the n values in list order"
)
EMPTY = "If the list ends up empty, print EMPTY."

LINKED_LIST = Question(
    title="Linked list",
    fallbacks=[
        (
            "Walk me through what happens to the next pointers in your code on a list of three nodes.",
            "Traces the pointer changes node by node, including the head and the last node.",
        ),
        (
            "What happens in your code when the list is empty or has one node?",
            "Points to the check or explains why the loop handles it without crashing.",
        ),
    ],
    versions=[
        Version(
            title="Reverse a linked list",
            statement=(
                "Reverse the linked list in place by changing the next pointers.\n\n"
                + LIST_INPUT
                + ".\n\nOutput: the reversed list on one line, values separated by "
                "spaces. " + EMPTY
            ),
            solution="""class Node:
    def __init__(self, value):
        self.value, self.next = value, None


n = int(input())
values = list(map(int, input().split()))
head = tail = None
for v in values:
    node = Node(v)
    if head is None:
        head = tail = node
    else:
        tail.next = node
        tail = node
previous = None
while head:
    head.next, previous, head = previous, head, head.next
out = []
while previous:
    out.append(previous.value)
    previous = previous.next
print(*out if out else ["EMPTY"])
""",
            inputs=["5\n1 2 3 4 5\n", "0\n\n", "1\n42\n", "2\n7 3\n", *lists(1)[:3]],
            viva_inputs=["3\n10 20 30\n", "2\n1 1\n"],
        ),
        Version(
            title="Remove duplicates from a linked list",
            statement=(
                "Remove every repeated value from the linked list, keeping only the first time "
                "each value appears.\n\n"
                + LIST_INPUT
                + ".\n\nOutput: the list after the removals on one line, values "
                "separated by spaces. " + EMPTY
            ),
            solution="""class Node:
    def __init__(self, value):
        self.value, self.next = value, None


n = int(input())
values = list(map(int, input().split()))
head = tail = None
for v in values:
    node = Node(v)
    if head is None:
        head = tail = node
    else:
        tail.next = node
        tail = node
seen = set()
previous, node = None, head
while node:
    if node.value in seen:
        previous.next = node.next
    else:
        seen.add(node.value)
        previous = node
    node = node.next
out = []
while head:
    out.append(head.value)
    head = head.next
print(*out if out else ["EMPTY"])
""",
            inputs=[
                "7\n3 1 3 2 1 4 2\n",
                "0\n\n",
                "4\n5 5 5 5\n",
                "3\n1 2 3\n",
                numbers(61, 12, 0, 5),
                numbers(62, 20, 0, 9),
                numbers(63, 6, 1, 3),
            ],
            viva_inputs=["5\n1 2 1 2 3\n", "3\n9 9 8\n"],
        ),
        Version(
            title="Rotate a linked list",
            statement=(
                "Rotate the linked list to the right by k places: the last k nodes move to the "
                "front, in order. k can be larger than the length of the list.\n\n"
                + LIST_INPUT
                + ", the third line k (0 ≤ k ≤ 1000).\n\nOutput: the rotated list on "
                "one line, values separated by spaces. " + EMPTY
            ),
            solution="""class Node:
    def __init__(self, value):
        self.value, self.next = value, None


n = int(input())
values = list(map(int, input().split()))
k = int(input())
head = tail = None
for v in values:
    node = Node(v)
    if head is None:
        head = tail = node
    else:
        tail.next = node
        tail = node
if head and k % n:
    k %= n
    tail.next = head  # a ring for a moment
    new_tail = head
    for _ in range(n - k - 1):
        new_tail = new_tail.next
    head, new_tail.next = new_tail.next, None
out = []
while head:
    out.append(head.value)
    head = head.next
print(*out if out else ["EMPTY"])
""",
            inputs=[
                "5\n1 2 3 4 5\n2\n",
                "0\n\n3\n",
                "3\n7 8 9\n0\n",
                "3\n7 8 9\n3\n",
                "4\n1 2 3 4\n1001\n",
                "6\n6 5 4 3 2 1\n5\n",
                "1\n4\n9\n",
            ],
            viva_inputs=["4\n1 2 3 4\n1\n", "3\n5 6 7\n4\n"],
        ),
        Version(
            title="Delete the k-th node from the end",
            statement=(
                "Delete the k-th node from the end of the linked list (k = 1 is the last node). "
                "If the list has fewer than k nodes, leave it as it is.\n\n"
                + LIST_INPUT
                + ", the third line k (1 ≤ k ≤ 100).\n\nOutput: the list after the "
                "deletion on one line, values separated by spaces. " + EMPTY
            ),
            solution="""class Node:
    def __init__(self, value):
        self.value, self.next = value, None


n = int(input())
values = list(map(int, input().split()))
k = int(input())
dummy = tail = Node(0)
for v in values:
    tail.next = Node(v)
    tail = tail.next
ahead = dummy
for _ in range(k):
    ahead = ahead.next
    if ahead is None:
        break
if ahead is not None:
    behind = dummy
    while ahead.next:
        ahead, behind = ahead.next, behind.next
    behind.next = behind.next.next
out = []
node = dummy.next
while node:
    out.append(node.value)
    node = node.next
print(*out if out else ["EMPTY"])
""",
            inputs=[
                "5\n1 2 3 4 5\n2\n",
                "1\n8\n1\n",
                "3\n4 5 6\n3\n",
                "3\n4 5 6\n4\n",
                "6\n9 8 7 6 5 4\n1\n",
                "0\n\n1\n",
                "4\n2 2 2 3\n2\n",
            ],
            viva_inputs=["4\n10 20 30 40\n1\n", "3\n1 2 3\n2\n"],
        ),
        Version(
            title="Merge two sorted linked lists",
            statement=(
                "Two linked lists are each sorted in ascending order. Merge them into one sorted "
                "list by relinking the nodes, without creating new ones.\n\n"
                + LIST_INPUT
                + " of the first list, then the same two lines for the second "
                "list.\n\nOutput: the merged list on one line, values separated by spaces. " + EMPTY
            ),
            solution="""class Node:
    def __init__(self, value):
        self.value, self.next = value, None


def read():
    n = int(input())
    values = list(map(int, input().split()))
    dummy = tail = Node(0)
    for v in values:
        tail.next = Node(v)
        tail = tail.next
    return dummy.next


a, b = read(), read()
dummy = tail = Node(0)
while a and b:
    if a.value <= b.value:
        tail.next, a = a, a.next
    else:
        tail.next, b = b, b.next
    tail = tail.next
tail.next = a or b
out = []
node = dummy.next
while node:
    out.append(node.value)
    node = node.next
print(*out if out else ["EMPTY"])
""",
            inputs=[
                "3\n1 3 5\n3\n2 4 6\n",
                "0\n\n0\n\n",
                "0\n\n2\n1 2\n",
                "3\n1 1 1\n2\n1 2\n",
                "4\n-5 0 7 9\n5\n-6 -5 1 8 20\n",
                "1\n100\n4\n1 2 3 4\n",
                "5\n2 4 6 8 10\n5\n1 3 5 7 9\n",
            ],
            viva_inputs=["2\n1 4\n2\n2 3\n", "1\n5\n2\n5 6\n"],
        ),
    ],
)


def graph(
    seed: int, n: int, m: int, directed_acyclic: bool = False
) -> tuple[int, list[tuple[int, int]]]:
    rng = random.Random(seed)
    edges: set[tuple[int, int]] = set()
    order = rng.sample(range(1, n + 1), n)
    while len(edges) < m:
        u, v = rng.randint(1, n), rng.randint(1, n)
        if u == v:
            continue
        if directed_acyclic:
            # Earlier in a shuffled order comes first, so the answer isn't simply 1, 2, ..., n
            u, v = sorted((u, v), key=order.index)
        elif (v, u) in edges:
            continue
        edges.add((u, v))
    return n, sorted(edges, key=lambda _: rng.random())


def graph_input(seed: int, n: int, m: int, extra: str = "", dag: bool = False) -> str:
    n, edges = graph(seed, n, m, dag)
    lines = [f"{n} {m}", *(f"{u} {v}" for u, v in edges)]
    return "\n".join(lines) + "\n" + extra


GRAPH_INPUT = (
    "Input: the first line has n and m, the number of vertices (numbered 1 to n, n ≤ 50) and "
    "edges; then m lines each with an edge u v"
)
ADJACENCY = "Keep the graph as adjacency lists, with each vertex's neighbours in increasing order."
READ_GRAPH = """n, m = map(int, input().split())
adj = {v: [] for v in range(1, n + 1)}
for _ in range(m):
    u, v = map(int, input().split())
    adj[u].append(v)
    adj[v].append(u)
for v in adj:
    adj[v].sort()
"""

GRAPH = Question(
    title="Graph traversal",
    fallbacks=[
        (
            "Why does your traversal need a visited array? What happens without it?",
            "Without it a cycle makes the traversal visit vertices again, forever or many times.",
        ),
        (
            "What is the time complexity of your code in terms of vertices and edges?",
            "O(V + E) for adjacency lists, with a reason: each vertex and edge handled once.",
        ),
    ],
    versions=[
        Version(
            title="Breadth-first search order",
            statement=(
                "Print the order in which breadth-first search (BFS) from vertex s visits the "
                "vertices of an undirected graph. "
                + ADJACENCY
                + "\n\n"
                + GRAPH_INPUT
                + " (undirected); then a line with s.\n\n"
                "Output: the visited vertices in BFS order on one line, separated by spaces."
            ),
            solution=READ_GRAPH
            + """from collections import deque

s = int(input())
seen, order, queue = {s}, [], deque([s])
while queue:
    v = queue.popleft()
    order.append(v)
    for w in adj[v]:
        if w not in seen:
            seen.add(w)
            queue.append(w)
print(*order)
""",
            inputs=[
                "5 4\n1 2\n1 3\n2 4\n3 5\n1\n",
                "1 0\n1\n",
                "4 2\n1 2\n3 4\n3\n",
                graph_input(71, 8, 10, "4\n"),
                graph_input(72, 12, 15, "1\n"),
                graph_input(73, 20, 30, "7\n"),
            ],
            viva_inputs=["4 3\n1 2\n2 3\n1 4\n2\n", "3 3\n1 2\n2 3\n1 3\n3\n"],
        ),
        Version(
            title="Depth-first search order",
            statement=(
                "Print the order in which a recursive depth-first search (DFS) from vertex s "
                "visits the vertices of an undirected graph. "
                + ADJACENCY
                + "\n\n"
                + GRAPH_INPUT
                + " (undirected); then a line with s.\n\n"
                "Output: the visited vertices in DFS order on one line, separated by spaces."
            ),
            solution=READ_GRAPH
            + """import sys

sys.setrecursionlimit(10000)
s = int(input())
seen, order = set(), []


def dfs(v):
    seen.add(v)
    order.append(v)
    for w in adj[v]:
        if w not in seen:
            dfs(w)


dfs(s)
print(*order)
""",
            inputs=[
                "5 4\n1 2\n1 3\n2 4\n3 5\n1\n",
                "1 0\n1\n",
                "4 2\n1 2\n3 4\n4\n",
                graph_input(81, 8, 10, "4\n"),
                graph_input(82, 12, 15, "2\n"),
                graph_input(83, 20, 30, "10\n"),
            ],
            viva_inputs=["4 3\n1 2\n2 3\n1 4\n1\n", "3 3\n1 2\n2 3\n1 3\n2\n"],
        ),
        Version(
            title="Connected components",
            statement=(
                "Count the connected components of an undirected graph with BFS or DFS, and "
                "give the size of the largest one.\n\n" + GRAPH_INPUT + " (undirected).\n\n"
                "Output: the number of components on the first line, the size of the largest "
                "component on the second."
            ),
            solution=READ_GRAPH
            + """seen, count, largest = set(), 0, 0
for start in range(1, n + 1):
    if start in seen:
        continue
    count += 1
    stack, size = [start], 0
    seen.add(start)
    while stack:
        v = stack.pop()
        size += 1
        for w in adj[v]:
            if w not in seen:
                seen.add(w)
                stack.append(w)
    largest = max(largest, size)
print(count)
print(largest)
""",
            inputs=[
                "6 3\n1 2\n2 3\n4 5\n",
                "1 0\n",
                "5 0\n",
                graph_input(91, 10, 6),
                graph_input(92, 20, 12),
                graph_input(93, 30, 40),
            ],
            viva_inputs=["4 1\n1 2\n", "5 4\n1 2\n2 3\n3 4\n4 5\n"],
        ),
        Version(
            title="Fewest edges between two vertices",
            statement=(
                "Find the fewest edges on a path from vertex s to vertex t in an undirected "
                "graph, using BFS.\n\n"
                + GRAPH_INPUT
                + " (undirected); then a line with s and t.\n\n"
                "Output: the number of edges on the shortest path, or -1 if t can't be reached "
                "from s."
            ),
            solution=READ_GRAPH
            + """from collections import deque

s, t = map(int, input().split())
distance = {s: 0}
queue = deque([s])
while queue:
    v = queue.popleft()
    for w in adj[v]:
        if w not in distance:
            distance[w] = distance[v] + 1
            queue.append(w)
print(distance.get(t, -1))
""",
            inputs=[
                "5 5\n1 2\n2 3\n3 4\n4 5\n1 5\n1 4\n",
                "3 1\n1 2\n1 3\n",
                "2 1\n1 2\n2 2\n",
                graph_input(101, 10, 12, "1 10\n"),
                graph_input(102, 20, 25, "3 17\n"),
                graph_input(103, 30, 28, "5 22\n"),
            ],
            viva_inputs=["4 3\n1 2\n2 3\n3 4\n1 4\n", "4 2\n1 2\n3 4\n1 3\n"],
        ),
        Version(
            title="Topological order of tasks",
            statement=(
                "The vertices are tasks and a directed edge u v means task u must come before "
                "task v; there are no cycles. Print a topological order with Kahn's algorithm, "
                "always taking the smallest-numbered task that is ready next.\n\n"
                + GRAPH_INPUT
                + " (directed, from u to v).\n\n"
                "Output: the tasks in topological order on one line, separated by spaces."
            ),
            solution="""import heapq

n, m = map(int, input().split())
after = {v: [] for v in range(1, n + 1)}
incoming = {v: 0 for v in range(1, n + 1)}
for _ in range(m):
    u, v = map(int, input().split())
    after[u].append(v)
    incoming[v] += 1
ready = [v for v in after if incoming[v] == 0]
heapq.heapify(ready)
order = []
while ready:
    v = heapq.heappop(ready)
    order.append(v)
    for w in after[v]:
        incoming[w] -= 1
        if incoming[w] == 0:
            heapq.heappush(ready, w)
print(*order)
""",
            inputs=[
                "4 3\n1 2\n1 3\n3 4\n",
                "1 0\n",
                "3 0\n",
                "5 4\n5 4\n4 3\n3 2\n2 1\n",
                graph_input(111, 8, 10, dag=True),
                graph_input(112, 15, 20, dag=True),
                graph_input(113, 25, 40, dag=True),
            ],
            viva_inputs=["3 2\n2 1\n3 1\n", "4 2\n1 3\n2 4\n"],
        ),
    ],
)

PAPER = Paper(
    subject="DSA",
    title="DSA Lab · Practical exam",
    languages=["cpp", "java", "python"],
    questions=[SORTING, LINKED_LIST, GRAPH],
    duration_minutes=120,
)
