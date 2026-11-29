#!/usr/bin/env python3
"""Random graph in Rodinia's BFS input format, following Rodinia's graphgen
(data/bfs/inputGen/graphgen.cpp): every node gets 2-4 edges to random nodes, each
added in both directions (undirected, about 6 edges per node), weights 1-10, source 0.
  graphgen.py <nodes> <seed> > graph<nodes>.txt
Our re-implementation (Python RNG), not Rodinia's file; same structure and degree mix."""
import random, sys
n, seed = int(sys.argv[1]), int(sys.argv[2])
rng = random.Random(seed)
adj = [[] for _ in range(n)]
for i in range(n):
    for _ in range(rng.randint(2, 4)):
        j = rng.randrange(n); w = rng.randint(1, 10)
        adj[i].append((j, w)); adj[j].append((i, w))
out = [str(n)]
start = 0
for i in range(n):
    out.append(f"{start} {len(adj[i])}"); start += len(adj[i])
out += ["", "0", "", str(start)]
out += [f"{j} {w}" for i in range(n) for (j, w) in adj[i]]
sys.stdout.write("\n".join(out) + "\n")
