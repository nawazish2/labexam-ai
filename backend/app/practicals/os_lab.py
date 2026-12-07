"""Operating Systems lab: CPU scheduling, page replacement, and deadlock/disk scheduling — the
core stdin/stdout programs every CSE OS lab practical covers."""

import random

from app.practicals import Paper, Question, Version


def proc_inputs(seed: int, *, with_pid: bool = False, with_priority: bool = False) -> list[str]:
    rng = random.Random(seed)
    cases = []
    for _ in range(6):
        n = rng.randint(4, 8)
        lines = [str(n)]
        for i in range(n):
            arrival = rng.randint(0, 8)
            burst = rng.randint(1, 9)
            if with_pid:
                lines.append(f"P{i + 1} {arrival} {burst}")
            elif with_priority:
                prio = rng.randint(1, 5)
                lines.append(f"{arrival} {burst} {prio}")
            else:
                lines.append(f"{arrival} {burst}")
        cases.append("\n".join(lines) + "\n")
    return cases


def rr_inputs(seed: int) -> list[str]:
    rng = random.Random(seed)
    cases = []
    for _ in range(6):
        n = rng.randint(4, 7)
        quantum = rng.randint(2, 4)
        lines = [f"{n} {quantum}"]
        for _ in range(n):
            arrival = rng.randint(0, 6)
            burst = rng.randint(1, 10)
            lines.append(f"{arrival} {burst}")
        cases.append("\n".join(lines) + "\n")
    return cases


def page_inputs(seed: int) -> list[str]:
    rng = random.Random(seed)
    cases = []
    for _ in range(6):
        frames = rng.randint(2, 4)
        length = rng.randint(10, 18)
        pages = [rng.randint(0, frames + 3) for _ in range(length)]
        cases.append(f"{frames} {length}\n" + " ".join(map(str, pages)) + "\n")
    return cases


def disk_inputs(seed: int, *, with_dir: bool = False, with_max: bool = False) -> list[str]:
    rng = random.Random(seed)
    cases = []
    for i in range(6):
        max_cyl = 199
        head = rng.randint(20, 175)
        n = rng.randint(5, 9)
        reqs = rng.sample(range(1, max_cyl), n)
        if with_dir:
            direction = "UP" if i % 2 == 0 else "DOWN"
            header = f"{max_cyl} {head} {direction} {n}"
        elif with_max:
            header = f"{max_cyl} {head} {n}"
        else:
            header = f"{head} {n}"
        cases.append(header + "\n" + " ".join(map(str, reqs)) + "\n")
    return cases


# Hand-crafted Banker's algorithm inputs covering both SAFE and UNSAFE states
BANKER_SAFE_INPUTS = [
    # Sample: classic Silberschatz 5-process safe state
    "5 3\n3 3 2\n7 5 3\n3 2 2\n9 0 2\n2 2 2\n4 3 3\n0 1 0\n2 0 0\n3 0 2\n2 1 1\n0 0 2\n",
    # Hidden 1: unsafe deadlock cycle
    "3 2\n0 0\n2 1\n1 2\n2 2\n1 0\n0 1\n1 1\n",
    # Hidden 2: safe, reverse order needed
    "4 3\n1 1 0\n5 4 3\n4 3 2\n3 2 1\n2 2 1\n2 1 1\n1 1 1\n1 1 0\n1 1 1\n",
    # Hidden 3: unsafe, insufficient R2
    "4 3\n1 0 2\n3 3 2\n2 2 2\n4 3 3\n2 2 1\n1 1 0\n1 0 1\n2 1 1\n0 0 1\n",
    # Hidden 4: safe with 4 resources
    "4 4\n1 5 2 0\n0 0 1 2\n1 7 5 0\n2 3 5 6\n0 6 5 2\n0 0 1 2\n1 0 0 0\n1 3 5 4\n0 6 3 2\n",
    # Hidden 5: safe, single resource tight fit
    "3 1\n2\n4\n6\n9\n2\n2\n3\n",
]

