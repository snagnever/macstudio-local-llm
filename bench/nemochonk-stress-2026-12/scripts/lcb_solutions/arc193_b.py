def main():
    int(input())
    s = input().strip()
    mod = 998244353
    # The in-degree sequences are as many as the forests of the graph. Each arc of the cycle has one spoke at most.
    answer = -2
    for start in (0, 1):
        free, used = 1 - start, start
        for c in s:
            if c == "1":
                used = (used + free) % mod
            free = (2 * free + used) % mod  # keep the edge of the cycle, or cut it and open a new arc
        answer += used if start else free
    print(answer % mod)


main()
