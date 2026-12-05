"""The designs compared on the same followers.

keyword_flow      today's comment-to-DM automation: the keyword gets the offer, other DMs go to the team inbox,
                  other comments get nothing; replies leave in arrival order
llm_every_turn    every message goes to the LLM agent; actions pass the guard; priority queue
llm_no_guard      the same without the guard
compiled          the compiled agent: deterministic where it is confident, LLM otherwise, guard, priority queue
compiled_untuned  default thresholds instead of the tuned ones
compiled_no_guard tuned, without the guard
compiled_fifo     tuned and guarded, but replies leave in arrival order during a spike"""
from __future__ import annotations

from cac import llm
from cac.compiler import guard
from cac.compiler.compile import Agent, Feat, Thresholds
from cac.spec import Campaign
from cac.world.followers import Message
from cac.world.outcomes import Decision, has_keyword

DESIGNS = ("keyword_flow", "llm_every_turn", "llm_no_guard", "compiled", "compiled_untuned", "compiled_no_guard", "compiled_fifo")
SCHEDULER = {"keyword_flow": "fifo", "compiled_fifo": "fifo"}


def keyword_flow(msgs: list[Message], c: Campaign) -> list[Decision]:
    out = []
    for m in msgs:
        if has_keyword(m.text, c.keyword):
            out.append(Decision("send_offer", "rule", predicted="optin"))
        elif m.channel == "dm":
            out.append(Decision("handoff", "rule", predicted="unknown"))
        else:
            out.append(Decision("ignore", "none"))
    return out


def decide(design: str, msgs: list[Message], c: Campaign, cfg: dict, agent: Agent, feats: list[Feat],
           llm_scale: float = 1.0) -> list[Decision]:
    if design == "keyword_flow":
        return keyword_flow(msgs, c)
    if design in ("llm_every_turn", "llm_no_guard"):
        ds = [llm.decide(m, c, cfg, llm_scale) for m in msgs]
        return ds if design == "llm_no_guard" else [guard.apply(d, m, c) for d, m in zip(ds, msgs, strict=True)]
    th = agent.th
    if design == "compiled_untuned":
        dft = cfg["compiler"]["defaults"]
        th = Thresholds(dft["tau_intent"], dft["tau_ret"], dft["tau_low"])
    return agent.decide(msgs, feats, th, use_guard=design != "compiled_no_guard", llm_scale=llm_scale)
