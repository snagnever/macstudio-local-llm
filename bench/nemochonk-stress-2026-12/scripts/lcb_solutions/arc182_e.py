import sys
import numpy as np


def main():
    n, m, c, k, *a = map(int, sys.stdin.read().split())
    a = np.unique(np.array(a, dtype=np.int64))

    def floors(b):
        """The sum of floor((c * i + b) / m) for i < k, for each b, modulo 2^64."""
        total = np.zeros(len(b), dtype=np.uint64)
        num, count, x, y, b = m, np.full(len(b), k, dtype=np.int64), c, 0, b.copy()
        live = np.arange(len(b))
        while len(live):
            up = count.astype(np.uint64)
            half = np.where(count % 2 == 0, (count // 2) * (count - 1), count * ((count - 1) // 2)).astype(np.uint64)
            total[live] += half * np.uint64(x // num) + up * (b // num).astype(np.uint64)
            x, b = x % num, b % num
            top = x * count + b
            keep = top >= num
            live, top = live[keep], top[keep]
            count, b = top // num, top % num
            num, x = x, num
            if num == 0:
                break
        return total

    # With x = c * i mod m, the number a[j] gives the minimum when m - a[j] <= x < m - a[j - 1], and then it is x + a[j] - m.
    before = np.concatenate((np.zeros(1, dtype=np.int64), a[:-1]))
    times = (floors(a) - floors(before)).astype(np.int64).tolist()
    base = floors(np.zeros(1, dtype=np.int64)).tolist()[0]
    # The two sums are exact modulo 2^64, and the answer is less than 2^60.
    total = c * (k * (k - 1) // 2) - m * base + sum((v - m) * t for v, t in zip(a.tolist(), times)) + int(a[0]) * (k - sum(times))
    print(total % (1 << 64))


main()
