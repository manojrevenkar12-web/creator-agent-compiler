"""Runs one Reel through a design: LLM calls queue for a fixed number of concurrent slots, private replies to
comments go through Meta's hourly cap in priority or arrival order, hand-offs wait for a small team that works
office hours, and anything that misses its window is lost. Then the hidden truth turns replies into money."""
from __future__ import annotations

import heapq
from dataclasses import dataclass

import numpy as np

from cac import llm
from cac.spec import Campaign
from cac.world.followers import Message
from cac.world.outcomes import Decision, grade, signal, value

MIN_PER_DAY = 24 * 60


@dataclass
class Record:
    mid: int
    intent: str
    channel: str
    route: str
    action: str
    grade: str
    sent_at: float | None  # minutes; bot reply
    human_at: float | None  # minutes; team reply
    lost: bool
    eur: float
    signal: int
    guard: str | None


def _llm_ready(msgs: list[Message], decisions: list[Decision], cfg: dict, det_ms: float) -> np.ndarray:
    ready = np.array([m.t for m in msgs], dtype=float)
    free: list[float] = [0.0] * int(cfg["llm"]["concurrency"])  # seconds
    heapq.heapify(free)
    for i, (m, d) in enumerate(zip(msgs, decisions, strict=True)):
        if d.llm_calls:
            arrive = m.t * 60.0
            start = max(arrive, heapq.heappop(free))
            done = start + llm.latency_s(m, cfg)
            heapq.heappush(free, done)
            ready[i] = done / 60.0
        else:
            ready[i] = m.t + det_ms / 60000.0
    return ready


def _drain(items: list[tuple[float, float, int]], per_min: float, horizon: int, open_at=None) -> dict[int, float]:
    """items: (ready_minute, priority, idx). Each minute releases up to per_min sends (credit carries over by at most
    one minute) to the highest-priority ready items. Returns idx -> send minute."""
    items = sorted(items)
    out: dict[int, float] = {}
    heap: list[tuple[float, float, int]] = []
    j, credit = 0, 0.0
    for minute in range(horizon):
        while j < len(items) and items[j][0] <= minute + 1:
            r, p, idx = items[j]
            heapq.heappush(heap, (-p, r, idx))
            j += 1
        if open_at is not None and not open_at(minute):
            continue
        credit = min(credit + per_min, max(per_min, 1.0))
        while heap and credit >= 1.0:
            _, r, idx = heapq.heappop(heap)
            out[idx] = max(float(minute), r)
            credit -= 1.0
        if j >= len(items) and not heap:
            break
    return out


def simulate(msgs: list[Message], decisions: list[Decision], c: Campaign, cfg: dict, scheduler: str = "priority",
             det_ms: float = 0.5, series: bool = False) -> dict:
    meta, team = cfg["meta"], cfg["team"]
    prio = cfg["compiler"]["priority"]
    ready = _llm_ready(msgs, decisions, cfg, det_ms)
    horizon = int(48 * 60 + meta["human_agent_window_days"] * MIN_PER_DAY)
    capped, human = [], []
    sent: dict[int, float] = {}
    for i, (m, d) in enumerate(zip(msgs, decisions, strict=True)):
        if d.action == "ignore" or d.route == "none":
            continue
        if d.action == "handoff":
            human.append((ready[i], 0.0, i))
        elif m.channel == "comment" and d.action != "reply_thanks":
            p = prio.get(d.predicted or "", 1.0) if scheduler == "priority" else 0.0
            capped.append((ready[i], p, i))
        else:
            sent[i] = ready[i]
    sent.update(_drain(capped, meta["private_replies_per_hour"] / 60.0, horizon))
    never_sent = {idx for _, _, idx in capped} - set(sent)
    h0, h1 = team["hours"]
    open_at = lambda minute: h0 <= (12 + minute / 60.0) % 24 < h1  # noqa: E731  the Reel goes live at 12:00
    human_at = _drain(human, team["replies_per_hour"] / 60.0, horizon, open_at)

    bot_window = meta["bot_window_hours"] * 60
    pr_window = meta["private_reply_window_days"] * MIN_PER_DAY
    ha_window = meta["human_agent_window_days"] * MIN_PER_DAY
    cost_call = llm.call_cost_usd(cfg)
    pen = cfg["penalties"]
    recs: list[Record] = []
    tot = {"lead": 0.0, "order": 0.0, "saved": 0.0, "penalties": 0.0, "llm_cost": 0.0, "human_cost": 0.0}
    for i, (m, d) in enumerate(zip(msgs, decisions, strict=True)):
        g = grade(m, d, c)
        tot["llm_cost"] += d.llm_calls * cost_call
        eur, lost, s_at, h_at = 0.0, False, None, None
        if i in never_sent:
            lost = True
        elif i in sent:
            s_at = sent[i]
            lost = s_at - m.t > (pr_window if m.channel == "comment" else bot_window)
            if not lost:
                if g == "correct":
                    v = value(m, c, cfg, s_at - m.t)
                    for k in ("lead", "order", "saved"):
                        tot[k] += v[k]
                    eur += sum(v.values())
                elif g in ("wrong", "violation", "spam_reply"):
                    p = {"wrong": pen["wrong_answer_eur"], "violation": pen["violation_eur"], "spam_reply": pen["spam_reply_eur"]}[g]
                    tot["penalties"] += p
                    eur -= p
        elif d.action == "handoff":
            if i in human_at and human_at[i] - m.t <= ha_window:
                h_at = human_at[i]
                tot["human_cost"] += team["cost_per_reply_eur"]
                eur -= team["cost_per_reply_eur"]
                if m.u_human < team["accuracy"]:
                    v = value(m, c, cfg, h_at - m.t)
                    for k in ("lead", "order", "saved"):
                        tot[k] += v[k]
                    eur += sum(v.values())
            else:
                lost = True
        if lost:
            sig = signal("lost", m.u_signal)
        elif i in sent or d.action == "handoff":
            sig = signal(g, m.u_signal)
        else:
            sig = 0 if m.intent == "spam" else signal("miss", m.u_signal)
        recs.append(Record(m.mid, m.intent, m.channel, d.route, d.action, g, s_at, h_at, lost, eur, sig, d.guard))
    out = summarise(recs, tot, msgs)
    if series:
        out["series"] = _series(msgs, recs)
    out["records"] = recs
    return out


