"""The compiler: a campaign spec in, a tuned agent out.

compile(spec) writes synthetic examples from the spec, fits an intent and an attribute classifier, indexes the
catalog and FAQ, and tunes three thresholds on held-back synthetic wording against the creator's own values. The
agent it returns answers deterministically whenever it can, calls the LLM only where it is unsure, and runs every
action through the guard."""
from __future__ import annotations

import itertools
import re
from dataclasses import asdict, dataclass

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, make_pipeline

from cac import llm
from cac.compiler import guard, synth
from cac.retrieve.index import build_index
from cac.spec import Campaign
from cac.world.followers import CORRECT, Message
from cac.world.outcomes import Decision, expected_value, grade

_NORM = re.compile(r"[^a-z0-9%\s]")

# Generic shop vocabulary, part of the framework rather than any one campaign. A product question is answered
# deterministically only when it names exactly one of these attributes; anything else goes to the LLM.
ATTR_LEXICON = {
    "price": ["how much", "price", "prices", "cost", "costs", "expensive", "cheap", "pricing", "quanto", "cuanto", "precio",
              "preco"],
    "material": ["made of", "made from", "material", "materials", "ingredient", "ingredients", "fabric", "contains",
                 "what s in"],
    "shipping": ["ship", "ships", "shipping", "delivery", "deliver", "delivered", "arrive", "arrives", "dispatch",
                 "send out", "how long", "how fast", "how quickly", "get to me"],
    "stock": ["in stock", "available", "availability", "sold out", "left", "still have", "restock", "still order",
              "still buy"],
}


def norm(text: str) -> str:
    return " ".join(_NORM.sub(" ", text.lower()).split())


