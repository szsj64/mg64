# -*- coding: utf-8 -*-
"""Maximum-weight bipartite matching, exact, for small components.

The Hungarian algorithm (Kuhn 1955; Munkres 1957) in the O(n^3) potentials
formulation, on a square matrix padded with zero-weight dummies.  Pure Python
on purpose: the principal linkage's candidate graph falls into components of at
most a few dozen records, and a dependency for that would be a poor trade.
Tested against brute force over every permutation (``tests/test_crosschecks``).
"""

from __future__ import annotations

from typing import Dict, Hashable, List, Sequence, Tuple

Edge = Tuple[Hashable, Hashable, float]


def _hungarian_min(cost: List[List[float]]) -> List[int]:
    """Row i -> column assign[i] minimizing the total cost (square matrix)."""
    n = len(cost)
    INF = float("inf")
    u = [0.0] * (n + 1)
    v = [0.0] * (n + 1)
    p = [0] * (n + 1)          # p[j]: the row matched to column j (1-based)
    way = [0] * (n + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [INF] * (n + 1)
        used = [False] * (n + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = INF
            j1 = 0
            for j in range(1, n + 1):
                if not used[j]:
                    cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(n + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    assign = [0] * n
    for j in range(1, n + 1):
        if p[j]:
            assign[p[j] - 1] = j - 1
    return assign


def max_weight_matching(edges: Sequence[Edge]) -> Tuple[float, List[Tuple[Hashable, Hashable]]]:
    """``(total weight, matched (left, right) pairs)`` over positive-weight edges."""
    lefts = sorted({l for l, _r, _w in edges}, key=repr)
    rights = sorted({r for _l, r, _w in edges}, key=repr)
    n = max(len(lefts), len(rights))
    li = {x: i for i, x in enumerate(lefts)}
    ri = {x: i for i, x in enumerate(rights)}
    weight = [[0.0] * n for _ in range(n)]
    real = [[False] * n for _ in range(n)]
    for l, r, w in edges:
        if w > weight[li[l]][ri[r]] or not real[li[l]][ri[r]]:
            weight[li[l]][ri[r]] = float(w)
            real[li[l]][ri[r]] = True
    top = max((w for row in weight for w in row), default=0.0)
    assign = _hungarian_min([[top - w for w in row] for row in weight])
    matched, total = [], 0.0
    for i, j in enumerate(assign):
        if i < len(lefts) and j < len(rights) and real[i][j] and weight[i][j] > 0:
            matched.append((lefts[i], rights[j]))
            total += weight[i][j]
    return total, matched


def components(edges: Sequence[Edge]) -> List[List[Edge]]:
    """The edges grouped by connected component, in a deterministic order."""
    parent: Dict = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for l, r, _w in edges:
        a, b = find(("L", l)), find(("R", r))
        if a != b:
            parent[a] = b
    groups: Dict = {}
    for edge in edges:
        groups.setdefault(find(("L", edge[0])), []).append(edge)
    return [groups[k] for k in sorted(groups, key=repr)]
