def main():
    a, b, mod = map(int, input().split())
    if a < b:
        a, b = b, a  # the count is symmetric
    # The shape is the b x a rectangle without its last corner. Q is any tableau of it; P must let a new value bump along the last column.
    hooks = 1
    fact = 1
    for i in range(1, a * b):
        fact = fact * i % mod
    rows = [a] * (b - 1) + [a - 1]
    for r in range(b):
        for c in range(rows[r]):
            leg = sum(1 for t in range(r + 1, b) if rows[t] > c)
            hooks = hooks * (rows[r] - c - 1 + leg + 1) % mod
    q = fact * pow(hooks, -1, mod) % mod
    # P: linear extensions of the rectangle without its top right cell.
    base = a + 1
    power = [base ** r for r in range(b)]
    layer = {0: 1}
    for _ in range(a * b - 1):
        new = {}
        for code, ways in layer.items():
            rest, above = code, None
            for r in range(b):
                rest, length = divmod(rest, base)
                limit = a - 1 if r == 0 else (a if r == 1 and above == a - 1 else above)
                if length < limit:
                    key = code + power[r]
                    new[key] = new.get(key, 0) + ways
                above = length
        layer = {k: v % mod for k, v in new.items()}
    p, = layer.values()
    print(p * q % mod)


main()
