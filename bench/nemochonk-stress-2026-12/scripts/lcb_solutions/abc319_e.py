import sys
import numpy as np


def main():
    data = np.array(sys.stdin.buffer.read().split(), dtype=np.int64)
    n, x, y = data[:3].tolist()
    buses = data[3:3 + 2 * (n - 1)].tolist()
    start = np.arange(840, dtype=np.int64)  # 840 is a multiple of every period
    now = start.copy()
    for p, t in zip(buses[::2], buses[1::2]):
        now += -now % p + t
    begin = data[4 + 2 * (n - 1):] + x
    print("\n".join(map(str, (begin + (now - start)[begin % 840] + y).tolist())))


main()
