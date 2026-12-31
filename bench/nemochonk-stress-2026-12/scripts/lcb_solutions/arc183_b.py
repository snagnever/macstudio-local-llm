import sys


def possible(n, k, a, b):
    if a == b:
        return True
    last = {}
    for i, x in enumerate(b):
        if i - last.get(x, -n - 1) <= k:
            break
        last[x] = i
    else:
        return False  # the last operation makes two equal values at a distance of k or less
    if k > 1:
        return set(b) <= set(a)
    source = iter(a)  # with k = 1 the values cannot pass each other
    return all(any(y == x for y in source) for i, x in enumerate(b) if not i or b[i - 1] != x)


def main():
    data = list(map(int, sys.stdin.read().split()))
    at = 1
    for _ in range(data[0]):
        n, k = data[at:at + 2]
        print("Yes" if possible(n, k, data[at + 2:at + 2 + n], data[at + 2 + n:at + 2 + 2 * n]) else "No")
        at += 2 + 2 * n


main()
