# SKILLS.md

## Add a creator
1. Write `configs/campaigns/<id>.yml` (task, keyword, offer, catalog with two variant dimensions, FAQ, rules, tools).
2. Add its not-carried products to `NEGATIVE_PRODUCTS` in `src/cac/world/phrasing.py` (the world's, not the compiler's).
3. `cac compile <id>` and `cac ask <id> "..."` to sanity-check; `pytest -q`.
A new held-out creator after the lock means a new held-out attempt: log it in `docs/HELDOUT_LOG.md`.

## Change the compiler
Change `src/cac/compiler/`, run `cac dev`, compare with the last `reports/dev.json`, then `cac report`.
Never tune against held-out numbers.

## Try another LLM assumption
Edit `llm:` in `configs/lab.yml` (accuracy, latency, price) or the `sensitivity_scale` list; rerun `cac dev`.

## Refresh the README and console
`cac report`, then `cd web && npm run fixture && npm test`.
