def main():
    n, m, k = map(int, input().split())
    extra = [tuple(int(v) - 1 for v in input().split()) for _ in range(m)]
    mod = 998244353
    ways, base = [0] * n, 0  # vertex v is at (v - base) % n: a step of the ring moves only the base
    ways[0] = 1
    for _ in range(k):
        gains = [ways[(x - base) % n] for x, _ in extra]
        base = (base + 1) % n
        for (_, y), g in zip(extra, gains):
            if g:
                i = (y - base) % n
                ways[i] = (ways[i] + g) % mod
    print(sum(ways) % mod)


main()