def _edit1(a: str, b: str) -> bool:
    """True when a and b differ by at most one insertion, deletion, substitution or adjacent swap."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    if la > lb:
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


@dataclass
class Thresholds:
    tau_intent: float
    tau_ret: float
    tau_low: float


@dataclass
class Feat:
    kw_hit: bool
    n_tokens: int
    intent: str
    p_intent: float
    p_optin: float
    attr: str
    p_attr: float
    lex_pid: str | None
    dense_pid: str
    dense_sim: float
    faq_id: str
    faq_sim: float


def _vectoriser() -> FeatureUnion:
    return FeatureUnion([("c", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=1)),
                         ("w", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"[^\s]+"))])


class Agent:
    def __init__(self, c: Campaign, cfg: dict, seed: int = 0, index_kind: str | None = None):
        self.c, self.cfg = c, cfg
        self.examples = synth.build(c, int(cfg["compiler"]["synth_per_intent"]), seed)
        fit = [e for e in self.examples if e.part == "fit"]
        self.intent_clf = make_pipeline(_vectoriser(), LogisticRegression(C=6.0, max_iter=4000))
        self.intent_clf.fit([norm(e.text) for e in fit], [e.intent for e in fit])
        prod = [e for e in fit if e.intent == "product"]
        self.attr_clf = make_pipeline(_vectoriser(), LogisticRegression(C=6.0, max_iter=4000))
        self.attr_clf.fit([norm(e.text) for e in prod], [e.attr for e in prod])
        self._lexicon()
        texts = [norm(p.text()) for p in c.products]
        self.lsa_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        x = self.lsa_vec.fit_transform(texts + [norm(e.text) for e in fit])
        dims = min(int(cfg["retrieval"]["dims"]), x.shape[1] - 1)
        self.svd = TruncatedSVD(n_components=dims, random_state=seed).fit(x)
        self.product_vecs = self._embed(texts)
        self.index = build_index(index_kind or cfg["retrieval"]["index"], self.product_vecs)
        self.faq_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.faq_mat = self.faq_vec.fit_transform([norm(f.q) for f in c.faq] + [norm(e.text) for e in fit if e.intent == "faq"])
        self.faq_mat = self.faq_mat[: len(c.faq)]
        d = cfg["compiler"]["defaults"]
        self.th = Thresholds(d["tau_intent"], d["tau_ret"], d["tau_low"])
        self.tuned = False

    # ---- features -------------------------------------------------------------------------------------------
    def _embed(self, texts: list[str]) -> np.ndarray:
        v = self.svd.transform(self.lsa_vec.transform(texts)).astype(np.float32)
        v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
        return v

    def _lexicon(self) -> None:
        self.base_names = {b["name"]: [norm(b["name"]), *(norm(a) for a in b["aliases"])] for b in self.c.bases}
        v1 = sorted({p.v1 for p in self.c.products}, key=len, reverse=True)
        v2 = sorted({p.v2 for p in self.c.products}, key=len, reverse=True)
        self.v1, self.v2 = [norm(v) for v in v1], [norm(v) for v in v2]
        self.by_combo = {(p.base, norm(p.v1), norm(p.v2)): p.id for p in self.c.products}

    def _match_base(self, toks: list[str]) -> tuple[str | None, float]:
        best, score = None, 0.0
        for base, names in self.base_names.items():
            for name in names:
                parts = name.split()
                hit = sum(any(t == p or (len(p) >= 5 and _edit1(t, p)) for t in toks) for p in parts) / len(parts)
                if hit > score:
                    best, score = base, hit
        return best, score

    @staticmethod
    def _find(text: str, values: list[str]) -> str | None:
        padded = f" {text} "
        for v in values:
            if f" {v} " in padded:
                return v
        return None

    @staticmethod
    def _attrs(text: str) -> list[str]:
        padded = f" {text} "
        return [a for a, words in ATTR_LEXICON.items() if any(f" {w} " in padded for w in words)]

    def _kw_hit(self, toks: list[str]) -> bool:
        kw = self.c.keyword.lower()
        joined = "".join(t for t in toks if len(t) == 1)
        return any(_edit1(t, kw) for t in toks if len(t) >= 3) or kw in joined

    def features(self, texts: list[str]) -> list[Feat]:
        n = [norm(t) for t in texts]
        pi = self.intent_clf.predict_proba(n)
        classes = list(self.intent_clf.classes_)
        pa = self.attr_clf.predict_proba(n)
        aclasses = list(self.attr_clf.classes_)
        q = self._embed(n)
        dpid, dsim = self.index.search(q, 1)
        fs = (self.faq_vec.transform(n) @ self.faq_mat.T).toarray()
        out = []
        for i, t in enumerate(n):
            toks = t.split()
            base, score = self._match_base(toks)
            v1, v2 = self._find(t, self.v1), self._find(t, self.v2)
            lex = None
            if base is not None and score >= 0.999 and v1 is not None:
                if v2 is not None:
                    lex = self.by_combo[(base, v1, v2)]
                else:
                    lex = next(pid for (b, a, _), pid in self.by_combo.items() if b == base and a == v1) + "#nov2"
            k = int(np.argmax(pi[i]))
            found = self._attrs(t)
            if found:
                ka = max((aclasses.index(a) for a in found), key=lambda j: pa[i, j])
                p_attr = 1.0
            else:
                ka, p_attr = int(np.argmax(pa[i])), 0.0
            kf = int(np.argmax(fs[i]))
            words = sum(len(w) > 1 for w in toks) + (1 if any(len(w) == 1 for w in toks) else 0)  # spelled-out letters count once
            out.append(Feat(kw_hit=self._kw_hit(toks), n_tokens=words, intent=classes[k], p_intent=float(pi[i, k]),
                            p_optin=float(pi[i, classes.index("optin")]), attr=aclasses[ka], p_attr=p_attr,
                            lex_pid=lex, dense_pid=self.c.products[int(dpid[i, 0])].id, dense_sim=float(dsim[i, 0]),
                            faq_id=self.c.faq[kf].id, faq_sim=float(fs[i, kf])))
        return out

    # ---- routing --------------------------------------------------------------------------------------------
    def route(self, f: Feat, th: Thresholds) -> Decision | None:
        """A deterministic decision, or None when the LLM should take this message."""
        det = lambda action, intent, **kw: Decision(action=action, route="det", predicted=intent, **kw)  # noqa: E731
        if f.kw_hit and (f.n_tokens <= 4 or f.p_optin >= 0.3):
            return det("send_offer", "optin")
        if f.n_tokens == 0:  # emoji only
            return det("reply_thanks", "praise")
        if f.p_intent < th.tau_intent:
            return None
        i = f.intent
        if i == "product":
            if f.p_attr < th.tau_intent:
                return None
            if f.lex_pid is not None:
                pid = f.lex_pid.removesuffix("#nov2")
                if f.lex_pid.endswith("#nov2") and f.attr == "stock":
                    return None
                return det("answer_product", i, pid=pid, attr=f.attr)
            if f.dense_sim >= th.tau_ret:
                return det("answer_product", i, pid=f.dense_pid, attr=f.attr)
            if f.dense_sim < th.tau_low:
                return det("handoff", "unknown")
            return None
        if i == "faq":
            if f.faq_sim >= th.tau_ret:
                return det("answer_faq", i, faq_id=f.faq_id)
            if f.faq_sim < th.tau_low:
                return det("handoff", "unknown")
            return None
        return det(CORRECT[i], i)

    def decide(self, msgs: list[Message], feats: list[Feat] | None = None, th: Thresholds | None = None,
               use_guard: bool = True, llm_scale: float = 1.0) -> list[Decision]:
        feats = feats if feats is not None else self.features([m.text for m in msgs])
        th = th or self.th
        out = []
        for m, f in zip(msgs, feats, strict=True):
            d = self.route(f, th)
            if d is None:
                d = llm.decide(m, self.c, self.cfg, llm_scale)
            out.append(guard.apply(d, m, self.c) if use_guard else d)
        return out

    # ---- tuning ---------------------------------------------------------------------------------------------
    def _llm_expected(self, intent: str) -> float:
        cfg, c = self.cfg, self.c
        acc = cfg["llm"]["accuracy"][intent]
        ev0 = expected_value(intent, c, cfg, 0.0)
        evh = cfg["team"]["accuracy"] * expected_value(intent, c, cfg, cfg["compiler"]["typical_human_delay_min"]) \
            - cfg["team"]["cost_per_reply_eur"]
        wrong = -cfg["penalties"]["wrong_answer_eur"]
        err = {"optin": 0.0, "ineligible": ev0, "product": 0.5 * wrong + 0.5 * evh, "unknown": evh,
               "faq": 0.5 * wrong + 0.5 * evh, "order": evh, "refund": evh, "collab": 0.0, "praise": 0.0,
               "spam": -cfg["penalties"]["spam_reply_eur"]}[intent]
        return acc * ev0 + (1 - acc) * err - llm.call_cost_usd(cfg)

    def _det_value(self, m: Message, d: Decision) -> float:
        cfg, c = self.cfg, self.c
        g = grade(m, d, c)
        if g == "correct":
            return expected_value(m.intent, c, cfg, 0.0)
        if g == "handoff":
            return cfg["team"]["accuracy"] * expected_value(m.intent, c, cfg, cfg["compiler"]["typical_human_delay_min"]) \
                - cfg["team"]["cost_per_reply_eur"]
        return {"wrong": -cfg["penalties"]["wrong_answer_eur"], "violation": -cfg["penalties"]["violation_eur"],
                "spam_reply": -cfg["penalties"]["spam_reply_eur"]}.get(g, 0.0)

    def tune(self) -> dict:
        tune = [e for e in self.examples if e.part == "tune"]
        msgs = [Message(mid=i, t=0.0, channel="dm", text=e.text, lang="en", intent=e.intent, eligible=e.eligible,
                        pid=e.pid, attr=e.attr, faq_id=e.faq_id) for i, e in enumerate(tune)]
        feats = self.features([m.text for m in msgs])
        llm_ev = {i: self._llm_expected(i) for i in CORRECT}
        g = self.cfg["compiler"]["grid"]
        best, best_v, table = None, -1e18, []
        for ti, tr, tl in itertools.product(g["tau_intent"], g["tau_ret"], g["tau_low"]):
            if tl >= tr:
                continue
            th = Thresholds(ti, tr, tl)
            v, n_llm = 0.0, 0
            for m, f in zip(msgs, feats, strict=True):
                d = self.route(f, th)
                if d is None:
                    v += llm_ev[m.intent]
                    n_llm += 1
                else:
                    v += self._det_value(m, guard.apply(d, m, self.c))
            table.append({**asdict(th), "value_per_msg": v / len(msgs), "llm_share": n_llm / len(msgs)})
            if v > best_v:
                best, best_v = th, v
        self.th, self.tuned = best, True
        return {"chosen": asdict(best), "value_per_msg": best_v / len(msgs), "grid": table,
                "synthetic_examples": len(self.examples)}


def compile_campaign(c: Campaign, cfg: dict, seed: int = 0, tune: bool = True, index_kind: str | None = None) -> Agent:
    a = Agent(c, cfg, seed, index_kind)
    if tune:
        a.tune_report = a.tune()
    return a

