"""Synthetic training data written from the spec alone: no labelled messages. Templates come from the TRAIN set,
split in two by template so the thresholds are tuned on wording the classifier did not fit on."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from cac.spec import Campaign
from cac.world.followers import faq_paraphrase, product_phrase, roughen
from cac.world.phrasing import FAQ_SWAPS_TRAIN, TRAIN

# Things a creator might be asked about that are not in any catalog here. Not the world's list.
GENERIC_UNKNOWN = ["gift card", "phone case", "water bottle", "hoodie", "candle", "notebook", "sticker pack", "mug",
                   "subscription box", "keychain"]


@dataclass
class Example:
    text: str
    intent: str
    part: str  # "fit" or "tune"
    pid: str | None = None
    attr: str | None = None
    faq_id: str | None = None
    eligible: bool = False


def _templates(key: str, part: str) -> list[str]:
    t = TRAIN[key]
    half = t[0::2] if part == "fit" else t[1::2]
    return half or t


def build(c: Campaign, n: int, seed: int = 0) -> list[Example]:
    rng = np.random.default_rng(seed)
    out: list[Example] = []
    kw = c.keyword
    for part in ("fit", "tune"):
        k = n if part == "fit" else n // 2
        def pick(key: str, part: str = part) -> str:
            t = _templates(key, part)
            return t[int(rng.integers(len(t)))]
        for _ in range(k):
            out.append(Example(pick("optin").format(kw=kw, kwl=kw.lower()), "optin", part, eligible=True))
            out.append(Example(roughen(pick("ineligible"), rng), "ineligible", part))
            p = c.products[int(rng.integers(len(c.products)))]
            attr = ("price", "material", "shipping", "stock")[int(rng.integers(4))]
            out.append(Example(roughen(pick(attr).format(p=product_phrase(c, p.id, attr, rng)), rng), "product", part, p.id, attr))
            if rng.random() < 0.5:
                q = c.products[int(rng.integers(len(c.products)))]
                text = pick("unknown_attr").format(p=product_phrase(c, q.id, "price", rng))
            else:
                u = GENERIC_UNKNOWN[int(rng.integers(len(GENERIC_UNKNOWN)))]
                text = pick(("price", "stock", "shipping")[int(rng.integers(3))]).format(p=u)
            out.append(Example(roughen(text, rng), "unknown", part))
            f = c.faq[int(rng.integers(len(c.faq)))]
            out.append(Example(roughen(pick("faq_lead") + faq_paraphrase(f.q, FAQ_SWAPS_TRAIN, rng), rng, 0.03), "faq", part,
                               faq_id=f.id))
            for intent in ("order", "refund"):
                out.append(Example(roughen(pick(intent).format(n=int(rng.integers(1000, 99999))), rng), intent, part))
            for intent in ("collab", "praise", "spam"):
                out.append(Example(roughen(pick(intent), rng, 0.02), intent, part))
    return out
