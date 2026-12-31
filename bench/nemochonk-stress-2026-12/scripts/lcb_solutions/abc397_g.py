def main():
    n, m, k = map(int, input().split())
    graph = [[] for _ in range(n + 1)]
    edges = []  # to, capacity, price

    def add(u, v, cap, price):
        graph[u].append(len(edges))
        edges.append([v, cap, price])
        graph[v].append(len(edges))
        edges.append([u, 0, -price])

    # The dual: one unit through an edge is free, and each further unit costs 1. A distance of d needs
    # the sum over the units of flow of max(0, d - price) edges.
    for _ in range(m):
        u, v = map(int, input().split())
        add(u, v, 1, 0)
        add(u, v, 1 << 30, 1)
    prices = []
    while True:
        dist, back = [1 << 30] * (n + 1), [None] * (n + 1)
        dist[1], queue = 0, [1]
        for u in queue:
            for e in graph[u]:
                v, cap, price = edges[e]
                if cap and dist[u] + price < dist[v]:
                    dist[v], back[v] = dist[u] + price, e
                    queue.append(v)
        flow, v = 1 << 30, n
        while v != 1:
            flow, v = min(flow, edges[back[v]][1]), edges[back[v] ^ 1][0]
        if flow > m:
            limit = dist[n]  # any larger distance would cost without end
            break
        v = n
        while v != 1:
            edges[back[v]][1] -= flow
            edges[back[v] ^ 1][1] += flow
            v = edges[back[v] ^ 1][0]
        prices += [dist[n]] * flow
    print(max(d for d in range(limit + 1) if sum(max(0, d - p) for p in prices) <= k))


main()
