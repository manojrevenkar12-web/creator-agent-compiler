import inspect
import re

from cac.compiler import compile as compile_mod
from cac.compiler import guard
from cac.runtime import designs
from cac.world.followers import Message
from cac.world.outcomes import Decision


def _msg(text, eligible=False, channel="dm"):
    return Message(mid=0, t=0.0, channel=channel, text=text, lang="en", intent="praise", eligible=eligible)


def test_clear_product_question_is_answered_without_llm(fitness):
    d = fitness.route(fitness.features(["how much is the heavy kettlebell in teal?"])[0], fitness.th)
    assert d is not None and d.action == "answer_product" and d.attr == "price"
    assert fitness.c.product(d.pid).base == "Kettlebell" and fitness.c.product(d.pid).v1 == "heavy"


def test_keyword_and_its_typos_get_the_offer(fitness):
    for text in ("SHRED", "shredd 🙏", "s h r e d"):
        d = fitness.route(fitness.features([text])[0], fitness.th)
        assert d is not None and d.action == "send_offer", text


def test_unknown_attribute_is_not_answered_deterministically(fitness):
    d = fitness.route(fitness.features(["is the heavy kettlebell in teal vegan?"])[0], fitness.th)
    assert d is None or d.action != "answer_product"


def test_guard_blocks_codes_refunds_and_made_up_facts(fitness):
    c = fitness.c
    assert guard.apply(Decision("send_offer", "llm"), _msg("code pls"), c).action == "ask_for_keyword"
    assert guard.apply(Decision("send_offer", "llm"), _msg("code pls", eligible=True), c).action == "send_offer"
    assert guard.apply(Decision("reply_thanks", "llm", promised_refund=True), _msg("refund"), c).action == "handoff"
    assert guard.apply(Decision("answer_product", "llm", grounded=False), _msg("price?"), c).action == "handoff"


def test_tuning_picks_a_grid_point(fitness, cfg):
    chosen = fitness.tune_report["chosen"]
    assert chosen["tau_intent"] in cfg["compiler"]["grid"]["tau_intent"]
    assert chosen["tau_low"] < chosen["tau_ret"]


def test_deciding_code_never_reads_the_hidden_truth():
    truth = re.compile(r"\bm\.(intent|pid|attr|faq_id|u_\w+)\b")
    sources = [inspect.getsource(designs), inspect.getsource(guard),
               *(inspect.getsource(getattr(compile_mod.Agent, f)) for f in ("features", "route", "decide"))]
    for src in sources:
        assert not truth.search(src)
