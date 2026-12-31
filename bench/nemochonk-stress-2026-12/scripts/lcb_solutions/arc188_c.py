import sys


def main():
    n, m, *rest = map(int, sys.stdin.read().split())
    near = [[] for _ in range(2 * n)]
    for a, b, c in zip(rest[::3], rest[1::3], rest[2::3]):  # speaks the truth (a) xor is honest (b) = c
        near[a - 1].append((n + b - 1, c))
        near[n + b - 1].append((a - 1, c))
    value = [-1] * (2 * n)
    for s in range(2 * n):
        if value[s] < 0:
            value[s] = 0
            stack = [s]
            while stack:
                u = stack.pop()
                for v, c in near[u]:
                    if value[v] < 0:
                        value[v] = value[u] ^ c
                        stack.append(v)
                    elif value[v] != value[u] ^ c:
                        print(-1)
                        return
    print("".join(str(value[i] ^ value[n + i]) for i in range(n)))


main()
