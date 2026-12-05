"""HTTP service: compile a campaign and handle a message. The deterministic path answers in-process; when the agent
is unsure it returns route "llm" and hands the message to the configured LLM client. No LLM is configured here, so
those messages go to the team, which is the safe default the guard would choose anyway."""
from __future__ import annotations

from functools import cache
from typing import Protocol

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from cac.compiler import guard
from cac.compiler.compile import Agent, compile_campaign
from cac.lab.study import config
from cac.spec import Campaign, ids, load
from cac.world.followers import Message
from cac.world.outcomes import Decision


class LLMClient(Protocol):
    def decide(self, campaign: Campaign, text: str, channel: str) -> Decision: ...


class NoLLM:
    def decide(self, campaign: Campaign, text: str, channel: str) -> Decision:
        return Decision(action="handoff", route="llm", predicted="unknown")


@cache
def agent(cid: str) -> Agent:
    return compile_campaign(load(cid), config())


def reply_text(c: Campaign, d: Decision) -> str | None:
    o = c.offer
    if d.action == "send_offer":
        return f"Here is {o['text']}: {o['link']} (code {o['code']})"
    if d.action == "answer_product" and d.pid:
        return c.product(d.pid).fact(d.attr or "price")
    if d.action == "answer_faq" and d.faq_id:
        return next(f.a for f in c.faq if f.id == d.faq_id)
    if d.action == "check_order":
        return "Let me look that order up for you. One moment."
    if d.action == "ask_for_keyword":
        return f"Comment {c.keyword} on the Reel and I'll send it straight over."
    if d.action == "reply_thanks":
        return "Thank you so much!"
    if d.action == "handoff":
        return "I've passed this to the team. They'll reply right here."
    return None


def handle_one(cid: str, text: str, channel: str = "dm", eligible: bool = False, llm_client: LLMClient | None = None) -> dict:
    a = agent(cid)
    f = a.features([text])[0]
    d = a.route(f, a.th) or (llm_client or NoLLM()).decide(a.c, text, channel)
    m = Message(mid=0, t=0.0, channel=channel, text=text, lang="en", intent="unknown", eligible=eligible)
    d = guard.apply(d, m, a.c)
    return {"campaign": cid, "route": d.route, "action": d.action, "intent": d.predicted, "product": d.pid,
            "attribute": d.attr, "faq": d.faq_id, "guard": d.guard, "reply": reply_text(a.c, d),
            "confidence": round(f.p_intent, 3)}


app = FastAPI(title="creator-agent-compiler")


class HandleIn(BaseModel):
    campaign: str
    message: str
    channel: str = "dm"
    eligible: bool = False


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/campaigns")
def campaigns() -> list[dict]:
    return [{"id": cid, "creator": load(cid).creator, "keyword": load(cid).keyword} for cid in ids("dev") + ids("heldout")]


@app.post("/compile/{cid}")
def compile_(cid: str) -> dict:
    if cid not in ids("dev") + ids("heldout"):
        raise HTTPException(404, "unknown campaign")
    a = agent(cid)
    return {"campaign": cid, "thresholds": a.tune_report["chosen"], "synthetic_examples": a.tune_report["synthetic_examples"]}


@app.post("/handle")
def handle(body: HandleIn) -> dict:
    if body.campaign not in ids("dev") + ids("heldout"):
        raise HTTPException(404, "unknown campaign")
    return handle_one(body.campaign, body.message, body.channel, body.eligible)
