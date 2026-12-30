def main():
    n, q = map(int, input().split())
    # The hand of the last instruction is at `here`; other[x] is the least cost with the other hand at x.
    hand, here, other = "L", 0, {1: 0}
    for _ in range(q):
        h, t = input().split()
        t = int(t) - 1
        new = {}
        for x, cost in other.items():
            moving, still = (here, x) if h == hand else (x, here)
            for step in (1, -1):
                way, wall = (t - moving) * step % n, (still - moving) * step % n
                if way < wall:
                    end, price = still, way
                else:  # the still hand is in the way, so it goes one part past the target
                    end, price = (t + step) % n, way + way + 1 - wall
                if way == 0:
                    end, price = still, 0
                price += cost
                if price < new.get(end, 1 << 60):
                    new[end] = price
        hand, here, other = h, t, new
    print(min(other.values()))


main()
