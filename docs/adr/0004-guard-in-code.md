# 0004 Creator rules are enforced in code after every decision

**Context.** A prompt can ask an LLM not to promise refunds or hand out codes; it cannot guarantee it. Followers do
not complain when they get a code they should not have, so reaction-based evals do not catch it either.

**Decision.** Every action, deterministic or LLM, passes the guard: offers only to people who commented the keyword,
no refund promises, no forbidden claims, and product or FAQ answers only from a catalog or FAQ record.

**Consequences.** A guarded action becomes the safe one (ask for the keyword, or the team). It costs team time but
removes rule breaks; the paired comparison measures that trade.
