import numpy as np

from cac.retrieve.index import HNSW, IVF, Exact, Int8


def _data(n=1500, d=32, seed=0):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(n, d)).astype(np.float32)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    q = rng.normal(size=(50, d)).astype(np.float32)
    return x, q / np.linalg.norm(q, axis=1, keepdims=True)


def _recall(found, truth):
    return np.mean([len(set(f) & set(t)) / len(t) for f, t in zip(found, truth, strict=True)])


def test_exact_and_full_ivf_agree():
    x, q = _data()
    truth, _ = Exact(x).search(q, 10)
    ivf = IVF(x, nprobe=10**6)
    assert _recall(ivf.search(q, 10)[0], truth) == 1.0


def test_hnsw_finds_most_neighbours_with_few_distances():
    x, q = _data()
    truth, _ = Exact(x).search(q, 10)
    h = HNSW(x, M=12, ef_construction=60, ef_search=64)
    found, _ = h.search(q, 10)
    assert _recall(found, truth) > 0.9
    assert h.distances / len(q) < len(x)


def test_int8_is_four_times_smaller():
    x, q = _data()
    assert Int8(x).nbytes() < Exact(x).nbytes() / 3.5
    truth, _ = Exact(x).search(q, 10)
    assert _recall(Int8(x).search(q, 10)[0], truth) > 0.9
