# 0001 Compile the campaign; do not prompt per message

**Context.** Most creator DMs are repetitive: the keyword, a price, a size, shipping, an order number. Sending each
one to an LLM costs money and seconds, and every call is a chance for a made-up fact or a broken rule.

**Decision.** Compile each campaign once into classifiers, a catalog lexicon, an index and three thresholds. At run
time answer deterministically when confident; call the LLM only below the thresholds.

**Consequences.** Most messages are answered in milliseconds from catalog records. The thresholds trade LLM calls
against deterministic mistakes, so they are tuned per campaign on the creator's own values (ADR 0002).
