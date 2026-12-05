# 0003 Exact search for one creator's catalog

**Context.** Product questions that the lexicon cannot resolve are matched by embedding. Four indexes were built and
measured (`cac bench`): exact, int8, IVF and HNSW.

**Decision.** Use exact search per creator. A catalog is hundreds of products; one matrix product takes well under a
millisecond at recall 1.0 and needs no build step or tuning.

**Consequences.** If catalogs grow to marketplace size, switch `retrieval.index` to `ivf`: at 40,000 items it
reached 99% recall with nprobe=4 at a fraction of exact search's latency. The pure-Python HNSW builds slowly and
plateaued below 99% recall on near-duplicate product vectors; use a compiled library if HNSW is needed.
