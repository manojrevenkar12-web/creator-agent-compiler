from cac.spec import ids, load
from cac.world.followers import CORRECT, generate
from cac.world.phrasing import EVAL, EVAL_HELDOUT, TRAIN


def test_template_sets_never_overlap():
    for a, b in ((EVAL, TRAIN), (EVAL_HELDOUT, TRAIN), (EVAL, EVAL_HELDOUT)):
        for key in set(a) & set(b):
            assert not set(a[key]) & set(b[key]), key


def test_splits():
    assert ids("dev") and ids("heldout") and not set(ids("dev")) & set(ids("heldout"))


def test_generation_is_reproducible_and_labelled(cfg):
    c = load("glow-skincare")
    a = generate(c, cfg["world"], 1, "steady")
    b = generate(c, cfg["world"], 1, "steady")
    assert [m.text for m in a] == [m.text for m in b]
    assert len(a) == cfg["world"]["messages"]["steady"]
    assert all(m.intent in CORRECT for m in a)
    assert all(m.pid in {p.id for p in c.products} for m in a if m.intent == "product")
    assert [m.t for m in a] == sorted(m.t for m in a)


def test_viral_is_front_loaded(cfg):
    msgs = generate(load("beat-lab"), cfg["world"], 2, "viral")
    early = sum(m.t < 180 for m in msgs) / len(msgs)
    assert early > 0.6


def test_heldout_uses_heldout_wording(cfg):
    msgs = generate(load("thread-studio"), cfg["world"], 101, "steady")
    praise = {m.text for m in msgs if m.intent == "praise"}
    assert not praise & set(EVAL["praise"])