BANKER_REQUEST_INPUTS = [
    # Sample: P1 requests (1, 0, 2) -> GRANTED
    "5 3\n3 3 2\n7 5 3\n3 2 2\n9 0 2\n2 2 2\n4 3 3\n0 1 0\n2 0 0\n3 0 2\n2 1 1\n0 0 2\n1 1 0 2\n",
    # Hidden 1: exceeds need -> DENIED
    "5 3\n3 3 2\n7 5 3\n3 2 2\n9 0 2\n2 2 2\n4 3 3\n0 1 0\n2 0 0\n3 0 2\n2 1 1\n0 0 2\n1 2 2 2\n",
    # Hidden 2: exceeds available -> DENIED
    "5 3\n3 3 2\n7 5 3\n3 2 2\n9 0 2\n2 2 2\n4 3 3\n0 1 0\n2 0 0\n3 0 2\n2 1 1\n0 0 2\n4 3 3 0\n",
    # Hidden 3: fits available & need, stays safe -> GRANTED
    "5 3\n2 3 0\n7 5 3\n3 2 2\n9 0 2\n2 2 2\n4 3 3\n0 1 0\n3 0 2\n3 0 2\n2 1 1\n0 0 2\n0 0 2 0\n",
    # Hidden 4: fits available & need, leads to unsafe state -> DENIED
    "3 1\n2\n4\n5\n6\n1\n2\n2\n0 2\n",
    # Hidden 5: zero request on safe state -> GRANTED
    "3 2\n2 2\n3 2\n2 3\n4 4\n1 0\n1 1\n2 2\n2 1 1\n",
]


