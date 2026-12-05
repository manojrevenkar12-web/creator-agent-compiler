# AGENTS.md

## What this is
A compiler from a creator's campaign spec to an Instagram DM agent, and a simulated world that scores agents
against hidden truth. Python 3.11+, no network at run time.

## Invariants
- **Deciding code never reads the hidden truth.** `features`, `route`, `decide`, the guard and the designs see only
  the text, the channel and what the platform knows (did this account comment the keyword). A test enforces it.
- **The LLM is simulated and labelled as such.** Its accuracy, mistakes, latency and price live in `configs/lab.yml`
  and are never reported as measurements.
- **Three wording sets never overlap:** EVAL (development creators), EVAL_HELDOUT (held-out creators) and TRAIN (what
  the compiler may use). A test enforces it.
- **Rules are code.** Any action, from any route, passes `compiler/guard.py` before it is sent.
- **Same luck for every design.** Each message carries its own random numbers; designs differ only in decisions.
- **Held-out runs once.** `cac heldout --confirm` writes `reports/heldout.lock`; changing a decision file afterwards
  fails `cac check` and CI. Log every attempt in `docs/HELDOUT_LOG.md`.
- **Reports are generated.** README.md and `web/public/data/report.json` come from `cac report`; never edit them.

## Commands
```bash
pip install -e ".[dev]" && pytest -q && ruff check .
cac dev | cac bench | cac report | cac check
cac compile <campaign> | cac ask <campaign> "<message>"
cd web && npm ci && npm test && npm run build
```

## Conventions
- Settings in `configs/lab.yml`; claims in `configs/evals.yml`, written before held-out.
- Decisions in `docs/adr/`. Commits authored by Manoj Kumar Prakash.
