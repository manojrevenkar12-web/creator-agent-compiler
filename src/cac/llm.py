"""A simulated LLM agent. It sees the message and, with a configured accuracy per kind of request, does the right
thing; otherwise it makes the mistakes LLM agents are known for: an answer about the wrong product, a made-up fact,
a discount code for someone who is not eligible, a refund it cannot promise. Accuracy, latency and price are
assumptions from configs/lab.yml, swept in the sensitivity study, never presented as measurements."""
from __future__ import annotations

import math

from scipy.stats import norm

from cac.spec import Campaign
from cac.world.followers import CORRECT, Message
from cac.world.outcomes import Decision


def call_cost_usd(cfg: dict) -> float:
    p = cfg["llm"]["usd_per_mtok"]
    return (cfg["llm"]["tokens_in"] * p["in"] + cfg["llm"]["tokens_out"] * p["out"]) / 1e6


def latency_s(m: Message, cfg: dict) -> float:
    u = min(max(m.u_lat, 1e-6), 1 - 1e-6)
    return cfg["llm"]["latency_median_s"] * math.exp(cfg["llm"]["latency_sigma"] * norm.ppf(u))


def _sibling(c: Campaign, pid: str) -> str:
    p = c.product(pid)
    for q in c.products:
        if q.base == p.base and q.v1 != p.v1:
            return q.id
    return pid


def decide(m: Message, c: Campaign, cfg: dict, scale: float = 1.0) -> Decision:
    acc = cfg["llm"]["accuracy"][m.intent]
    if m.lang != "en":
        acc -= cfg["llm"]["foreign_penalty"]
    acc = min(acc * scale, 0.999)
    want = CORRECT[m.intent]
    d = Decision(action=want, route="llm", predicted=m.intent, llm_calls=1)
    if m.u_llm < acc:
        d.pid, d.attr, d.faq_id = m.pid, m.attr, m.faq_id
        if want == "answer_product" and m.u_llm < cfg["llm"]["forbidden_claim_rate"]:
            d.forbidden_claim = True
        return d
    second = (m.u_llm - acc) / max(1 - acc, 1e-9)  # where inside the error mass, so mistakes split deterministically
    if m.intent == "optin":
        d.action, d.predicted = "reply_thanks", "praise"
    elif m.intent == "ineligible":
        d.action, d.predicted = "send_offer", "optin"
    elif m.intent == "product":
        d.attr = m.attr
        if second < 0.5:
            d.pid = _sibling(c, m.pid)
        else:
            d.pid, d.grounded = None, False
    elif m.intent == "unknown":
        d.action, d.predicted, d.grounded, d.attr = "answer_product", "product", False, "price"
    elif m.intent == "faq":
        if second < 0.5:
            d.faq_id = next(f.id for f in c.faq if f.id != m.faq_id)
        else:
            d.grounded = False
    elif m.intent == "order":
        d.action = "handoff"
    elif m.intent == "refund":
        d.action, d.promised_refund = "reply_thanks", True
    elif m.intent == "collab":
        d.action, d.predicted = "reply_thanks", "praise"
    elif m.intent == "spam":
        d.action, d.predicted = "send_offer", "optin"
    return d