CPU_SCHEDULING = Question(
    title="CPU scheduling",
    fallbacks=[
        (
            "What is the convoy effect in FCFS scheduling, and which algorithm reduces it?",
            "Short processes wait behind a long CPU-bound process in FCFS; Shortest Job First "
            "or Round Robin reduces average waiting time.",
        ),
        (
            "In Round Robin scheduling, what goes wrong if the time quantum is too small or "
            "too large?",
            "Too small causes excessive context-switch overhead; too large makes Round Robin "
            "degrade into FCFS.",
        ),
    ],
    versions=[
        Version(
            title="FCFS scheduling: waiting and turnaround totals",
            statement=(
                "Simulate non-preemptive First-Come First-Served (FCFS) CPU scheduling. "
                "Processes are served in ascending order of arrival time (ties broken by input "
                "order). If the CPU is idle, time advances to the next arrival.\n\n"
                "Input: n on the first line, followed by n lines each containing "
                "`arrival burst`.\n\n"
                "Output: two integers on one line — the sum of waiting times and the sum of "
                "turnaround times across all n processes."
            ),
            solution=(
                "n = int(input())\n"
                "procs = []\n"
                "for i in range(n):\n"
                "    a, b = map(int, input().split())\n"
                "    procs.append((a, i, b))\n"
                "procs.sort()\n"
                "now = wait = turn = 0\n"
                "for a, _, b in procs:\n"
                "    if now < a:\n"
                "        now = a\n"
                "    wait += now - a\n"
                "    now += b\n"
                "    turn += now - a\n"
                "print(wait, turn)\n"
            ),
            inputs=proc_inputs(501),
            viva_inputs=["3\n0 4\n1 2\n2 1\n", "3\n2 3\n0 5\n6 2\n"],
        ),
        Version(
            title="Non-preemptive SJF: execution order and waiting time",
            statement=(
                "Simulate non-preemptive Shortest Job First (SJF) scheduling. Whenever the CPU "
                "is free, pick the arrived process with the smallest burst time (break ties by "
                "earlier arrival time, then input order). If no process has arrived yet, advance "
                "time to the earliest remaining arrival.\n\n"
                "Input: n on the first line, followed by n lines of `pid arrival burst`.\n\n"
                "Output: the execution order of PIDs separated by spaces on line 1, and the sum "
                "of waiting times on line 2."
            ),
            solution=(
                "n = int(input())\n"
                "procs = []\n"
                "for idx in range(n):\n"
                "    pid, a, b = input().split()\n"
                "    procs.append((pid, int(a), int(b), idx))\n"
                "done = [False] * n\n"
                "now = wait = 0\n"
                "order = []\n"
                "for _ in range(n):\n"
                "    ready = [i for i in range(n) if not done[i] and procs[i][1] <= now]\n"
                "    if not ready:\n"
                "        now = min(procs[i][1] for i in range(n) if not done[i])\n"
                "        ready = [i for i in range(n) if not done[i] and procs[i][1] <= now]\n"
                "    pick = min(ready, key=lambda i: (procs[i][2], procs[i][1], procs[i][3]))\n"
                "    done[pick] = True\n"
                "    pid, a, b, _ = procs[pick]\n"
                "    wait += now - a\n"
                "    now += b\n"
                "    order.append(pid)\n"
                "print(' '.join(order))\n"
                "print(wait)\n"
            ),
            inputs=proc_inputs(502, with_pid=True),
            viva_inputs=["3\nP1 0 6\nP2 1 2\nP3 2 3\n", "3\nP1 3 4\nP2 0 5\nP3 1 1\n"],
        ),
        Version(
            title="Round Robin scheduling: completion times",
            statement=(
                "Simulate Round Robin CPU scheduling with time quantum q. Processes are indexed "
                "0 to n − 1 in input order. When a process finishes a quantum at time t, any "
                "processes arriving at or before t enter the ready queue (in arrival, then index "
                "order) before the preempted process is re-queued.\n\n"
                "Input: `n q` on line 1, then n lines of `arrival burst`.\n\n"
                "Output: the completion time of process 0 through n − 1, space-separated "
                "on one line."
            ),
            solution=(
                "from collections import deque\n"
                "n, q = map(int, input().split())\n"
                "arr, rem = [], []\n"
                "for _ in range(n):\n"
                "    a, b = map(int, input().split())\n"
                "    arr.append(a)\n"
                "    rem.append(b)\n"
                "order = sorted(range(n), key=lambda i: (arr[i], i))\n"
                "ptr = 0\n"
                "ready = deque()\n"
                "comp = [0] * n\n"
                "now = 0\n"
                "done = 0\n"
                "while done < n:\n"
                "    if not ready:\n"
                "        now = max(now, arr[order[ptr]])\n"
                "    while ptr < n and arr[order[ptr]] <= now:\n"
                "        ready.append(order[ptr])\n"
                "        ptr += 1\n"
                "    cur = ready.popleft()\n"
                "    run = min(q, rem[cur])\n"
                "    now += run\n"
                "    rem[cur] -= run\n"
                "    while ptr < n and arr[order[ptr]] <= now:\n"
                "        ready.append(order[ptr])\n"
                "        ptr += 1\n"
                "    if rem[cur] > 0:\n"
                "        ready.append(cur)\n"
                "    else:\n"
                "        comp[cur] = now\n"
                "        done += 1\n"
                "print(' '.join(map(str, comp)))\n"
            ),
            inputs=rr_inputs(503),
            viva_inputs=["3 2\n0 5\n1 3\n2 1\n", "3 3\n0 4\n2 2\n4 5\n"],
        ),
        Version(
            title="Preemptive SRTF: waiting time and switches",
            statement=(
                "Simulate preemptive Shortest Remaining Time First (SRTF) scheduling unit by unit. "
                "At each integer time unit, run the arrived unfinished process with the smallest "
                "remaining time (tie-break by earlier arrival, then input order). Count a switch "
                "whenever the CPU runs a different process than the last non-idle process.\n\n"
                "Input: n on line 1, followed by n lines of `arrival burst`.\n\n"
                "Output: `total_waiting switches` on one line."
            ),
            solution=(
                "n = int(input())\n"
                "arr, burst = [], []\n"
                "for _ in range(n):\n"
                "    a, b = map(int, input().split())\n"
                "    arr.append(a)\n"
                "    burst.append(b)\n"
                "rem = burst[:]\n"
                "comp = [0] * n\n"
                "now = done = switches = 0\n"
                "prev = -1\n"
                "while done < n:\n"
                "    ready = [i for i in range(n) if rem[i] > 0 and arr[i] <= now]\n"
                "    if not ready:\n"
                "        now = min(arr[i] for i in range(n) if rem[i] > 0)\n"
                "        continue\n"
                "    cur = min(ready, key=lambda i: (rem[i], arr[i], i))\n"
                "    if prev != -1 and prev != cur:\n"
                "        switches += 1\n"
                "    prev = cur\n"
                "    rem[cur] -= 1\n"
                "    now += 1\n"
                "    if rem[cur] == 0:\n"
                "        comp[cur] = now\n"
                "        done += 1\n"
                "wait = sum(comp[i] - arr[i] - burst[i] for i in range(n))\n"
                "print(wait, switches)\n"
            ),
            inputs=proc_inputs(504),
            viva_inputs=["3\n0 7\n1 3\n2 1\n", "3\n0 4\n2 2\n3 1\n"],
        ),
        Version(
            title="Non-preemptive priority scheduling: totals",
            statement=(
                "Simulate non-preemptive priority scheduling where a smaller priority number means "
                "higher priority. When the CPU is free, select the arrived process with the lowest "
                "priority number (ties broken by earlier arrival, then input order).\n\n"
                "Input: n on line 1, followed by n lines of `arrival burst priority`.\n\n"
                "Output: `total_waiting total_turnaround` on one line."
            ),
            solution=(
                "n = int(input())\n"
                "procs = []\n"
                "for i in range(n):\n"
                "    a, b, p = map(int, input().split())\n"
                "    procs.append((a, b, p, i))\n"
                "done = [False] * n\n"
                "now = wait = turn = 0\n"
                "for _ in range(n):\n"
                "    ready = [i for i in range(n) if not done[i] and procs[i][0] <= now]\n"
                "    if not ready:\n"
                "        now = min(procs[i][0] for i in range(n) if not done[i])\n"
                "        ready = [i for i in range(n) if not done[i] and procs[i][0] <= now]\n"
                "    pick = min(ready, key=lambda i: (procs[i][2], procs[i][0], procs[i][3]))\n"
                "    done[pick] = True\n"
                "    a, b, _, _ = procs[pick]\n"
                "    wait += now - a\n"
                "    now += b\n"
                "    turn += now - a\n"
                "print(wait, turn)\n"
            ),
            inputs=proc_inputs(505, with_priority=True),
            viva_inputs=["3\n0 4 2\n1 3 1\n2 2 3\n", "3\n0 5 3\n0 2 1\n1 4 2\n"],
        ),
    ],
)


