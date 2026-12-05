# Held-out log

The held-out creators (wander-presets, thread-studio; seeds 101-103) run once, after the claims in
`configs/evals.yml` are written. Every attempt is recorded here.

## Attempt 1 (5 December 2026) - final

- Run once with `cac heldout --confirm` after commit "Campaign compiler, simulated Instagram world, dev study and
  pre-registered claims". Locked in `reports/heldout.lock`.
- **12 of 14 claims hold.** Failed:
  - `beats_llm_every_turn`: +€47 per 1,000 messages on average (9 of 12 runs), 95% interval -€13 to €104.
  - `fewer_wrong_answers`: 1.05% against 1.02% for the LLM on every message.
- Cause, found after the run (no held-out number was used to change anything): the catalog lexicon's typo
  tolerance let "skirt" match the alias "shirt" before the exact match "skirt", so thread-studio questions about
  the Wrap Skirt were answered about the Linen Shirt. Also, "do you have a denim jacket too?" was read as asking for
  the code.
- Next step, outside this locked run: score exact alias matches above typo matches, and add "do you have" / "any …
  in your shop" product questions to the compiler's synthetic wording. Any new held-out run would need new creators.
