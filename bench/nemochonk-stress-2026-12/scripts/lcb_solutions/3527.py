class Solution:
    def numberOfAlternatingGroups(self, colors: List[int], queries: List[List[int]]) -> List[int]:
        n = len(colors)
        count, total = [0] * (n + 1), [0] * (n + 1)

        def add(length, sign):
            i = length
            while i:  # the trees answer for "this length or more"
                count[i] += sign
                total[i] += sign * length
                i &= i - 1

        breaks = [i for i in range(n) if colors[i] == colors[(i + 1) % n]]

        def gap(a, b):
            return (b - a) % n or n

        for i, b in enumerate(breaks):
            add(gap(breaks[i - 1], b), 1)

        def toggle(x):
            i = bisect_left(breaks, x)
            there = i < len(breaks) and breaks[i] == x
            if there:
                breaks.pop(i)
            sign = -1 if there else 1
            if not breaks:
                add(n, sign)
            else:
                left, right = breaks[i - 1], breaks[i % len(breaks)]
                add(gap(left, right), -sign)
                add(gap(left, x), sign)
                add(gap(x, right), sign)
            if not there:
                breaks.insert(i, x)

        out = []
        for q in queries:
            if q[0] == 1:
                size, c, t = q[1], 0, 0
                i = size
                while i <= n:
                    c += count[i]
                    t += total[i]
                    i += i & -i
                out.append(t - c * (size - 1) if breaks else n)
            elif colors[q[1]] != q[2]:
                colors[q[1]] = q[2]
                toggle(q[1])
                toggle((q[1] - 1) % n)
        return out
