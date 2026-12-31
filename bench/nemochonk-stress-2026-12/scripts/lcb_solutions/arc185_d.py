def main():
    n, m = map(int, input().split())
    mod = 998244353
    harmonic = sum(pow(i, -1, mod) for i in range(1, n + 1))
    print(m * m * (2 * n * harmonic - 1) % mod)


main()
