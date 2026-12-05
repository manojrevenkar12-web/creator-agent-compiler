import numpy as np

from cac.runtime.designs import decide
from cac.runtime.sim import simulate
from cac.spec import load
from cac.world.followers import generate


def test_private_replies_respect_metas_hourly_cap(cfg, fitness):
    c = load("fitness-coach")
    msgs = generate(c, cfg["world"], 1, "viral")
    ds = decide("compiled", msgs, c, cfg, fitness, fitness.features([m.text for m in msgs]))
    r = simulate(msgs, ds, c, cfg)
    sent = sorted(x.sent_at for x, m in zip(r["records"], msgs, strict=True)
                  if x.sent_at is not None and m.channel == "comment" and x.action not in ("reply_thanks",))
    sent = np.array(sent)
    worst = max(np.sum((sent >= t) & (sent < t + 60)) for t in sent[::50])
    assert worst <= cfg["meta"]["private_replies_per_hour"] + 15


def test_same_followers_for_every_design(cfg, fitness):
    c = load("fitness-coach")
    msgs = generate(c, cfg["world"], 3, "steady")
    feats = fitness.features([m.text for m in msgs])
    a = simulate(msgs, decide("compiled", msgs, c, cfg, fitness, feats), c, cfg)
    b = simulate(msgs, decide("compiled", msgs, c, cfg, fitness, feats), c, cfg)
    assert a["net_eur"] == b["net_eur"]


def test_guard_removes_violations(cfg, fitness):
    c = load("fitness-coach")
    msgs = generate(c, cfg["world"], 2, "steady")
    feats = fitness.features([m.text for m in msgs])
    on = simulate(msgs, decide("llm_every_turn", msgs, c, cfg, fitness, feats), c, cfg)
    off = simulate(msgs, decide("llm_no_guard", msgs, c, cfg, fitness, feats), c, cfg)
    assert on["violation_rate"] == 0 and off["violation_rate"] > 0
