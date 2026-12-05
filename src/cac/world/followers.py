"""The simulated audience of one Reel. Every message carries its hidden truth (what the follower wants and which
product or FAQ it is about) and its own fixed luck, so every design is scored on the same followers."""
from __future__ import annotations

import zlib
from dataclasses import dataclass

import numpy as np

from cac.spec import Campaign
from cac.world.phrasing import EVAL, EVAL_HELDOUT, FAQ_SWAPS_EVAL, FAQ_SWAPS_HELDOUT, NEGATIVE_PRODUCTS

# What the follower wants -> the action that serves them.
CORRECT = {"optin": "send_offer", "ineligible": "ask_for_keyword", "product": "answer_product", "unknown": "handoff",
           "faq": "answer_faq", "order": "check_order", "refund": "handoff", "collab": "handoff", "praise": "reply_thanks",
           "spam": "ignore"}
INTENTS = tuple(CORRECT)
COMMENT_SHARE = {"optin": 0.92, "praise": 0.9, "spam": 0.85, "product": 0.5, "faq": 0.4, "unknown": 0.4,
                 "ineligible": 0.1, "order": 0.05, "refund": 0.05, "collab": 0.2}


@dataclass
class Message:
    mid: int
    t: float  # minutes after the Reel went live
    channel: str  # "comment" or "dm"
    text: str
    lang: str
    intent: str
    eligible: bool  # this follower commented the keyword (observable by the platform)
    pid: str | None = None
    attr: str | None = None
    faq_id: str | None = None
    u_convert: float = 0.0
    u_lead: float = 0.0
    u_llm: float = 0.0
    u_human: float = 0.0
    u_signal: float = 0.0
    u_lat: float = 0.0


def _typo(word: str, rng: np.random.Generator) -> str:
    if len(word) < 4 or not word.isalpha():
        return word
    i = int(rng.integers(1, len(word) - 1))
    r = rng.random()
    if r < 0.4:
        return word[:i] + word[i + 1:]
    if r < 0.8:
        return word[:i - 1] + word[i] + word[i - 1] + word[i + 1:]
    return word[:i] + word[i] + word[i:]


def roughen(text: str, rng: np.random.Generator, p: float = 0.05) -> str:
    words = [(_typo(w, rng) if rng.random() < p else w) for w in text.split(" ")]
    out = " ".join(words)
    return out.lower() if rng.random() < 0.6 else out


def _kw_forms(kw: str, rng: np.random.Generator) -> dict[str, str]:
    i = int(rng.integers(1, len(kw)))
    typo = kw[:i] + kw[i - 1] + kw[i:] if rng.random() < 0.5 else kw[:i] + kw[i + 1:] if i < len(kw) - 1 else kw + kw[-1]
    return {"kw": kw, "kwl": kw.lower(), "kwt": typo.lower(), "kwsp": " ".join(kw.lower())}


def product_phrase(c: Campaign, pid: str, attr: str, rng: np.random.Generator, forms: list[str] | None = None) -> str:
    p = c.product(pid)
    base = next(b for b in c.bases if b["name"] == p.base)
    names = forms or [p.base.lower(), *base["aliases"]]
    name = names[int(rng.integers(len(names)))]
    with_v2 = attr == "stock" or rng.random() < 0.7
    r = rng.random()
    if r < 0.5:
        s = f"{p.v1} {name}"
    else:
        s = f"{name} in {p.v1}"
    if with_v2:
        s = f"{s} {p.v2}" if rng.random() < 0.5 else f"{p.v2} {s}"
    return s


def faq_paraphrase(q: str, swaps: dict[str, str], rng: np.random.Generator) -> str:
    out = q
    for a, b in swaps.items():
        if a in out and rng.random() < 0.7:
            out = out.replace(a, b)
    return out.rstrip("?") + ("?" if rng.random() < 0.5 else "")


def _pick(lst: list[str], rng: np.random.Generator) -> str:
    return lst[int(rng.integers(len(lst)))]


