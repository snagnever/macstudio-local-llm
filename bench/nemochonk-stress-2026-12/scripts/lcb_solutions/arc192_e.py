def main():
    w, h, l, r, d, u = map(int, input().split())
    mod = 998244353
    size = w + h + 5
    fact = [1] * (size + 1)
    for i in range(1, size + 1):
        fact[i] = fact[i - 1] * i % mod
    inv = [1] * (size + 1)
    inv[size] = pow(fact[size], -1, mod)
    for i in range(size, 0, -1):
        inv[i - 1] = inv[i] * i % mod

    def choose(n, k):
        return fact[n] * inv[k] % mod * inv[n - k] % mod

    def paths(a, b):
        """All the paths in a grid of a x b points."""
        return choose(a + b + 2, a + 1) - 1 - (a + 1) - (b + 1) + 1 - a * b if a and b else 0

    def from_any(x, y):
        """Paths from any point of 0..x, 0..y to (x, y). By symmetry, also the paths from a corner to any point."""
        return choose(x + y + 2, x + 1) - 1

    w, h = w + 1, h + 1
    # They end on the left of the hole or below it.
    total = paths(l, h) + paths(w, d) - paths(l, d)
    # They end elsewhere, and begin on the right of the hole or above it.
    right, above = w - r - 1, h - u - 1
    total += paths(right, h) - paths(right, d) + paths(w, above) - paths(l, above) - paths(right, above)
    # They go round the top left corner (x, u) -> (x, u + 1), or round the bottom right one.
    if above:
        for x in range(l):
            total += from_any(x, u) * (from_any(w - 1 - x, above - 1) - from_any(l - 1 - x, above - 1))
    if right:
        for y in range(d):
            total += from_any(r, y) * (from_any(right - 1, h - 1 - y) - from_any(right - 1, d - 1 - y))
    print(total % mod)


main()
