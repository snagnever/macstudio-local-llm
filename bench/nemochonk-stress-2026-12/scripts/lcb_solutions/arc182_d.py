def main():
    n, m = map(int, input().split())
    a = list(map(int, input().split()))
    b = list(map(int, input().split()))
    if m == 2:
        print(0 if a == b else -1)
        return
    # On the number line, a step never changes which one of two neighbours is larger, nor lets them be M apart.
    lifted = [b[0]]
    for i in range(1, n):
        up = (b[i] - lifted[-1]) % m
        lifted.append(lifted[-1] + (up if a[i - 1] < a[i] else up - m))
    diff = sorted(x - y for x, y in zip(lifted, a))
    k = -diff[n // 2] // m
    print(min(sum(abs(d + t * m) for d in diff) for t in range(k - 1, k + 3)))


main()
