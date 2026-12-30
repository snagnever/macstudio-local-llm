def main():
    n, m, a, b = map(int, input().split())
    bad = [tuple(map(int, input().split())) for _ in range(m)]
    if a == b:
        ok = (n - 1) % a == 0 and all((r - 1) // a == (l - 2) // a for l, r in bad)
        print("Yes" if ok else "No")
        return
    full = (1 << b) - 1
    jump = (1 << b) - (1 << (a - 1))  # bit i: the square i + 1 back
    state, at = 1, 1
    for l, r in bad + [(n + 1, n + 1)]:
        steps = l - 1 - at
        while steps and state != full:  # with two lengths or more the state is full after some hundred steps
            state = ((state << 1) & full) | (1 if state & jump else 0)
            steps -= 1
        if l > n:
            break
        gap = r - l + 1
        state = state << gap & full if gap < b else 0
        if not state:
            print("No")
            return
        at = r
    print("Yes" if state & 1 else "No")


main()
