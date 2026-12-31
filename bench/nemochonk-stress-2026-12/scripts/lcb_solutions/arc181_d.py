from bisect import bisect_left


def main():
    n = int(input())
    p = list(map(int, input().split()))
    m = int(input())
    a = list(map(int, input().split()))
    tree = [0] * (n + 1)
    total, change = 0, [0] * (m + 2)
    for index, value in enumerate(p):
        larger, i = index, value
        while i:
            larger -= tree[i]
            i &= i - 1
        i = value
        while i <= n:
            tree[i] += 1
            i += i & -i
        total += larger
        first = bisect_left(a, index + 1)  # each operation from here on takes one from the count, until it is zero
        change[first] += 1
        change[min(m, first + larger)] -= 1
    out, now = [], 0
    for k in range(m):
        now += change[k]
        total -= now
        out.append(total)
    print("\n".join(map(str, out)))


main()
