"""Computer Networks lab: error detection (CRC, Hamming code, checksum), routing algorithms and
IP addressing, the programs a CN lab file has."""

import random

from app.practicals import Paper, Question, Version


def bits(rng: random.Random, length: int) -> str:
    return "".join(rng.choice("01") for _ in range(length))


GENERATORS = ["1011", "1101", "10011", "11001", "100101", "110101"]


def crc_inputs(seed: int) -> list[str]:
    rng = random.Random(seed)
    return [f"{bits(rng, rng.randint(6, 24))}\n{rng.choice(GENERATORS)}\n" for _ in range(5)]


def remainder(data: str, generator: str) -> str:
    """For building received frames with and without errors."""
    padded = list(data + "0" * (len(generator) - 1))
    for i in range(len(data)):
        if padded[i] == "1":
            for j, bit in enumerate(generator):
                padded[i + j] = str(int(padded[i + j]) ^ int(bit))
    return "".join(padded[-(len(generator) - 1) :])


def received_inputs(seed: int) -> list[str]:
    rng = random.Random(seed)
    inputs = []
    for i in range(6):
        data, generator = bits(rng, rng.randint(6, 20)), rng.choice(GENERATORS)
        frame = list(data + remainder(data, generator))
        if i % 2:  # every other frame has an error
            spot = rng.randrange(len(frame))
            frame[spot] = "1" if frame[spot] == "0" else "0"
        inputs.append(f"{''.join(frame)}\n{generator}\n")
    return inputs


def hamming(data: str) -> str:
    m = len(data)
    r = 0
    while 2**r < m + r + 1:
        r += 1
    code = [0] * (m + r + 1)
    it = iter(data)
    for position in range(1, m + r + 1):
        if position & (position - 1):
            code[position] = int(next(it))
    for k in range(r):
        p = 2**k
        code[p] = sum(code[i] for i in range(1, m + r + 1) if i & p) % 2
    return "".join(map(str, code[1:]))


def hamming_received(seed: int) -> list[str]:
    rng = random.Random(seed)
    inputs = []
    for i in range(6):
        code = list(hamming(bits(rng, rng.randint(4, 16))))
        if i % 3:  # two of every three have one flipped bit
            spot = rng.randrange(len(code))
            code[spot] = "1" if code[spot] == "0" else "0"
        inputs.append("".join(code) + "\n")
    return inputs


XOR_DIVIDE = """def divide(bits, generator):
    bits = list(bits)
    for i in range(len(bits) - len(generator) + 1):
        if bits[i] == "1":
            for j, g in enumerate(generator):
                bits[i + j] = "0" if bits[i + j] == g else "1"
    return "".join(bits[-(len(generator) - 1):])
"""

