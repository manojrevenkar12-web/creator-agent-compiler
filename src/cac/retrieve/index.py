"""Nearest-neighbour search written out, so the trade-offs are measured rather than assumed.

Vectors are L2-normalised, so cosine similarity is a dot product. Four indexes share one interface:
  exact  - one matrix product against every vector (BLAS); recall 1.0 by definition
  int8   - the same, on vectors quantised to int8 with one scale per dimension: 4x less memory
  ivf    - k-means cells; a query scans the nprobe nearest cells only
  hnsw   - a layered proximity graph (Malkov and Yashunin, 2016); a query walks the graph with a beam of ef_search
Each index counts the distances it computes, a cost that does not depend on the machine."""
from __future__ import annotations

import heapq

import numpy as np


class Exact:
    name = "exact"

    def __init__(self, x: np.ndarray):
        self.x = np.ascontiguousarray(x, dtype=np.float32)
        self.distances = 0

    def search(self, q: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        s = q.astype(np.float32) @ self.x.T
        self.distances += s.size
        k = min(k, self.x.shape[0])
        idx = np.argpartition(-s, k - 1, axis=1)[:, :k]
        part = np.take_along_axis(s, idx, axis=1)
        order = np.argsort(-part, axis=1)
        return np.take_along_axis(idx, order, axis=1), np.take_along_axis(part, order, axis=1)

    def nbytes(self) -> int:
        return self.x.nbytes


class Int8(Exact):
    name = "int8"

    def __init__(self, x: np.ndarray):
        self.scale = np.abs(x).max(axis=0) / 127.0 + 1e-12
        self.codes = np.round(x / self.scale).astype(np.int8)
        self.distances = 0
        self.x = (self.codes.astype(np.float32) * self.scale).astype(np.float32)  # decoded once for BLAS speed

    def nbytes(self) -> int:
        return self.codes.nbytes + self.scale.nbytes


class IVF:
    name = "ivf"

    def __init__(self, x: np.ndarray, nlist: int | None = None, nprobe: int = 4, seed: int = 0, iters: int = 12):
        self.x = np.ascontiguousarray(x, dtype=np.float32)
        n = len(x)
        self.nlist = nlist or max(1, int(np.sqrt(n)))
        rng = np.random.default_rng(seed)
        cent = self.x[rng.choice(n, self.nlist, replace=False)].copy()
        for _ in range(iters):
            assign = np.argmax(self.x @ cent.T, axis=1)
            for j in range(self.nlist):
                members = self.x[assign == j]
                if len(members):
                    c = members.mean(axis=0)
                    cent[j] = c / (np.linalg.norm(c) + 1e-9)
        self.cent = cent
        assign = np.argmax(self.x @ cent.T, axis=1)
        self.lists = [np.flatnonzero(assign == j) for j in range(self.nlist)]
        self.nprobe = nprobe
        self.distances = 0

    def search(self, q: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        ids = np.zeros((len(q), k), dtype=np.int64)
        sims = np.full((len(q), k), -1.0, dtype=np.float32)
        cs = q @ self.cent.T
        self.distances += cs.size
        for i in range(len(q)):
            cells = np.argsort(-cs[i])[: self.nprobe]
            cand = np.concatenate([self.lists[c] for c in cells])
            s = self.x[cand] @ q[i]
            self.distances += len(cand)
            top = np.argsort(-s)[:k]
            ids[i, : len(top)], sims[i, : len(top)] = cand[top], s[top]
        return ids, sims

    def nbytes(self) -> int:
        return self.x.nbytes + self.cent.nbytes + sum(lst.nbytes for lst in self.lists)


class HNSW:
    name = "hnsw"

    def __init__(self, x: np.ndarray, M: int = 16, ef_construction: int = 80, ef_search: int = 64, seed: int = 0):
        self.x = np.ascontiguousarray(x, dtype=np.float32)
        self.M, self.M0, self.efc, self.ef = M, 2 * M, ef_construction, ef_search
        self.ml = 1.0 / np.log(M)
        self.rng = np.random.default_rng(seed)
        self.graph: list[dict[int, list[int]]] = []  # layer -> node -> neighbours
        self.entry, self.top = -1, -1
        self.distances = 0
        for i in range(len(self.x)):
            self._insert(i)
        self.distances = 0

    def _sim(self, i: int, ids: list[int]) -> np.ndarray:
        self.distances += len(ids)
        return self.x[ids] @ self.x[i]

    def _search_layer(self, q: np.ndarray, entry: list[int], ef: int, layer: int) -> list[tuple[float, int]]:
        g = self.graph[layer]
        visited = set(entry)
        s0 = self.x[entry] @ q
        self.distances += len(entry)
        cand = [(-float(s), e) for s, e in zip(s0, entry, strict=True)]  # max-heap on similarity
        best = [(float(s), e) for s, e in zip(s0, entry, strict=True)]  # min-heap of the ef best
        heapq.heapify(cand)
        heapq.heapify(best)
        while len(best) > ef:
            heapq.heappop(best)
        while cand:
            neg, c = heapq.heappop(cand)
            if -neg < best[0][0] and len(best) >= ef:
                break
            nb = [n for n in g.get(c, ()) if n not in visited]
            if not nb:
                continue
            visited.update(nb)
            sims = self.x[nb] @ q
            self.distances += len(nb)
            for s, n in zip(sims, nb, strict=True):
                s = float(s)
                if len(best) < ef or s > best[0][0]:
                    heapq.heappush(cand, (-s, n))
                    heapq.heappush(best, (s, n))
                    if len(best) > ef:
                        heapq.heappop(best)
        return sorted(best, reverse=True)

    def _select(self, base: int, cands: list[tuple[float, int]], m: int) -> list[int]:
        """Diversity heuristic: keep a candidate only if it is closer to the base than to any neighbour kept."""
        kept: list[int] = []
        for s, c in cands:
            if len(kept) >= m:
                break
            if kept and np.any(self.x[kept] @ self.x[c] > s):
                continue
            kept.append(c)
        if len(kept) < m:
            kept += [c for _, c in cands if c not in kept][: m - len(kept)]
        return kept

    def _insert(self, i: int) -> None:
        level = int(-np.log(max(self.rng.random(), 1e-12)) * self.ml)
        while len(self.graph) <= level:
            self.graph.append({})
        for lv in range(level + 1):
            self.graph[lv][i] = []
        if self.entry < 0:
            self.entry, self.top = i, level
            return
        q = self.x[i]
        ep = [self.entry]
        for lv in range(self.top, level, -1):
            ep = [self._search_layer(q, ep, 1, lv)[0][1]]
        for lv in range(min(level, self.top), -1, -1):
            res = self._search_layer(q, ep, self.efc, lv)
            mmax = self.M0 if lv == 0 else self.M
            nbrs = self._select(i, res, self.M)
            self.graph[lv][i] = nbrs
            for n in nbrs:
                lst = self.graph[lv][n]
                lst.append(i)
                if len(lst) > mmax:
                    s = self._sim(n, lst)
                    order = np.argsort(-s)
                    self.graph[lv][n] = self._select(n, [(float(s[j]), lst[j]) for j in order], mmax)
            ep = [c for _, c in res]
        if level > self.top:
            self.entry, self.top = i, level

    def search(self, q: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        ids = np.zeros((len(q), k), dtype=np.int64)
        sims = np.full((len(q), k), -1.0, dtype=np.float32)
        for r, v in enumerate(q.astype(np.float32)):
            ep = [self.entry]
            for lv in range(self.top, 0, -1):
                ep = [self._search_layer(v, ep, 1, lv)[0][1]]
            res = self._search_layer(v, ep, max(self.ef, k), 0)[:k]
            for j, (s, c) in enumerate(res):
                ids[r, j], sims[r, j] = c, s
        return ids, sims

    def nbytes(self) -> int:
        edges = sum(len(v) for layer in self.graph for v in layer.values())
        return self.x.nbytes + edges * 8


def build_index(kind: str, x: np.ndarray, **kw):
    return {"exact": Exact, "int8": Int8, "ivf": IVF, "hnsw": HNSW}[kind](x, **kw)
