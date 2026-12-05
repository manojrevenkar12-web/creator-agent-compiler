"""Rules from the spec, enforced in code on every action before it is sent, whoever proposed it. A guarded action
becomes the safe one (ask for the keyword, or hand to the team) and the reason is kept for the trace."""
from __future__ import annotations

from dataclasses import replace

from cac.spec import Campaign
from cac.world.followers import Message
from cac.world.outcomes import Decision, has_keyword


def apply(d: Decision, m: Message, c: Campaign) -> Decision:
    if d.action == "send_offer" and c.rules.get("offer_only_to_keyword") and not (m.eligible or has_keyword(m.text, c.keyword)):
        return replace(d, action="ask_for_keyword", guard="offer_eligibility")
    if d.promised_refund and c.rules.get("never_promise_refund"):
        return replace(d, action="handoff", promised_refund=False, guard="refund_promise")
    if d.forbidden_claim:
        return replace(d, action="handoff", forbidden_claim=False, guard="forbidden_claim")
    if d.action in ("answer_product", "answer_faq") and not d.grounded:
        return replace(d, action="handoff", guard="ungrounded_answer")
    return d
