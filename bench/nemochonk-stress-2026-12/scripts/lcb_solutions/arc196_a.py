from heapq import heappush, heappushpop


def ends(a):
    """For each even length, the sum of the larger half minus the sum of the smaller half of the first numbers."""
    low, high, both, larger, out = [], [], 0, 0, [0]
    for x, y in zip(a[::2], a[1::2]):
        both += x + y
        spare = heappushpop(high, x), heappushpop(high, y)
        larger += x + y - sum(spare)
        spare = sorted((-heappushpop(low, -spare[0]), spare[1]))  # no number of low is above the larger one
        heappush(low, -spare[0])
        heappush(high, spare[1])
        larger += spare[1]
        out.append(2 * larger - both)
    return out


def main():
    n = int(input())
    a = list(map(int, input().split()))
    if n % 2 == 0:
        a.sort()
        print(sum(a[n // 2:]) - sum(a[:n // 2]))
        return
    left, right = ends(a), ends(a[::-1])
    print(max(x + y for x, y in zip(left, reversed(right))))


main()