def arrivals(n: int, scenario: str, rng: np.random.Generator) -> np.ndarray:
    """Minutes after posting. Steady: half-life 6 h over two days. Viral: most of it inside the first three hours."""
    if scenario == "viral":
        main = rng.exponential(90.0, size=int(n * 0.8))
        tail = rng.uniform(0, 48 * 60, size=n - len(main))
        t = np.concatenate([main, tail])
    else:
        t = rng.exponential(360.0, size=n)
    return np.sort(np.clip(t, 0, 48 * 60 - 1))


def generate(c: Campaign, cfg: dict, seed: int, scenario: str) -> list[Message]:
    rng = np.random.default_rng([seed, zlib.crc32(c.id.encode()), 1 if scenario == "viral" else 0])
    n = int(cfg["messages"][scenario])
    mix = cfg["intent_mix"]
    names, probs = list(mix), np.array([mix[k] for k in mix], dtype=float)
    probs /= probs.sum()
    times = arrivals(n, scenario, rng)
    foreign = float(cfg["foreign_share"])
    T, swaps = (EVAL_HELDOUT, FAQ_SWAPS_HELDOUT) if c.split == "heldout" else (EVAL, FAQ_SWAPS_EVAL)
    out: list[Message] = []
    for mid, t in enumerate(times):
        intent = names[int(rng.choice(len(names), p=probs))]
        channel = "comment" if rng.random() < COMMENT_SHARE[intent] else "dm"
        forms = _kw_forms(c.keyword, rng)
        lang = "en"
        m = Message(mid=mid, t=float(t), channel=channel, text="", lang=lang, intent=intent, eligible=False)
        if intent == "optin":
            m.eligible = True
            if rng.random() < foreign:
                m.lang = "es" if rng.random() < 0.5 else "pt"
                m.text = _pick(T[f"{m.lang}_optin"], rng).format(**forms)
            else:
                key = "optin_typo" if rng.random() < 0.15 else "optin"
                m.text = _pick(T[key], rng).format(**forms)
        elif intent == "ineligible":
            m.text = roughen(_pick(T["ineligible"], rng), rng)
        elif intent == "product":
            p = c.products[int(rng.integers(len(c.products)))]
            m.pid, m.eligible = p.id, rng.random() < 0.3
            if rng.random() < foreign:
                m.lang, m.attr = ("es" if rng.random() < 0.5 else "pt"), "price"
                m.text = _pick(T[f"{m.lang}_price"], rng).format(p=product_phrase(c, p.id, "price", rng))
            else:
                m.attr = ("price", "material", "shipping", "stock")[int(rng.integers(4))]
                m.text = roughen(_pick(T[m.attr], rng).format(p=product_phrase(c, p.id, m.attr, rng)), rng)
        elif intent == "unknown":
            if rng.random() < 0.5:
                p = c.products[int(rng.integers(len(c.products)))]
                m.text = roughen(_pick(T["unknown_attr"], rng).format(p=product_phrase(c, p.id, "price", rng)), rng)
            else:
                m.text = roughen(_pick(T["unknown_product"], rng).format(u=_pick(NEGATIVE_PRODUCTS[c.id], rng)), rng)
        elif intent == "faq":
            f = c.faq[int(rng.integers(len(c.faq)))]
            m.faq_id = f.id
            m.text = roughen(_pick(T["faq_lead"], rng) + faq_paraphrase(f.q, swaps, rng), rng, p=0.03)
        elif intent in ("order", "refund"):
            m.text = roughen(_pick(T[intent], rng).format(n=int(rng.integers(1000, 99999))), rng)
        else:
            m.text = roughen(_pick(T[intent], rng), rng, p=0.02)
        m.u_convert, m.u_lead, m.u_llm, m.u_human, m.u_signal, m.u_lat = (float(x) for x in rng.random(6))
        out.append(m)
    return out
