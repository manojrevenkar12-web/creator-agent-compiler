"""Writes README.md from docs/README.template.md and the console's data from the reports. Never edit README.md or
web/public/data/report.json by hand: CI regenerates both and fails on any difference."""
from __future__ import annotations

import json
import re
import sys

import yaml

from cac.lab import lock
from cac.lab.contract import evaluate
from cac.paths import CONFIG, REPORTS, ROOT, WEB_DATA
from cac.runtime.designs import DESIGNS
from cac.spec import ids, load

LABEL = {"keyword_flow": "Keyword flow (today)", "llm_every_turn": "LLM on every message", "llm_no_guard": "LLM, no guard",
         "compiled": "**Compiled agent**", "compiled_untuned": "Compiled, default thresholds",
         "compiled_no_guard": "Compiled, no guard", "compiled_fifo": "Compiled, replies in arrival order"}


def _load(name: str):
    p = REPORTS / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def pct(v, d: int = 1) -> str:
    return "–" if v is None else f"{100 * v:.{d}f}%"


def eur(v, d: int = 0) -> str:
    if v is None:
        return "–"
    sign = "−" if v < -0.5 * 10 ** -d else ""
    return f"{sign}€{abs(v):,.{d}f}"


def num(v, d: int = 2) -> str:
    return "–" if v is None else f"{v:,.{d}f}"


def _table(head: list[str], rows: list[list[str]], align: str | None = None) -> str:
    align = align or "|---|" + "---:|" * (len(head) - 1)
    return "\n".join(["| " + " | ".join(head) + " |", align] + ["| " + " | ".join(r) + " |" for r in rows])


def _secs(v: float) -> str:
    return f"{1000 * v:.0f} ms" if v < 1 else f"{v:.1f} s"


def headline(s: dict) -> str:
    names = ["keyword_flow", "llm_every_turn", "compiled"]
    m = s["designs"]
    v = s["by_scenario"]["viral"]
    rows = [
        ["Net value per 1,000 messages", *[eur(m[n]["net_eur_per_1k"]) for n in names]],
        ["Right first action", *[pct(m[n]["correct_rate"]) for n in names]],
        ["Wrong answers", *[pct(m[n]["wrong_rate"], 2) for n in names]],
        ["Creator rule broken", *[pct(m[n]["violation_rate"], 2) for n in names]],
        ["Messages that needed an LLM call", *[pct(m[n]["llm_share"]) for n in names]],
        ["LLM spend per 1M messages", *[f"${1000 * m[n]['llm_cost_per_1k']:,.0f}" for n in names]],
        ["DM reply, median", *[_secs(m[n]["dm_reply_p50_s"]) for n in names]],
        ["Messages lost (window closed)", *[pct(m[n]["lost_rate"]) for n in names]],
        ["Viral Reel: net value per 1,000", *[eur(v[n]["net_eur_per_1k"]) for n in names]],
    ]
    rows = [[r[0], *r[1:-1], f"**{r[-1]}**"] for r in rows]
    return _table(["", "Keyword flow (today)", "LLM on every message", "**Compiled agent**"], rows)


def designs_table(s: dict) -> str:
    rows = []
    for d in DESIGNS:
        m = s["designs"][d]
        rows.append([LABEL[d], f"{eur(m['net_eur_per_1k'])} ± {m['net_eur_per_1k_sd']:.0f}", pct(m["correct_rate"]), pct(m["wrong_rate"], 2),
                     pct(m["violation_rate"], 2), pct(m["handoff_rate"]), pct(m["lost_rate"]), pct(m["llm_share"]),
                     f"${1000 * m['llm_cost_per_1k']:,.0f}", num(m["comment_reply_p95_min"], 0), num(m["proxy"], 3)])
    return _table(["Design", "Net € per 1k (± sd over seeds)", "Right first action", "Wrong", "Rule broken", "To the team",
                   "Lost", "LLM share", "LLM $ per 1M msgs", "Comment reply p95 (min)", "Reaction score"], rows)


def money_table(s: dict) -> str:
    rows = []
    for d in ("keyword_flow", "llm_every_turn", "compiled"):
        mm = s["designs"][d]["money"]
        rows.append([LABEL[d], eur(mm["lead_eur"]), eur(mm["order_eur"]), eur(mm["saved_eur"]), eur(-mm["penalties_eur"]),
                     eur(-mm["human_cost_eur"]), eur(-mm["llm_cost_eur"], 2), eur(s["designs"][d]["net_eur_per_1k"])])
    return _table(["Per 1,000 messages", "Email leads", "Orders", "Support saved", "Mistakes", "Team time", "LLM", "Net"], rows)