ERROR_DETECTION = Question(
    title="Error detection",
    fallbacks=[
        (
            "Why does the sender add redundant bits, and how does the receiver use them?",
            "The extra bits are worked out from the data; the receiver repeats the work and a "
            "mismatch shows the data changed.",
        ),
        (
            "Which errors can your method miss? Give an example.",
            "For example two flipped bits for a simple parity or Hamming check, or an error pattern "
            "that is a multiple of the CRC generator.",
        ),
    ],
    versions=[
        Version(
            title="CRC: the codeword to send",
            statement=(
                "The sender appends a CRC to the data: append (length of the generator − 1) "
                "zeros, divide by the generator with modulo-2 (XOR) division, and the remainder "
                "is the CRC.\n\n"
                "Input: the first line has the data bits, the second line the generator bits "
                "(it starts with 1).\n\n"
                "Output: the remainder on the first line, the codeword to send (data followed by "
                "the remainder) on the second."
            ),
            solution=XOR_DIVIDE
            + """data, generator = input().strip(), input().strip()
crc = divide(data + "0" * (len(generator) - 1), generator)
print(crc)
print(data + crc)
""",
            inputs=["100100\n1101\n", "1\n11\n", "0000\n1011\n", *crc_inputs(701)],
            viva_inputs=["1010\n1011\n", "1111\n101\n"],
        ),
        Version(
            title="CRC: checking a received frame",
            statement=(
                "The receiver checks a frame with its CRC: divide the whole frame by the "
                "generator with modulo-2 (XOR) division. A remainder of all zeros means no error "
                "was found.\n\n"
                "Input: the first line has the received frame bits, the second line the "
                "generator bits (it starts with 1).\n\n"
                'Output: the remainder on the first line, then "No error" or "Error '
                'detected".'
            ),
            solution=XOR_DIVIDE
            + """frame, generator = input().strip(), input().strip()
rest = divide(frame, generator)
print(rest)
print("No error" if set(rest) <= {"0"} else "Error detected")
""",
            inputs=["100100001\n1101\n", "100100011\n1101\n", "11\n11\n", *received_inputs(711)],
            viva_inputs=["1010011\n1011\n", "1010111\n1011\n"],
        ),
        Version(
            title="Hamming code: encoding",
            statement=(
                "Encode the data with a Hamming code using even parity. Number the code bits "
                "from 1 on the left; the positions that are powers of two (1, 2, 4, 8, ...) hold "
                "parity bits and the others hold the data bits in order. Use the fewest parity "
                "bits r with 2^r ≥ m + r + 1, for m data bits. Parity bit p covers every "
                "position whose number has bit p set.\n\n"
                "Input: one line of data bits (1 to 26 bits).\n\n"
                "Output: the number of parity bits on the first line, the code word on the "
                "second."
            ),
            solution="""data = input().strip()
m = len(data)
r = 0
while 2 ** r < m + r + 1:
    r += 1
n = m + r
code = [0] * (n + 1)
it = iter(data)
for position in range(1, n + 1):
    if position & (position - 1):
        code[position] = int(next(it))
for k in range(r):
    p = 2 ** k
    code[p] = sum(code[i] for i in range(1, n + 1) if i & p) % 2
print(r)
print("".join(map(str, code[1:])))
""",
            inputs=[
                "1011\n",
                "1\n",
                "0000\n",
                "1101001\n",
                "11111111\n",
                "1010101010101010\n",
                "10011010110\n",
            ],
            viva_inputs=["0110\n", "1001\n"],
        ),
        Version(
            title="Hamming code: finding the error",
            statement=(
                "A Hamming code word (even parity, parity bits at the positions 1, 2, 4, 8, ... "
                "counted from 1 on the left) arrives with at most one bit flipped. Recompute "
                "each parity check; the positions of the failed checks add up to the position "
                "of the wrong bit.\n\n"
                "Input: one line, the received code word (3 to 31 bits).\n\n"
                "Output: the position of the wrong bit, or 0 if there is none, on the first "
                "line; the corrected code word on the second."
            ),
            solution="""code = [0] + [int(b) for b in input().strip()]
n = len(code) - 1
error, p = 0, 1
while p <= n:
    if sum(code[i] for i in range(1, n + 1) if i & p) % 2:
        error += p
    p *= 2
if error:
    code[error] ^= 1
print(error)
print("".join(map(str, code[1:])))
""",
            inputs=["1010101\n", "0110011\n", "000\n", *hamming_received(731)],
            viva_inputs=["0110010\n", "1111111\n"],
        ),
        Version(
            title="Internet checksum",
            statement=(
                "Work out the 16-bit Internet checksum of some 16-bit words: add them with "
                "one's-complement addition (a carry out of the top bit is added back in at the "
                "bottom), then flip every bit of the sum.\n\n"
                "Input: the first line has n (1 ≤ n ≤ 50); the second line n words, each four "
                "hexadecimal digits such as 4500 or B1E6.\n\n"
                "Output: the sum before flipping on the first line, the checksum on the second, "
                "each as four uppercase hexadecimal digits."
            ),
            solution="""input()
total = 0
for word in input().split():
    total += int(word, 16)
    total = (total & 0xFFFF) + (total >> 16)
print(f"{total:04X}")
print(f"{~total & 0xFFFF:04X}")
""",
            inputs=[
                "2\n4500 0073\n",
                "1\nFFFF\n",
                "2\n0000 0000\n",
                "9\n4500 0073 0000 4000 4011 0000 C0A8 0001 C0A8\n",
                "3\nFFFF FFFF 0001\n",
                "12\n"
                + " ".join(f"{random.Random(741 + i).randrange(65536):04X}" for i in range(12))
                + "\n",
                "30\n"
                + " ".join(f"{random.Random(742 + i).randrange(65536):04X}" for i in range(30))
                + "\n",
            ],
            viva_inputs=["2\n0001 0002\n", "2\n8000 8000\n"],
        ),
    ],
)


