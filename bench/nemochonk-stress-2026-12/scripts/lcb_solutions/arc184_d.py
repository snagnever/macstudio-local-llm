def main():
    n = int(input())
    balls = [(0, n + 1)] + sorted(tuple(map(int, input().split())) for _ in range(n)) + [(n + 1, 0)]
    size = n + 2
    comparable = [0] * size
    below = [0] * (n + 3)  # below[y]: balls whose y is less than y
    for i, (x, y) in enumerate(balls[1:-1], 1):
        for j, (x2, y2) in enumerate(balls[1:-1], 1):
            if (x < x2 and y < y2) or (x > x2 and y > y2):
                comparable[i] |= 1 << j
        for t in range(y + 1, n + 3):
            below[t] |= 1 << i
    ways = [0] * size
    ways[0] = 1
    for j in range(1, size):
        for i in range(j):
            if ways[i] and balls[i][1] > balls[j][1]:
                region = (((1 << j) - 1) >> (i + 1) << (i + 1)) & below[balls[i][1]] & ~below[balls[j][1] + 1]
                left = region
                while left:
                    low = left & -left
                    if not comparable[low.bit_length() - 1] & region:
                        break  # this ball can join the chosen ones and changes nothing: count the set there
                    left ^= low
                else:
                    ways[j] = (ways[j] + ways[i]) % 998244353
    print(ways[-1])


main()