def scenario_table(s: dict) -> str:
    rows = [[LABEL[d], eur(s["by_scenario"]["steady"][d]["net_eur_per_1k"]), eur(s["by_scenario"]["viral"][d]["net_eur_per_1k"]),
             num(s["by_scenario"]["viral"][d]["comment_reply_p95_min"], 0), pct(s["by_scenario"]["viral"][d]["lost_rate"])] for d in DESIGNS]
    return _table(["Design", "Steady Reel, net € per 1k", "Viral Reel, net € per 1k", "Viral: comment reply p95 (min)",
                   "Viral: lost"], rows)


def paired_table(s: dict) -> str:
    names = {"compiled_vs_llm": "Compiled vs LLM on every message", "compiled_vs_keyword": "Compiled vs keyword flow",
             "compiled_vs_untuned": "Tuned vs default thresholds", "guard_compiled": "Guard on vs off (compiled)",
             "guard_llm": "Guard on vs off (LLM on every message)", "priority_vs_fifo_viral": "Priority vs arrival order (viral only)"}
    rows = [[lab, eur(p["mean"]), f"{eur(p['lo'])} to {eur(p['hi'])}", f"{p['share_positive'] * p['runs']:.0f} of {p['runs']}"]
            for k, lab in names.items() for p in [s["paired"][k]]]
    return _table(["Comparison (same followers)", "Difference, net € per 1k", "95% bootstrap interval", "Runs where it helped"], rows)


def proxy_table(s: dict) -> str:
    rows = [[LABEL[d], num(v["proxy"], 3), pct(v["violation_rate"], 2), eur(v["net_eur_per_1k"])] for d, v in s["proxy"]["by_design"].items()]
    return _table(["Design", "Reaction score (no labels)", "Rule broken (truth)", "Net € per 1k (truth)"], rows)


def sensitivity_table(s: dict) -> str:
    rows = [[f"×{r['scale']:.2f} ({pct(r['mean_llm_accuracy'], 0)} mean)", eur(r["llm_every_turn"]), eur(r["compiled"]),
             f"{100 * (r['compiled'] / r['llm_every_turn'] - 1):+.1f}%", pct(r["llm_every_turn_wrong"], 2), pct(r["compiled_wrong"], 2)]
            for r in s["sensitivity"]]
    return _table(["LLM accuracy (scale of the assumed values)", "LLM on every message", "Compiled", "Compiled advantage",
                   "Wrong (LLM)", "Wrong (compiled)"], rows)


def load_table(s: dict) -> str:
    L = s["load"]
    rows = [["Peak arrival rate, one account, viral Reel", f"{L['peak_msgs_per_s_per_account']:.2f} msg/s", ""],
            ["Deterministic path, one message (p50 / p95)", f"{L['det_single_p50_ms']:.1f} / {L['det_single_p95_ms']:.1f} ms", "measured, 1 CPU core"],
            ["Deterministic path, batched", f"{L['det_batch_msgs_per_s']:,.0f} msg/s", "measured, 1 CPU core"],
            ["LLM calls per second at peak", f"{L['llm_every_turn']['llm_calls_per_s_at_peak']:.2f}",
             f"compiled: {L['compiled']['llm_calls_per_s_at_peak']:.2f}"],
            ["LLM concurrency needed at peak (Little's law)", f"{L['llm_every_turn']['llm_concurrency_needed']:.1f}",
             f"compiled: {L['compiled']['llm_concurrency_needed']:.1f}"],
            ["LLM spend at 10M messages a day", f"${L['llm_every_turn']['llm_usd_per_day_at_10m']:,.0f} / day",
             f"compiled: ${L['compiled']['llm_usd_per_day_at_10m']:,.0f} / day"],
            ["Binding limit in a spike", "Meta private replies, 750 per hour per account", "not the LLM, not the CPU"]]
    return _table(["", "LLM on every message", "Compiled / note"], rows, "|---|---:|---|")


def campaign_table(s: dict) -> str:
    rows = []
    for cid in s["campaigns"]:
        ci, bc = s["compile"][cid], s["by_campaign"][cid]
        th = ci["thresholds"]
        rows.append([cid, str(ci["products"]), f"{ci['synthetic_examples']:,}", f"{ci['seconds']:.1f} s",
                     f"{th['tau_intent']:.1f} / {th['tau_ret']:.1f} / {th['tau_low']:.2f}", pct(bc["compiled"]["llm_share"]),
                     eur(bc["llm_every_turn"]["net_eur_per_1k"]), eur(bc["compiled"]["net_eur_per_1k"])])
    return _table(["Campaign", "Products", "Synthetic examples", "Compile time", "Thresholds (intent / retrieval / give-up)",
                   "LLM share", "LLM every msg, € per 1k", "Compiled, € per 1k"], rows)