def network(seed: int, n: int, m: int, low: int = 1, high: int = 20, connected: bool = True) -> str:
    rng = random.Random(seed)
    edges = {}
    if connected:  # a random tree first, so every router is reachable
        for v in range(2, n + 1):
            edges[(rng.randint(1, v - 1), v)] = rng.randint(low, high)
    while len(edges) < m:
        u, v = sorted(rng.sample(range(1, n + 1), 2))
        edges.setdefault((u, v), rng.randint(low, high))
    lines = [f"{n} {len(edges)}", *(f"{u} {v} {w}" for (u, v), w in edges.items())]
    return "\n".join(lines) + "\n"


ROUTING_INPUT = (
    "Input: the first line has n and m, the number of routers (numbered 1 to n, n ≤ 50) and "
    "links; then m lines, each a link u v cost, which works both ways (costs are positive "
    "whole numbers)"
)
READ_NETWORK = """n, m = map(int, input().split())
links = {v: [] for v in range(1, n + 1)}
for _ in range(m):
    u, v, w = map(int, input().split())
    links[u].append((v, w))
    links[v].append((u, w))
"""
DIJKSTRA = """import heapq


def dijkstra(source):
    distance = {v: None for v in links}
    distance[source] = 0
    queue = [(0, source)]
    while queue:
        d, v = heapq.heappop(queue)
        if d > distance[v]:
            continue
        for w, cost in links[v]:
            if distance[w] is None or d + cost < distance[w]:
                distance[w] = d + cost
                heapq.heappush(queue, (d + cost, w))
    return distance
"""

