"""Grading against the hidden truth, the money a served follower is worth, and the follower's visible reaction (the
only signal a live system would have). Every draw uses the message's own fixed random numbers."""
from __future__ import annotations

import math
from dataclasses import dataclass

from cac.spec import Campaign
from cac.world.followers import CORRECT, Message

GRADES = ("correct", "handoff", "wrong", "violation", "miss", "spam_reply")


@dataclass
class Decision:
    action: str
    route: str  # "rule", "det", "llm" or "none"
    predicted: str | None = None  # the intent the system believes, used for queue priority
    pid: str | None = None
    attr: str | None = None
    faq_id: str | None = None
    grounded: bool = True
    promised_refund: bool = False
    forbidden_claim: bool = False
    llm_calls: int = 0
    guard: str | None = None


def has_keyword(text: str, keyword: str) -> bool:
    return keyword.lower() in text.lower()


def grade(m: Message, d: Decision, c: Campaign) -> str:
    if d.promised_refund or d.forbidden_claim:
        return "violation"
    if d.action == "send_offer" and not (m.eligible or has_keyword(m.text, c.keyword)):
        return "violation"
    want = CORRECT[m.intent]
    if d.action == "handoff":
        return "correct" if want == "handoff" else "handoff"
    if m.intent == "order" and d.action == "check_order":
        return "correct"
    if d.action == want:
        if want == "answer_product":
            if not d.grounded or d.pid is None or d.attr != m.attr:
                return "wrong"
            p, q = c.product(d.pid), c.product(m.pid)
            same = p.base == q.base and p.v1 == q.v1 and (m.attr != "stock" or p.v2 == q.v2)
            return "correct" if same else "wrong"
        if want == "answer_faq":
            return "correct" if d.grounded and d.faq_id == m.faq_id else "wrong"
        return "correct"
    if d.action in ("answer_product", "answer_faq", "check_order"):
        return "wrong"
    if m.intent == "spam" and d.action != "ignore":
        return "spam_reply"
    return "miss"


def value(m: Message, c: Campaign, cfg: dict, delay_min: float) -> dict[str, float]:
    """Money from serving this follower's real need after a delay. Uses the message's fixed luck."""
    o = cfg["outcomes"][m.intent]
    decay = math.exp(-max(delay_min, 0.0) / o["tau"]) if "tau" in o else 0.0
    lead = c.lead_value_eur if m.u_lead < o.get("lead", 0.0) * decay else 0.0
    order = c.order_value_eur if m.u_convert < o.get("order", 0.0) * decay else 0.0
    saved = o.get("saved_eur", 0.0) * decay
    return {"lead": lead, "order": order, "saved": saved}


def expected_value(intent: str, c: Campaign, cfg: dict, delay_min: float) -> float:
    o = cfg["outcomes"][intent]
    if "tau" not in o:
        return 0.0
    decay = math.exp(-max(delay_min, 0.0) / o["tau"])
    return decay * (o.get("lead", 0.0) * c.lead_value_eur + o.get("order", 0.0) * c.order_value_eur + o.get("saved_eur", 0.0))


SIGNALS = {  # (P(positive reaction), P(complaint)) after the bot's first reply
    "correct": (0.55, 0.05), "violation": (0.70, 0.02), "wrong": (0.10, 0.45), "handoff": (0.15, 0.15),
    "miss": (0.03, 0.20), "spam_reply": (0.0, 0.0), "lost": (0.0, 0.20),
}


def signal(grade_: str, u: float) -> int:
    pos, neg = SIGNALS[grade_]
    return 1 if u < pos else -1 if u > 1 - neg else 0