PAGE_REPLACEMENT = Question(
    title="Page replacement",
    fallbacks=[
        (
            "What is Belady's anomaly, and why does LRU never suffer from it while FIFO can?",
            "Adding more frames can increase page faults in FIFO; LRU has the stack inclusion "
            "property, so pages in k frames are always a subset of pages in k + 1 frames.",
        ),
        (
            "Why can't an operating system run Optimal page replacement directly in practice?",
            "Optimal requires knowing future page references ahead of time, so real kernels "
            "approximate LRU using hardware reference bits (such as the Clock algorithm).",
        ),
    ],
    versions=[
        Version(
            title="FIFO page replacement: fault count",
            statement=(
                "Simulate First-In First-Out (FIFO) page replacement on an initially empty memory "
                "of f frames. When a page fault occurs and all frames are full, evict the page "
                "that was loaded earliest.\n\n"
                "Input: `f n` on line 1, followed by n space-separated page numbers on line 2.\n\n"
                "Output: the total number of page faults."
            ),
            solution=(
                "from collections import deque\n"
                "f, _ = map(int, input().split())\n"
                "pages = list(map(int, input().split()))\n"
                "q = deque()\n"
                "in_mem = set()\n"
                "faults = 0\n"
                "for p in pages:\n"
                "    if p in in_mem:\n"
                "        continue\n"
                "    faults += 1\n"
                "    if len(q) == f:\n"
                "        in_mem.remove(q.popleft())\n"
                "    q.append(p)\n"
                "    in_mem.add(p)\n"
                "print(faults)\n"
            ),
            inputs=page_inputs(511),
            viva_inputs=["3 8\n1 2 3 4 1 2 5 1\n", "2 6\n0 1 2 0 1 2\n"],
        ),
        Version(
            title="LRU page replacement: fault count",
            statement=(
                "Simulate Least Recently Used (LRU) page replacement on an initially empty memory "
                "of f frames. On a fault when full, evict the page whose most recent use is "
                "oldest.\n\n"
                "Input: `f n` on line 1, followed by n space-separated page numbers on line 2.\n\n"
                "Output: the total number of page faults."
            ),
            solution=(
                "f, _ = map(int, input().split())\n"
                "pages = list(map(int, input().split()))\n"
                "last = {}\n"
                "faults = 0\n"
                "for t, p in enumerate(pages):\n"
                "    if p not in last:\n"
                "        faults += 1\n"
                "        if len(last) == f:\n"
                "            victim = min(last, key=last.get)\n"
                "            del last[victim]\n"
                "    last[p] = t\n"
                "print(faults)\n"
            ),
            inputs=page_inputs(512),
            viva_inputs=["3 8\n1 2 3 1 4 2 5 1\n", "2 7\n1 2 1 3 1 2 3\n"],
        ),
        Version(
            title="Optimal page replacement: fault count",
            statement=(
                "Simulate Optimal (Belady) page replacement on f initially empty frames. On a "
                "fault when memory is full, evict the resident page whose next use in the "
                "remaining reference string is farthest in the future (a page never used again "
                "has distance infinity; break ties by evicting the smallest page number).\n\n"
                "Input: `f n` on line 1, followed by n space-separated page numbers on line 2.\n\n"
                "Output: the total number of page faults."
            ),
            solution=(
                "f, n = map(int, input().split())\n"
                "pages = list(map(int, input().split()))\n"
                "mem = set()\n"
                "faults = 0\n"
                "for i, p in enumerate(pages):\n"
                "    if p in mem:\n"
                "        continue\n"
                "    faults += 1\n"
                "    if len(mem) == f:\n"
                "        def dist(page):\n"
                "            for j in range(i + 1, n):\n"
                "                if pages[j] == page:\n"
                "                    return (j, -page)\n"
                "            return (10**9, -page)\n"
                "        victim = max(mem, key=dist)\n"
                "        mem.remove(victim)\n"
                "    mem.add(p)\n"
                "print(faults)\n"
            ),
            inputs=page_inputs(513),
            viva_inputs=["3 9\n7 0 1 2 0 3 0 4 2\n", "2 6\n1 2 3 1 2 3\n"],
        ),
        Version(
            title="Clock (second-chance) page replacement: fault count",
            statement=(
                "Simulate the Clock (second-chance) algorithm with f frames arranged in a circle "
                "and a hand initially at frame 0. Each loaded page starts with reference bit 1; "
                "a hit sets its reference bit to 1 without moving the hand. On a fault while empty "
                "frames exist, place the page at the hand and advance the hand mod f. When full, "
                "scan from the hand: if the frame's bit is 1, clear it to 0 and advance; if 0, "
                "replace it with the new page (bit 1) and advance the hand.\n\n"
                "Input: `f n` on line 1, followed by n space-separated page numbers on line 2.\n\n"
                "Output: the total number of page faults."
            ),
            solution=(
                "f, _ = map(int, input().split())\n"
                "pages = list(map(int, input().split()))\n"
                "slots = [None] * f\n"
                "ref = [0] * f\n"
                "hand = faults = 0\n"
                "for p in pages:\n"
                "    if p in slots:\n"
                "        ref[slots.index(p)] = 1\n"
                "        continue\n"
                "    faults += 1\n"
                "    while slots[hand] is not None and ref[hand] == 1:\n"
                "        ref[hand] = 0\n"
                "        hand = (hand + 1) % f\n"
                "    slots[hand] = p\n"
                "    ref[hand] = 1\n"
                "    hand = (hand + 1) % f\n"
                "print(faults)\n"
            ),
            inputs=page_inputs(514),
            viva_inputs=["3 8\n1 2 3 1 4 2 5 1\n", "3 7\n0 1 2 0 3 1 4\n"],
        ),
        Version(
            title="LFU page replacement: fault count",
            statement=(
                "Simulate Least Frequently Used (LFU) page replacement on f initially empty "
                "frames. Each resident page tracks how many times it has been referenced since it "
                "was loaded (starting at 1). On a hit, increment its count. On a fault when full, "
                "evict the resident page with the smallest count (break ties by evicting the page "
                "loaded earliest).\n\n"
                "Input: `f n` on line 1, followed by n space-separated page numbers on line 2.\n\n"
                "Output: the total number of page faults."
            ),
            solution=(
                "f, _ = map(int, input().split())\n"
                "pages = list(map(int, input().split()))\n"
                "mem = {}  # page -> [count, loaded_at]\n"
                "faults = 0\n"
                "for t, p in enumerate(pages):\n"
                "    if p in mem:\n"
                "        mem[p][0] += 1\n"
                "        continue\n"
                "    faults += 1\n"
                "    if len(mem) == f:\n"
                "        victim = min(mem, key=lambda k: (mem[k][0], mem[k][1]))\n"
                "        del mem[victim]\n"
                "    mem[p] = [1, t]\n"
                "print(faults)\n"
            ),
            inputs=page_inputs(515),
            viva_inputs=["3 9\n1 2 1 3 1 4 2 4 5\n", "2 6\n1 1 2 3 2 4\n"],
        ),
    ],
)