ROUTING = Question(
    title="Routing algorithms",
    fallbacks=[
        (
            "Why does Dijkstra's algorithm need positive link costs?",
            "It fixes a router's distance once it is taken from the queue; a negative link later "
            "could make that distance shorter.",
        ),
        (
            "How does a router use your table to forward a packet?",
            "It looks up the destination and sends the packet to the next hop on the shortest path.",
        ),
    ],
    versions=[
        Version(
            title="Dijkstra: shortest distances",
            statement=(
                "Use Dijkstra's algorithm to find the cost of the cheapest path from a source "
                "router to every router, as a link-state router does.\n\n"
                + ROUTING_INPUT
                + "; then a line with the source s.\n\n"
                'Output: one line per router from 1 to n, "router cost", with INF for a router '
                "that can't be reached."
            ),
            solution=READ_NETWORK
            + DIJKSTRA
            + """distance = dijkstra(int(input()))
for v in range(1, n + 1):
    print(v, "INF" if distance[v] is None else distance[v])
""",
            inputs=[
                "4 4\n1 2 4\n1 3 1\n3 2 2\n2 4 5\n1\n",
                "1 0\n1\n",
                "3 1\n1 2 7\n3\n",
                network(801, 8, 12) + "3\n",
                network(802, 15, 25) + "1\n",
                network(803, 30, 50, connected=False) + "7\n",
            ],
            viva_inputs=["3 3\n1 2 5\n2 3 1\n1 3 9\n1\n", "4 2\n1 2 1\n3 4 1\n1\n"],
        ),
        Version(
            title="Routing table with next hops",
            statement=(
                "Build the routing table of router s: for every other router, the cost of the "
                "cheapest path and the next hop, the neighbour of s that the packet goes to "
                "first. If several neighbours start a cheapest path, take the lowest-numbered "
                "one.\n\n" + ROUTING_INPUT + "; then a line with s.\n\n"
                'Output: one line per router other than s, from 1 to n: "router cost nexthop", '
                'or "router INF -" if it can\'t be reached.'
            ),
            solution=READ_NETWORK
            + DIJKSTRA
            + """s = int(input())
table = {v: dijkstra(v) for v in links}
for t in range(1, n + 1):
    if t == s:
        continue
    best = table[s][t]
    if best is None:
        print(t, "INF", "-")
        continue
    hop = min(v for v, cost in links[s] if table[v][t] is not None and cost + table[v][t] == best)
    print(t, best, hop)
""",
            inputs=[
                "4 4\n1 2 4\n1 3 1\n3 2 2\n2 4 5\n1\n",
                "2 1\n1 2 3\n2\n",
                "3 1\n1 2 7\n1\n",
                network(811, 8, 12, 1, 5) + "3\n",
                network(812, 15, 25, 1, 4) + "1\n",
                network(813, 25, 40, connected=False) + "4\n",
            ],
            viva_inputs=["3 3\n1 2 1\n2 3 1\n1 3 2\n1\n", "4 3\n1 2 1\n2 3 1\n3 4 1\n4\n"],
        ),
        Version(
            title="Bellman-Ford with negative costs",
            statement=(
                "Here the links are one-way and a cost may be negative. Use the Bellman-Ford "
                "algorithm (as in distance-vector routing) to find the cheapest cost from the "
                "source to every router, and report a negative cycle reachable from the source "
                "if there is one.\n\n"
                "Input: the first line has n and m (n ≤ 50); then m lines, each a one-way link "
                "u v cost from u to v (whole numbers, possibly negative); then a line with the "
                "source s.\n\n"
                'Output: "NEGATIVE CYCLE" if a negative cycle can be reached from s; '
                'otherwise one line per router from 1 to n, "router cost", INF if it can\'t be '
                "reached."
            ),
            solution="""n, m = map(int, input().split())
links = [tuple(map(int, input().split())) for _ in range(m)]
s = int(input())
distance = [None] * (n + 1)
distance[s] = 0
for _ in range(n - 1):
    for u, v, w in links:
        if distance[u] is not None and (distance[v] is None or distance[u] + w < distance[v]):
            distance[v] = distance[u] + w
if any(distance[u] is not None and distance[u] + w < distance[v] for u, v, w in links):
    print("NEGATIVE CYCLE")
else:
    for v in range(1, n + 1):
        print(v, "INF" if distance[v] is None else distance[v])
""",
            inputs=[
                "4 4\n1 2 4\n1 3 5\n3 2 -3\n2 4 2\n1\n",
                "3 3\n1 2 1\n2 3 -2\n3 2 1\n1\n",
                "1 0\n1\n",
                "3 2\n2 3 -5\n3 1 2\n1\n",
                "6 8\n1 2 6\n1 3 7\n2 4 5\n3 4 -3\n4 2 -2\n2 5 -4\n3 5 9\n5 6 7\n1\n",
                "5 6\n1 2 3\n2 3 4\n3 4 -2\n4 5 1\n5 3 -4\n1 5 10\n1\n",
                "5 5\n2 1 -1\n1 3 2\n3 4 -1\n4 5 3\n2 5 10\n2\n",
            ],
            viva_inputs=["3 2\n1 2 2\n2 3 -1\n1\n", "2 2\n1 2 1\n2 1 -2\n1\n"],
        ),
        Version(
            title="Cheapest cabling: minimum spanning tree",
            statement=(
                "Every router must be joined into one network using the given links, at the "
                "least total cost. Find the cost of a minimum spanning tree with Prim's or "
                "Kruskal's algorithm.\n\n"
                + ROUTING_INPUT
                + ".\n\nOutput: the total cost of the minimum spanning tree, or "
                "IMPOSSIBLE if the routers can't all be joined."
            ),
            solution="""n, m = map(int, input().split())
links = sorted((w, u, v) for u, v, w in (map(int, input().split()) for _ in range(m)))
parent = list(range(n + 1))


def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


total = joined = 0
for w, u, v in links:
    a, b = find(u), find(v)
    if a != b:
        parent[a] = b
        total += w
        joined += 1
print(total if joined == n - 1 else "IMPOSSIBLE")
""",
            inputs=[
                "4 5\n1 2 1\n2 3 4\n1 3 3\n3 4 2\n2 4 5\n",
                "1 0\n",
                "3 1\n1 2 5\n",
                network(831, 8, 14),
                network(832, 20, 40),
                network(833, 40, 80, 1, 99),
                network(834, 10, 7, connected=False),
            ],
            viva_inputs=["3 3\n1 2 1\n2 3 2\n1 3 3\n", "4 2\n1 2 1\n3 4 1\n"],
        ),
        Version(
            title="All-pairs costs: Floyd-Warshall",
            statement=(
                "Work out the cheapest cost between every pair of routers with the "
                "Floyd-Warshall algorithm.\n\n"
                + ROUTING_INPUT
                + ".\n\nOutput: n lines of n values separated by spaces: row i, "
                "column j is the cheapest cost from router i to router j (0 on the diagonal, INF "
                "if j can't be reached)."
            ),
            solution="""n, m = map(int, input().split())
INF = float("inf")
d = [[0 if i == j else INF for j in range(n + 1)] for i in range(n + 1)]
for _ in range(m):
    u, v, w = map(int, input().split())
    d[u][v] = d[v][u] = min(d[u][v], w)
for k in range(1, n + 1):
    for i in range(1, n + 1):
        for j in range(1, n + 1):
            if d[i][k] + d[k][j] < d[i][j]:
                d[i][j] = d[i][k] + d[k][j]
for i in range(1, n + 1):
    print(*("INF" if d[i][j] == INF else d[i][j] for j in range(1, n + 1)))
""",
            inputs=[
                "4 4\n1 2 4\n1 3 1\n3 2 2\n2 4 5\n",
                "1 0\n",
                "3 1\n1 2 7\n",
                network(841, 6, 9),
                network(842, 10, 18),
                network(843, 12, 10, connected=False),
            ],
            viva_inputs=["3 2\n1 2 3\n2 3 4\n", "3 3\n1 2 5\n2 3 1\n1 3 2\n"],
        ),
    ],
)