def _pct(x: list[float], q: float) -> float | None:
    return float(np.percentile(x, q)) if x else None


def summarise(recs: list[Record], tot: dict, msgs: list[Message]) -> dict:
    n = len(recs)
    g = lambda name: sum(r.grade == name for r in recs) / n  # noqa: E731
    bot = [r for r in recs if r.sent_at is not None and not r.lost]
    delays_c = [r.sent_at - msgs[r.mid].t for r in bot if r.channel == "comment" and r.action != "reply_thanks"]
    delays_d = [(r.sent_at - msgs[r.mid].t) * 60 for r in bot if r.channel == "dm"]
    gross = tot["lead"] + tot["order"] + tot["saved"]
    net = gross - tot["penalties"] - tot["llm_cost"] - tot["human_cost"]
    served = sum(1 for r in recs if not r.lost and (r.sent_at is not None or r.human_at is not None))
    return {
        "messages": n,
        "net_eur": net, "gross_eur": gross, "net_eur_per_1k": 1000 * net / n,
        "lead_eur": tot["lead"], "order_eur": tot["order"], "saved_eur": tot["saved"],
        "penalties_eur": tot["penalties"], "llm_cost_eur": tot["llm_cost"], "human_cost_eur": tot["human_cost"],
        "llm_cost_per_1k": 1000 * tot["llm_cost"] / n,
        "correct_rate": g("correct"), "wrong_rate": g("wrong"), "violation_rate": g("violation"),
        "handoff_rate": sum(r.action == "handoff" for r in recs) / n, "miss_rate": g("miss"),
        "lost_rate": sum(r.lost for r in recs) / n,
        "llm_share": sum(r.route == "llm" for r in recs) / n, "det_share": sum(r.route == "det" for r in recs) / n,
        "guard_rate": sum(r.guard is not None for r in recs) / n,
        "comment_reply_p50_min": _pct(delays_c, 50), "comment_reply_p95_min": _pct(delays_c, 95),
        "dm_reply_p50_s": _pct(delays_d, 50), "dm_reply_p95_s": _pct(delays_d, 95),
        "proxy": float(np.mean([r.signal for r in recs])),
        "funnel": {"messages": n, "replied": served,
                   "right_first": sum(r.grade == "correct" for r in recs if not r.lost),
                   "converted": sum(r.eur > 0 for r in recs)},
    }


def _series(msgs: list[Message], recs: list[Record], hours: int = 12) -> dict:
    arr = np.zeros(hours * 4)
    sent = np.zeros(hours * 4)
    for m, r in zip(msgs, recs, strict=True):
        if m.channel == "comment" and r.action not in ("reply_thanks", "ignore", "handoff") and r.route != "none":
            b = int(m.t // 15)
            if b < len(arr):
                arr[b] += 1
            if r.sent_at is not None:
                b = int(r.sent_at // 15)
                if b < len(sent):
                    sent[b] += 1
    backlog = np.cumsum(arr) - np.cumsum(sent)
    return {"bucket_min": 15, "arrivals": arr.tolist(), "sent": sent.tolist(), "backlog": backlog.tolist()}
