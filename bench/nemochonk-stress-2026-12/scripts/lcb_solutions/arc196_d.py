import sys


def main():
    data = list(map(int, sys.stdin.buffer.read().split()))
    n, m, q = data[:3]
    size = 1
    while size < n + 1:
        size *= 2
    # For each direction: the right end by left end (maximum), and the left end by right end (minimum, as a negative maximum).
    trees = [[-1 << 30] * (2 * size) for _ in range(4)]

    def put(tree, i, v):
        i += size
        tree[i] = v
        while i > 1:
            i //= 2
            tree[i] = max(tree[2 * i], tree[2 * i + 1])

    def top(tree, a, b):  # a..b-1
        best, a, b = -1 << 30, a + size, b + size
        while a < b:
            if a & 1:
                best = max(best, tree[a])
                a += 1
            if b & 1:
                b -= 1
                best = max(best, tree[b])
            a //= 2
            b //= 2
        return best

    trips = [(min(s, t), max(s, t), 0 if s < t else 2) for s, t in zip(data[3:3 + 2 * m:2], data[4:4 + 2 * m:2])]
    starts, stops, first, lim = [0] * (n + 1), [0] * (n + 1), 0, []
    for a, b, way in trips:
        while starts[a] or stops[b] or top(trees[way], a + 1, b) > b or -top(trees[way + 1], a + 1, b) < a:
            x, y, w = trips[first]
            starts[x] = stops[y] = 0
            put(trees[w], x, -1 << 30)
            put(trees[w + 1], y, -1 << 30)
            first += 1
        starts[a] = stops[b] = 1
        put(trees[way], a, b)
        put(trees[way + 1], b, -a)
        lim.append(first)
    ask = data[3 + 2 * m:]
    print("\n".join("Yes" if a - 1 >= lim[b - 1] else "No" for a, b in zip(ask[::2], ask[1::2])))


main()