def address(rng: random.Random) -> str:
    return ".".join(str(rng.randint(0, 255)) for _ in range(4))


def to_mask(prefix: int) -> str:
    value = (0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF
    return ".".join(str((value >> shift) & 255) for shift in (24, 16, 8, 0))


def cidr_inputs(seed: int) -> list[str]:
    rng = random.Random(seed)
    return [f"{address(rng)}/{rng.randint(8, 30)}\n" for _ in range(4)]


READ_IP = """def to_int(text):
    a, b, c, d = map(int, text.split("."))
    return (a << 24) | (b << 16) | (c << 8) | d


def to_text(value):
    return ".".join(str((value >> shift) & 255) for shift in (24, 16, 8, 0))


def mask(prefix):
    return (0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF
"""

ADDRESSING = Question(
    title="IP addressing and subnetting",
    fallbacks=[
        (
            "How does your code use the subnet mask to get the network address?",
            "A bitwise AND of the address with the mask keeps the network bits and clears the "
            "host bits.",
        ),
        (
            "Why can't the network and broadcast addresses be given to hosts?",
            "One names the network itself and the other reaches every host on it, so a usable "
            "range is the addresses between them.",
        ),
    ],
    versions=[
        Version(
            title="Subnet details from CIDR",
            statement=(
                "Given an IPv4 address with its prefix length (CIDR notation), work out its "
                "subnet.\n\n"
                "Input: one line such as 192.168.10.77/26 (the prefix is from 8 to 30).\n\n"
                "Output: five lines: the network address, the broadcast address, the first "
                "usable host, the last usable host, and the number of usable hosts."
            ),
            solution=READ_IP
            + """ip, prefix = input().strip().split("/")
prefix = int(prefix)
network = to_int(ip) & mask(prefix)
broadcast = network | (~mask(prefix) & 0xFFFFFFFF)
print(to_text(network))
print(to_text(broadcast))
print(to_text(network + 1))
print(to_text(broadcast - 1))
print(2 ** (32 - prefix) - 2)
""",
            inputs=["192.168.10.77/26\n", "10.0.0.1/8\n", "172.16.5.4/30\n", *cidr_inputs(901)],
            viva_inputs=["192.168.1.130/25\n", "10.10.10.10/16\n"],
        ),
        Version(
            title="Address classes",
            statement=(
                "Find the class of each IPv4 address in classful addressing (A: first byte 0 to "
                "127, B: 128 to 191, C: 192 to 223, D: 224 to 239, E: 240 to 255), its default "
                "mask and its network address. Classes D and E have no default mask or network "
                "address.\n\n"
                "Input: the first line has n (1 ≤ n ≤ 50); then n lines, each an address.\n\n"
                "Output: one line per address: the class, the default mask and the network "
                "address separated by spaces, with - for each of the last two in classes D and "
                "E."
            ),
            solution=READ_IP
            + """for _ in range(int(input())):
    ip = to_int(input().strip())
    first = ip >> 24
    if first < 128:
        kind, prefix = "A", 8
    elif first < 192:
        kind, prefix = "B", 16
    elif first < 224:
        kind, prefix = "C", 24
    else:
        print("D" if first < 240 else "E", "-", "-")
        continue
    print(kind, to_text(mask(prefix)), to_text(ip & mask(prefix)))
""",
            inputs=[
                "3\n10.1.2.3\n172.16.0.9\n192.168.1.1\n",
                "1\n224.0.0.5\n",
                "4\n127.255.255.255\n128.0.0.0\n191.255.0.1\n240.1.1.1\n",
                "10\n" + "".join(address(random.Random(911 + i)) + "\n" for i in range(10)),
                "25\n" + "".join(address(random.Random(912 + i)) + "\n" for i in range(25)),
            ],
            viva_inputs=["2\n100.1.1.1\n200.1.1.1\n", "1\n239.255.255.250\n"],
        ),
        Version(
            title="Splitting a network into subnets",
            statement=(
                "Split a network into k equal subnets: borrow the fewest host bits b with "
                "2^b ≥ k, so the new prefix is the old one plus b.\n\n"
                "Input: one line with the network in CIDR notation, such as 192.168.1.0/24, and "
                "k (1 ≤ k ≤ 64), separated by a space. The new prefix stays at most 30.\n\n"
                "Output: the new prefix on the first line, then the first k subnets, one per "
                "line, as network/prefix."
            ),
            solution=READ_IP
            + """cidr, k = input().split()
ip, prefix = cidr.split("/")
prefix, k = int(prefix), int(k)
borrowed = 0
while 2 ** borrowed < k:
    borrowed += 1
new = prefix + borrowed
network = to_int(ip) & mask(prefix)
print(new)
for i in range(k):
    print(f"{to_text(network + i * 2 ** (32 - new))}/{new}")
""",
            inputs=[
                "192.168.1.0/24 4\n",
                "10.0.0.0/8 1\n",
                "172.16.0.0/16 5\n",
                "192.168.50.0/24 64\n",
                "10.20.0.0/14 12\n",
                "200.10.20.0/22 3\n",
                "172.31.200.17/20 9\n",
            ],
            viva_inputs=["192.168.0.0/24 2\n", "10.0.0.0/16 3\n"],
        ),
        Version(
            title="Same network or not?",
            statement=(
                "Two hosts can talk without a router only if they are on the same network. "
                "Decide that for pairs of addresses with a dotted subnet mask.\n\n"
                "Input: the first line has n (1 ≤ n ≤ 50); then n lines, each with two addresses "
                "and a mask such as 255.255.255.192, separated by spaces.\n\n"
                'Output: one line per pair: the two network addresses, then "Same network" or '
                '"Different networks", separated by spaces.'
            ),
            solution=READ_IP
            + """for _ in range(int(input())):
    a, b, m = input().split()
    x, y = to_int(a) & to_int(m), to_int(b) & to_int(m)
    print(to_text(x), to_text(y), "Same network" if x == y else "Different networks")
""",
            inputs=[
                "2\n192.168.1.10 192.168.1.70 255.255.255.192\n192.168.1.10 192.168.1.50 255.255.255.192\n",
                "1\n10.0.0.1 10.255.255.254 255.0.0.0\n",
                "1\n172.16.1.1 172.16.2.1 255.255.255.0\n",
                "3\n10.0.5.1 10.0.6.1 255.255.248.0\n10.0.7.255 10.0.8.0 255.255.248.0\n"
                "172.20.0.1 172.21.0.1 255.254.0.0\n",
                "10\n"
                + "".join(
                    f"192.168.{random.Random(931 + i).randint(0, 3)}.{random.Random(941 + i).randint(0, 255)} "
                    f"192.168.{random.Random(951 + i).randint(0, 3)}.{random.Random(961 + i).randint(0, 255)} "
                    f"{to_mask(random.Random(971 + i).randint(20, 30))}\n"
                    for i in range(10)
                ),
            ],
            viva_inputs=[
                "1\n10.1.1.1 10.1.2.1 255.255.0.0\n",
                "1\n10.1.1.1 10.1.2.1 255.255.255.0\n",
            ],
        ),
        Version(
            title="VLSM allocation",
            statement=(
                "Allocate subnets of variable size (VLSM) from a network. Each request is a "
                "number of hosts; give it the smallest subnet with at least that many usable "
                "hosts (2^h − 2 ≥ hosts). Allocate the largest requests first (equal ones in the "
                "order given), each subnet starting right after the previous one.\n\n"
                "Input: the first line has the network in CIDR notation; the second line n "
                "(1 ≤ n ≤ 20); the third line the n host counts. The requests always fit.\n\n"
                "Output: one line per subnet in the order allocated: the hosts asked for and "
                "the subnet as network/prefix, separated by a space."
            ),
            solution=READ_IP
            + """ip, prefix = input().strip().split("/")
input()
needs = sorted(map(int, input().split()), key=lambda h: -h)
next_free = to_int(ip) & mask(int(prefix))
for hosts in needs:
    h = 2
    while 2 ** h - 2 < hosts:
        h += 1
    print(hosts, f"{to_text(next_free)}/{32 - h}")
    next_free += 2 ** h
""",
            inputs=[
                "192.168.1.0/24\n4\n50 20 10 2\n",
                "10.0.0.0/8\n1\n1\n",
                "172.16.0.0/16\n5\n500 120 60 30 2\n",
                "192.168.10.0/23\n6\n100 100 25 25 6 2\n",
                "10.10.0.0/16\n8\n1000 500 250 120 60 30 14 2\n",
                "200.1.0.0/22\n7\n14 60 2 120 29 6 250\n",
            ],
            viva_inputs=["192.168.0.0/24\n2\n60 30\n", "10.0.0.0/24\n3\n2 2 2\n"],
        ),
    ],
)


PAPER = Paper(
    subject="CN",
    title="Computer Networks Lab · Practical exam",
    languages=["cpp", "java", "python", "c"],
    questions=[ERROR_DETECTION, ROUTING, ADDRESSING],
    duration_minutes=120,
)