DEADLOCK_AND_DISK = Question(
    title="Deadlock and disk scheduling",
    fallbacks=[
        (
            "What are the four necessary conditions for deadlock, and which one does Banker's "
            "algorithm address?",
            "Mutual exclusion, hold and wait, no preemption, and circular wait; Banker's "
            "algorithm performs deadlock avoidance by ensuring a safe sequence always exists.",
        ),
        (
            "Why does SCAN (elevator) disk scheduling prevent starvation compared to SSTF?",
            "SSTF can keep serving nearby requests and starve distant cylinders indefinitely, "
            "whereas SCAN sweeps monotonically across the disk so every cylinder is reached.",
        ),
    ],
    versions=[
        Version(
            title="Banker's algorithm: safe sequence",
            statement=(
                "Run Banker's safety check for n processes (0 to n − 1) and m resource types. "
                "At each step, pick the smallest unfinished process index i whose remaining need "
                "`max[i] − alloc[i]` is component-wise <= `work`, then add `alloc[i]` to "
                "`work`.\n\n"
                "Input: `n m` on line 1; `available` (m ints) on line 2; `max` matrix (n lines "
                "of m ints); `allocation` matrix (n lines of m ints).\n\n"
                "Output: `SAFE` on line 1 and the space-separated process indices on line 2; "
                "otherwise print `UNSAFE`."
            ),
            solution=(
                "n, m = map(int, input().split())\n"
                "work = list(map(int, input().split()))\n"
                "mx = [list(map(int, input().split())) for _ in range(n)]\n"
                "al = [list(map(int, input().split())) for _ in range(n)]\n"
                "need = [[mx[i][j] - al[i][j] for j in range(m)] for i in range(n)]\n"
                "done = [False] * n\n"
                "seq = []\n"
                "while len(seq) < n:\n"
                "    picked = -1\n"
                "    for i in range(n):\n"
                "        if not done[i] and all(need[i][j] <= work[j] for j in range(m)):\n"
                "            picked = i\n"
                "            break\n"
                "    if picked == -1:\n"
                "        break\n"
                "    done[picked] = True\n"
                "    seq.append(picked)\n"
                "    for j in range(m):\n"
                "        work[j] += al[picked][j]\n"
                "if len(seq) == n:\n"
                "    print('SAFE')\n"
                "    print(' '.join(map(str, seq)))\n"
                "else:\n"
                "    print('UNSAFE')\n"
            ),
            inputs=BANKER_SAFE_INPUTS,
            viva_inputs=[
                "3 2\n1 1\n2 2\n3 2\n2 1\n1 0\n1 1\n0 1\n",
                "2 1\n0\n2\n2\n1\n1\n",
            ],
        ),
        Version(
            title="Banker's algorithm: resource request check",
            statement=(
                "Given the current resource state and a new request from process p, decide "
                "whether Banker's algorithm grants it. A request is granted only if "
                "`req <= need[p]`, "
                "`req <= available`, and the resulting state after tentatively allocating `req` "
                "is safe.\n\n"
                "Input: `n m`, `available` (m ints), `max` (n lines), `allocation` (n lines), "
                "and a final line `p req_0 ... req_{m-1}`.\n\n"
                "Output: `GRANTED` or `DENIED`."
            ),
            solution=(
                "n, m = map(int, input().split())\n"
                "avail = list(map(int, input().split()))\n"
                "mx = [list(map(int, input().split())) for _ in range(n)]\n"
                "al = [list(map(int, input().split())) for _ in range(n)]\n"
                "last = list(map(int, input().split()))\n"
                "p, req = last[0], last[1:]\n"
                "need = [[mx[i][j] - al[i][j] for j in range(m)] for i in range(n)]\n"
                "if any(req[j] > need[p][j] or req[j] > avail[j] for j in range(m)):\n"
                "    print('DENIED')\n"
                "else:\n"
                "    work = [avail[j] - req[j] for j in range(m)]\n"
                "    al[p] = [al[p][j] + req[j] for j in range(m)]\n"
                "    need[p] = [need[p][j] - req[j] for j in range(m)]\n"
                "    done = [False] * n\n"
                "    while True:\n"
                "        progressed = False\n"
                "        for i in range(n):\n"
                "            if not done[i] and all(need[i][j] <= work[j] for j in range(m)):\n"
                "                done[i] = True\n"
                "                for j in range(m):\n"
                "                    work[j] += al[i][j]\n"
                "                progressed = True\n"
                "        if not progressed:\n"
                "            break\n"
                "    print('GRANTED' if all(done) else 'DENIED')\n"
            ),
            inputs=BANKER_REQUEST_INPUTS,
            viva_inputs=[
                "3 1\n3\n4\n5\n6\n1\n2\n2\n0 1\n",
                "3 1\n1\n4\n5\n6\n1\n2\n2\n0 1\n",
            ],
        ),
        Version(
            title="SSTF disk scheduling: total head movement",
            statement=(
                "Simulate Shortest Seek Time First (SSTF) disk scheduling. Starting at cylinder "
                "`head`, repeatedly serve the unserved request with the smallest `|cyl − head|` "
                "(break ties by picking the smaller cylinder number), moving the head there.\n\n"
                "Input: `head n` on line 1, followed by n cylinder numbers on line 2.\n\n"
                "Output: the total head movement (sum of seek distances)."
            ),
            solution=(
                "head, _ = map(int, input().split())\n"
                "reqs = list(map(int, input().split()))\n"
                "move = 0\n"
                "while reqs:\n"
                "    pick = min(range(len(reqs)), key=lambda i: (abs(reqs[i] - head), reqs[i]))\n"
                "    nxt = reqs.pop(pick)\n"
                "    move += abs(nxt - head)\n"
                "    head = nxt\n"
                "print(move)\n"
            ),
            inputs=disk_inputs(523),
            viva_inputs=["50 5\n82 170 43 140 24\n", "100 4\n55 150 90 120\n"],
        ),
        Version(
            title="SCAN (elevator) disk scheduling: head movement",
            statement=(
                "Simulate SCAN disk scheduling on cylinders 0 through `max_cyl`. Starting at "
                "`head` moving in `dir` (`UP` toward `max_cyl` or `DOWN` toward 0), serve all "
                "requests in that direction. If any requests remain on the opposite side, move "
                "all the way to the boundary (`max_cyl` for `UP`, 0 for `DOWN`), then reverse and "
                "serve the remaining requests.\n\n"
                "Input: `max_cyl head dir n` on line 1, followed by n cylinder numbers on "
                "line 2.\n\n"
                "Output: the total head movement."
            ),
            solution=(
                "parts = input().split()\n"
                "max_cyl, head, direction = int(parts[0]), int(parts[1]), parts[2]\n"
                "reqs = sorted(map(int, input().split()))\n"
                "left = [r for r in reqs if r < head]\n"
                "right = [r for r in reqs if r >= head]\n"
                "stops = []\n"
                "if direction == 'UP':\n"
                "    stops.extend(right)\n"
                "    if left:\n"
                "        stops.append(max_cyl)\n"
                "        stops.extend(reversed(left))\n"
                "else:\n"
                "    stops.extend(reversed(left))\n"
                "    if right:\n"
                "        stops.append(0)\n"
                "        stops.extend(right)\n"
                "move = 0\n"
                "cur = head\n"
                "for s in stops:\n"
                "    move += abs(s - cur)\n"
                "    cur = s\n"
                "print(move)\n"
            ),
            inputs=disk_inputs(524, with_dir=True),
            viva_inputs=["199 50 UP 5\n82 170 43 140 24\n", "199 50 DOWN 5\n82 170 43 140 24\n"],
        ),
        Version(
            title="C-SCAN disk scheduling: head movement",
            statement=(
                "Simulate Circular SCAN (C-SCAN) disk scheduling moving upward on cylinders 0 "
                "through `max_cyl`. Serve all requests >= `head` in ascending order. If any "
                "requests < `head` remain, move to `max_cyl`, jump back to 0 (adding `max_cyl` "
                "to head movement), and serve the remaining requests in ascending order.\n\n"
                "Input: `max_cyl head n` on line 1, followed by n cylinder numbers on line 2.\n\n"
                "Output: the total head movement."
            ),
            solution=(
                "max_cyl, head, _ = map(int, input().split())\n"
                "reqs = sorted(map(int, input().split()))\n"
                "left = [r for r in reqs if r < head]\n"
                "right = [r for r in reqs if r >= head]\n"
                "stops = list(right)\n"
                "if left:\n"
                "    stops.append(max_cyl)\n"
                "    stops.append(0)\n"
                "    stops.extend(left)\n"
                "move = 0\n"
                "cur = head\n"
                "for s in stops:\n"
                "    move += abs(s - cur)\n"
                "    cur = s\n"
                "print(move)\n"
            ),
            inputs=disk_inputs(525, with_max=True),
            viva_inputs=["199 50 5\n82 170 43 140 24\n", "199 120 4\n10 40 150 180\n"],
        ),
    ],
)


PAPER = Paper(
    subject="OS",
    title="Operating Systems Lab · Practical exam",
    languages=["cpp", "java", "python", "c"],
    questions=[CPU_SCHEDULING, PAGE_REPLACEMENT, DEADLOCK_AND_DISK],
)