def bench_table(b: dict | None) -> str:
    if not b:
        return "_Run `cac bench`._"
    rows = []
    for size in b["sizes"]:
        best = {}
        for r in size["rows"]:
            if r["index"] in ("exact", "int8"):
                best[r["index"]] = r
            elif r["recall"] >= 0.99 and r["index"] not in best:
                best[r["index"]] = r
        for r in size["rows"]:
            if r["index"] not in best or (best[r["index"]]["recall"] < 0.99 and r["recall"] > best[r["index"]]["recall"]):
                if r["index"] not in best or best[r["index"]]["recall"] < 0.99:
                    best[r["index"]] = r
        for k in ("exact", "int8", "ivf", "hnsw"):
            r = best[k]
            rows.append([f"{size['n']:,}", k + ("" if r["param"] == "-" else f" ({r['param']})"), pct(r["recall"]),
                         f"{r['p50_ms']:.2f}", f"{r['p95_ms']:.2f}", f"{r['distances_per_query']:,.0f}", f"{r['mb']:.1f}",
                         f"{r['build_s']:.1f}"])
    return _table(["Items", "Index (first setting reaching 99% recall, else its best)", "Recall@10", "p50 ms", "p95 ms", "Distances per query",
                   "Memory MB", "Build s"], rows)


def claims_md(claims: list[dict]) -> str:
    def f(v):
        return "–" if v is None else (f"{v:,.3f}" if isinstance(v, float) else str(v))
    return _table(["", "Claim", "Measured", "Against"],
                  [["✅" if c["passed"] else "❌", c["claim"], f(c["value"]), f(c["against"])] for c in claims], "|---|---|---:|---:|")


def dev_vs_heldout(dev: dict, held: dict) -> str:
    keys = [("net_eur_per_1k", "Net € per 1k", eur), ("correct_rate", "Right first action", pct), ("llm_share", "LLM share", pct),
            ("wrong_rate", "Wrong answers", lambda v: pct(v, 2))]
    rows = [[LABEL[d].replace("**", ""), lab, f(dev["designs"][d][k]), f(held["designs"][d][k])]
            for d in ("llm_every_turn", "compiled") for k, lab, f in keys]
    return _table(["Design", "Measure", "Dev creators", "Held-out creators"], rows, "|---|---|---:|---:|")


def traces_md(s: dict) -> str:
    t = (s.get("traces") or {}).get("compiled") or []
    rows = [[f"`{x['text'][:60]}`", x["channel"], x["intent"], x["route"], x["action"] + (f" (guard: {x['guard']})" if x["guard"] else ""),
             x["grade"], "lost" if x["lost"] else ("–" if x["delay_min"] is None else f"{x['delay_min']:.1f} min")] for x in t[:10]]
    return _table(["Message", "Where", "Truth", "Route", "Action", "Graded", "Reply after"], rows, "|---|---|---|---|---|---|---:|")


