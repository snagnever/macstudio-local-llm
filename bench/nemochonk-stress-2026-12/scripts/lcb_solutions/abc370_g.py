import numpy as np


def main():
    n, m = map(int, input().split())
    mod = 998244353
    r = int(n ** 0.5)
    while r * r > n:
        r -= 1
    while (r + 1) ** 2 <= n:
        r += 1
    values = np.array([n // i for i in range(1, r + 1)] + list(range(n // r - 1, 0, -1)), dtype=np.int64)
    size = len(values)

    def place(v):
        return np.where(v <= r, size - v, n // np.maximum(v, 1) - 1)

    # Sums over the primes: how many, and the character of 3 (1 for 1 mod 3, -1 for 2 mod 3).
    many = values - 1
    char = (values % 3 == 1).astype(np.int64) - 1
    sieve = np.ones(r + 1, dtype=bool)
    sieve[:2] = False
    for d in range(2, int(r ** 0.5) + 1):
        if sieve[d]:
            sieve[d * d::d] = False
    primes = [int(p) for p in np.nonzero(sieve)[0]]
    for p in primes:
        end = int(np.searchsorted(-values, -p * p, side="right"))
        at = place(values[:end] // p)
        before = int(place(np.array([p - 1]))[0]) if p > 2 else None
        m0, c0 = (int(many[before]), int(char[before])) if p > 2 else (0, 0)
        many[:end] -= many[at] - m0
        sign = (0, 1, -1)[p % 3]
        char[:end] -= sign * (char[at] - c0)
    three = (values >= 3).astype(np.int64)
    two = (many - three - char) // 2  # the primes 2 mod 3: their sum of divisors is a multiple of 3
    choose = [1]
    for e in range(1, 40):
        choose.append(choose[-1] * (m + e - 1) % mod * pow(e, -1, mod) % mod)

    def total(prime_sum, power):
        """Sum of the multiplicative function over 1..n: power(p, e) at p^e, and prime_sum is its sum over the primes."""
        prime_sum = prime_sum % mod
        s = prime_sum.copy()
        for p in reversed(primes):
            end = int(np.searchsorted(-values, -p * p, side="right"))
            if not end:
                continue
            upto = int(prime_sum[int(place(np.array([p]))[0])])
            extra, q, e = np.zeros(end, dtype=np.int64), p, 1
            while q * p <= n:
                k = int(np.searchsorted(-values, -q * p, side="right"))
                part = (s[place(values[:k] // q)] - upto) % mod
                extra[:k] = (extra[:k] + power(p, e) * part + power(p, e + 1)) % mod
                q, e = q * p, e + 1
            s[:end] = (s[:end] + extra) % mod
        return (int(s[0]) + 1) % mod

    def not_good(p, e):
        return choose[e] if sum(pow(p, i, 3) for i in range(e + 1)) % 3 else 0

    print((total(many * m, lambda p, e: choose[e]) - total((many - two) * m, not_good)) % mod)


main()
