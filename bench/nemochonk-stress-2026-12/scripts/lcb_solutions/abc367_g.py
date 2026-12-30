import sys
import numpy as np

MOD = 998244353


def main():
    n, m, k, *a = map(int, sys.stdin.read().split())
    size = 1 << 20

    def walsh(v, mod):
        step = 1
        while step < size:
            v = v.reshape(-1, 2, step)
            x, y = v[:, 0] + v[:, 1], v[:, 0] - v[:, 1]
            v = np.stack((x % MOD, y % MOD) if mod else (x, y), axis=1)
            step *= 2
        return v.reshape(-1)

    # (1 + x)^p and (1 - x)^p modulo x^m - 1
    plus = np.zeros((n + 1, m), dtype=np.int64)
    minus = np.zeros((n + 1, m), dtype=np.int64)
    plus[0, 0] = minus[0, 0] = 1
    for p in range(n):
        for table, sign in ((plus, 1), (minus, -1)):
            row, new = table[p], table[p + 1]
            new[1:] = row[:-1]
            new[0] = row[-1]
            new *= sign
            new += row
            new %= MOD
    back = -np.arange(m) % m
    first = np.zeros(n + 1, dtype=np.int64)  # the coefficient of x^0 when p signs are positive
    for p in range(0, n + 1, 4096):
        q = np.arange(p, min(n + 1, p + 4096))
        first[q] = (plus[q] * minus[n - q][:, back] % MOD).sum(axis=1) % MOD
    signs = walsh(np.bincount(a, minlength=size).astype(np.int64), False)
    count = walsh(first[(n + signs) // 2], True)
    power, base, e = np.ones(size, dtype=np.int64), np.arange(size, dtype=np.int64), k
    while e:
        if e & 1:
            power = power * base % MOD
        base = base * base % MOD
        e >>= 1
    print(int((count % MOD * power % MOD).sum()) * pow(size, -1, MOD) % MOD)


main()
