"""Recall against latency, memory and distance computations for the four indexes, at catalog sizes from one
creator's shop up to a marketplace. Vectors come from the compiler's own embedding of every campaign's catalog,
expanded with extra variants to reach the larger sizes; queries are product questions written by the world."""
from __future__ import annotations

import time

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

from cac.compiler.compile import norm
from cac.retrieve.index import HNSW, IVF, Exact, Int8
from cac.spec import ids, load
from cac.world.followers import generate

EXTRA = ["vintage", "limited", "eco", "travel", "studio", "classic", "deluxe", "compact", "signature", "everyday",
         "festival", "winter", "summer", "pocket", "family", "team", "original", "midnight", "ocean", "forest"]


def corpus(n: int, cfg: dict, seed: int = 0) -> tuple[list[str], list[str]]:
    rng = np.random.default_rng(seed)
    base = [p for cid in ids("dev") for p in load(cid).products]
    texts = []
    while len(texts) < n:
        p = base[len(texts) % len(base)]
        tag = " ".join(rng.choice(EXTRA, size=2, replace=False)) if len(texts) >= len(base) else ""
        texts.append(norm(f"{tag} {p.text()}"))
    queries = []
    for cid in ids("dev"):
        for m in generate(load(cid), cfg["world"], 1, "steady"):
            if m.intent == "product" and m.lang == "en":
                queries.append(norm(m.text))
    rng.shuffle(queries)
    return texts, queries


def embed(texts: list[str], queries: list[str], dims: int) -> tuple[np.ndarray, np.ndarray]:
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, max_features=60000)
    x = vec.fit_transform(texts)
    svd = TruncatedSVD(n_components=dims, random_state=0).fit(x[: min(len(texts), 20000)])
    f = lambda m: (lambda v: v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9))(svd.transform(m).astype(np.float32))  # noqa: E731
    return f(x), f(vec.transform(queries))


def _measure(index, q: np.ndarray, x: np.ndarray, kth: np.ndarray, k: int) -> dict:
    """Recall@k counts a returned item as a true neighbour when its exact similarity reaches the k-th best exact
    similarity, so near-duplicate items with tied scores are not counted as misses."""
    index.distances = 0
    lat = []
    hits = []
    for i in range(len(q)):
        t = time.perf_counter()
        ids_, _ = index.search(q[i: i + 1], k)
        lat.append((time.perf_counter() - t) * 1000)
        exact_sims = x[ids_[0]] @ q[i]
        hits.append(float(np.sum(exact_sims >= kth[i] - 1e-5)) / k)
    recall = float(np.mean(hits))
    return {"recall": recall, "p50_ms": float(np.percentile(lat, 50)), "p95_ms": float(np.percentile(lat, 95)),
            "distances_per_query": index.distances / len(q), "mb": index.nbytes() / 1e6}


def run(cfg: dict) -> dict:
    b = cfg["bench"]
    k = int(b["k"])
    out = {"k": k, "sizes": []}
    texts, queries = corpus(max(b["sizes"]), cfg)
    x_all, q = embed(texts, queries[: b["queries"]], int(cfg["retrieval"]["dims"]))
    for n in b["sizes"]:
        x = x_all[:n]
        exact = Exact(x)
        _, sims = exact.search(q, k)
        kth = sims[:, -1]
        rows = [{"index": "exact", "param": "-", "build_s": 0.0, **_measure(exact, q, x, kth, k)}]
        t = time.perf_counter()
        i8 = Int8(x)
        rows.append({"index": "int8", "param": "-", "build_s": time.perf_counter() - t, **_measure(i8, q, x, kth, k)})
        t = time.perf_counter()
        ivf = IVF(x)
        build = time.perf_counter() - t
        for npr in b["ivf"]["nprobe"]:
            ivf.nprobe = npr
            rows.append({"index": "ivf", "param": f"nprobe={npr}", "build_s": build, **_measure(ivf, q, x, kth, k)})
        t = time.perf_counter()
        h = HNSW(x, M=int(b["hnsw"]["M"]), ef_construction=int(b["hnsw"]["ef_construction"]))
        build = time.perf_counter() - t
        for ef in b["hnsw"]["ef_search"]:
            h.ef = ef
            rows.append({"index": "hnsw", "param": f"ef={ef}", "build_s": build, **_measure(h, q, x, kth, k)})
        out["sizes"].append({"n": n, "rows": rows})
    return out
