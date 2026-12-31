import sys


def main():
    n, m, s, t, *ends = map(int, sys.stdin.buffer.read().split())
    near = [[] for _ in range(n + 1)]
    for u, v in zip(ends[::2], ends[1::2]):
        near[u].append(v)
        near[v].append(u)
    far = 1 << 40

    def walk(start, blocked=(), no_edge=None):
        dist = [far] * (n + 1)
        dist[start], queue = 0, [start]
        for u in queue:
            for v in near[u]:
                if dist[v] == far and v not in blocked and (u, v) != no_edge:
                    dist[v] = dist[u] + 1
                    queue.append(v)
        return dist

    a, b = walk(s), walk(t)
    d = a[t]
    best = far
    # Two shortest paths, or a path that is one longer: the pieces pass each other where the paths differ.
    if any(sum(a[v] == a[u] - 1 for v in near[u]) > 1 for u in range(1, n + 1) if a[u] + b[u] == d):
        best = 2 * d
    elif any(a[u] == a[v] and a[u] + b[v] == d for u, v in zip(ends[::2], ends[1::2])):
        best = 2 * d + 1
    path, v = [], t
    while v != s:
        v = next(u for u in near[v] if a[u] == a[v] - 1)
        path.append(v)
    path.pop()
    if any(len(near[v]) > 2 for v in path):
        best = min(best, 2 * d + 2)
    second = walk(s, set(path), (s, t))[t]
    best = min(best, d + second)
    # One piece waits beside a vertex with three edges, k steps from S or T.
    for u in range(1, n + 1):
        if len(near[u]) > 2:
            best = min(best, 2 * d + 4 * min(a[u], b[u]) + 4)
    print(best if best < far else -1)


main()
