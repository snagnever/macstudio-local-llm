def main():
    n, q = map(int, input().split())
    # The free cells are blocks of 2 x 2 or more with no common row or column. free[r][c]: a bit for each number of free cells.
    free = [[1] * (n + 1) for _ in range(n + 1)]
    for r in range(2, n + 1):
        for c in range(2, n + 1):
            for a in range(2, r + 1):
                for b in range(2, c + 1):
                    free[r][c] |= free[r - a][c - b] << a * b
    for _ in range(q):
        print("Yes" if free[n][n] >> (n * n - int(input())) & 1 else "No")


main()
