def main():
    n = int(input())
    a = list(map(int, input().split()))
    mod = 998244353
    stack, sizes, fact = [], 1, 1
    for i, left in enumerate(a + [0], 1):
        while stack and stack[-1] > left:  # i is the first smaller value on the right of the top
            top = stack.pop()
            sizes = sizes * (i - a[top - 1] - 1) % mod
        stack.append(i)
        if i <= n:
            fact = fact * i % mod
    print(fact * pow(sizes, -1, mod) % mod)


main()