def build() -> dict:
    dev = _load("dev")
    if dev is None:
        raise SystemExit("run `cac dev` first")
    held, bench = _load("heldout"), _load("bench")
    primary = held or dev
    claims = evaluate(primary, yaml.safe_load((CONFIG / "evals.yml").read_text(encoding="utf-8")))
    specs = {cid: {"creator": load(cid).creator, "keyword": load(cid).keyword, "task": load(cid).task, "split": load(cid).split,
                   "rules": load(cid).rules, "tools": list(load(cid).tools)} for cid in ids("dev") + ids("heldout")}
    data = {"primary": "heldout" if held else "dev", "dev": dev, "heldout": held, "bench": bench, "claims": claims, "specs": specs}
    m, p = primary["designs"], primary["paired"]
    L = primary["load"]
    cfg = yaml.safe_load((CONFIG / "lab.yml").read_text(encoding="utf-8"))
    vars_ = {
        "primary": ("the two held-out creators (travel presets, slow fashion), with wording never seen during development"
                    if held else "the development creators (held-out not run yet)"),
        "headline": headline(primary), "designs_table": designs_table(primary), "money_table": money_table(primary),
        "scenario_table": scenario_table(primary), "paired_table": paired_table(primary), "proxy_table": proxy_table(primary),
        "sensitivity_table": sensitivity_table(primary), "load_table": load_table(primary), "campaign_table": campaign_table(primary),
        "bench_table": bench_table(bench), "claims": claims_md(claims), "claims_held": f"{sum(c['passed'] for c in claims)} of {len(claims)}",
        "dev_vs_heldout": dev_vs_heldout(dev, held) if held else "_The held-out creators have not been run._",
        "traces": traces_md(primary), "messages": f"{primary['messages']:,}", "seeds": ", ".join(map(str, primary["seeds"])),
        "runs": str(p["compiled_vs_llm"]["runs"]),
        "c_net": eur(m["compiled"]["net_eur_per_1k"]), "l_net": eur(m["llm_every_turn"]["net_eur_per_1k"]),
        "k_net": eur(m["keyword_flow"]["net_eur_per_1k"]),
        "x_keyword": f"{m['compiled']['net_eur_per_1k'] / m['keyword_flow']['net_eur_per_1k']:.1f}",
        "d_llm": eur(p["compiled_vs_llm"]["mean"]), "d_llm_lo": eur(p["compiled_vs_llm"]["lo"]), "d_llm_hi": eur(p["compiled_vs_llm"]["hi"]),
        "llm_share": pct(m["compiled"]["llm_share"], 0), "spend_cut": pct(1 - m["compiled"]["llm_cost_per_1k"] / m["llm_every_turn"]["llm_cost_per_1k"], 0),
        "dev_d_llm": eur(dev["paired"]["compiled_vs_llm"]["mean"]), "dev_d_llm_lo": eur(dev["paired"]["compiled_vs_llm"]["lo"]),
        "dev_d_llm_hi": eur(dev["paired"]["compiled_vs_llm"]["hi"]),
        "dev_c_wrong": pct(dev["designs"]["compiled"]["wrong_rate"], 2), "dev_l_wrong": pct(dev["designs"]["llm_every_turn"]["wrong_rate"], 2),
        "c_wrong": pct(m["compiled"]["wrong_rate"], 2), "l_wrong": pct(m["llm_every_turn"]["wrong_rate"], 2),
        "ng_viol": pct(m["llm_no_guard"]["violation_rate"], 1), "guard_eur": eur(p["guard_llm"]["mean"]),
        "prio_eur": eur(p["priority_vs_fifo_viral"]["mean"]), "tune_eur": eur(p["compiled_vs_untuned"]["mean"]),
        "tau": f"{primary['proxy']['tau_mean']:.2f}", "blind": pct(primary["proxy"]["blind_spot_share"], 0),
        "dm_p50": f"{1000 * m['compiled']['dm_reply_p50_s']:.0f} ms", "dm_p50_llm": f"{m['llm_every_turn']['dm_reply_p50_s']:.1f} s",
        "spend_day_llm": f"${L['llm_every_turn']['llm_usd_per_day_at_10m']:,.0f}", "spend_day_c": f"${L['compiled']['llm_usd_per_day_at_10m']:,.0f}",
        "sens_low": f"{100 * (primary['sensitivity'][0]['compiled'] / primary['sensitivity'][0]['llm_every_turn'] - 1):+.0f}%",
        "cap": str(cfg["meta"]["private_replies_per_hour"]), "team": str(cfg["team"]["replies_per_hour"]),
    }
    text = (ROOT / "docs" / "README.template.md").read_text(encoding="utf-8")
    text = re.sub(r"\{\{(\w+)\}\}", lambda x: vars_[x.group(1)], text)
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    (WEB_DATA / "report.json").write_text(json.dumps(data, indent=1, sort_keys=True, default=float) + "\n", encoding="utf-8")
    (ROOT / "README.md").write_text(text, encoding="utf-8")
    return data


def render() -> None:
    data = build()
    print(f"README.md and web/public/data/report.json from {data['primary']} results", file=sys.stderr)


def check() -> int:
    problems = lock.check()
    for p in problems:
        print(f"LOCK: {p}")
    held = _load("heldout")
    claims = evaluate(held or _load("dev"), yaml.safe_load((CONFIG / "evals.yml").read_text(encoding="utf-8")))
    for c in claims:
        print(f"{'PASS' if c['passed'] else 'FAIL'}  {c['id']}: {c['value']} vs {c['against']}")
    print(f"{sum(c['passed'] for c in claims)} of {len(claims)} claims hold on {'held-out' if held else 'dev'}")
    return 1 if problems else 0
