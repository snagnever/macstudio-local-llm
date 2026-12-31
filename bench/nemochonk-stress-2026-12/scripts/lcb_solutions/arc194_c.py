from bisect import bisect_left, bisect_right
from itertools import accumulate


def main():
    int(input())
    a, b, c = (list(map(int, input().split())) for _ in range(3))
    off = sorted(z for x, y, z in zip(a, b, c) if x and not y)
    on = sorted(z for x, y, z in zip(a, b, c) if y and not x)
    both = sorted((z for x, y, z in zip(a, b, c) if x and y), reverse=True)
    off_sum, on_sum = [0, *accumulate(off)], [0, *accumulate(on)]
    start, kept, added = sum(off) + sum(both), sum(both), 0
    # off goes from the largest to the smallest, and on from the smallest to the largest.
    saved = sum(z * (i + 1) for i, z in enumerate(off))
    paid = sum(z * (len(on) - i) for i, z in enumerate(on))
    n_off, n_on = len(off), len(on)
    best = n_off * start - saved + n_on * kept + paid
    for k, z in enumerate(both):  # the k largest common ones go off and on again
        i = bisect_right(off, z)
        saved += off_sum[-1] - off_sum[i] + added + z * (n_off + 1 - (len(off) - i) - k)
        j = bisect_left(on, z)
        paid += on_sum[j] + z * (n_on + 1 - j)
        n_off, n_on, kept, added = n_off + 1, n_on + 1, kept - z, added + z
        best = min(best, n_off * start - saved + n_on * kept + paid)
    print(best)


main()
