"""The study: every design on the same followers, for each campaign, seed and scenario of a split; then paired
comparisons, the label-free proxy checked against the truth, a load sheet for the platform team, and an LLM
accuracy sensitivity sweep."""
from __future__ import annotations

import itertools
import sys
import time

import numpy as np
import yaml
from scipy.stats import kendalltau

from cac import llm
from cac.compiler.compile import compile_campaign
from cac.paths import CONFIG
from cac.runtime.designs import DESIGNS, SCHEDULER, decide
from cac.runtime.sim import simulate
from cac.spec import ids, load
from cac.world.followers import generate

SCALARS = ("net_eur_per_1k", "correct_rate", "wrong_rate", "violation_rate", "handoff_rate", "miss_rate", "lost_rate",
           "llm_share", "det_share", "guard_rate", "llm_cost_per_1k", "comment_reply_p50_min", "comment_reply_p95_min",
           "dm_reply_p50_s", "dm_reply_p95_s", "proxy")


def config() -> dict:
    return yaml.safe_load((CONFIG / "lab.yml").read_text(encoding="utf-8"))


def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _mean(vals: list) -> float | None:
    v = [x for x in vals if x is not None]
    return float(np.mean(v)) if v else None


def _boot(diffs: list[float], n: int = 4000) -> dict:
    a = np.asarray(diffs, dtype=float)
    rng = np.random.default_rng(0)
    means = a[rng.integers(0, len(a), size=(n, len(a)))].mean(axis=1)
    return {"mean": float(a.mean()), "lo": float(np.percentile(means, 2.5)), "hi": float(np.percentile(means, 97.5)),
            "runs": len(a), "share_positive": float((a > 0).mean())}


def det_latency(agent, msgs) -> dict:
    sample = [m for m in msgs[:300]]
    lat = []
    for m in sample:
        t = time.perf_counter()
        agent.decide([m])
        lat.append((time.perf_counter() - t) * 1000)
    t = time.perf_counter()
    feats = agent.features([m.text for m in msgs])
    agent.decide(msgs, feats)
    batch = len(msgs) / (time.perf_counter() - t)
    return {"single_p50_ms": float(np.percentile(lat, 50)), "single_p95_ms": float(np.percentile(lat, 95)),
            "batch_msgs_per_s": float(batch)}


def run_split(split: str, cfg: dict | None = None) -> dict:
    cfg = cfg or config()
    seeds = cfg["seeds"][split]
    campaigns = ids(split)
    agents, compile_info = {}, {}
    for cid in campaigns:
        t = time.perf_counter()
        a = compile_campaign(load(cid), cfg)
        agents[cid] = a
        compile_info[cid] = {"seconds": time.perf_counter() - t, "thresholds": a.tune_report["chosen"],
                             "synthetic_examples": a.tune_report["synthetic_examples"],
                             "synthetic_llm_share": next(r["llm_share"] for r in a.tune_report["grid"]
                                                         if all(r[k] == v for k, v in a.tune_report["chosen"].items())),
                             "products": len(load(cid).products), "faq": len(load(cid).faq)}
        _log(f"[{split}] compiled {cid} in {compile_info[cid]['seconds']:.1f}s -> {a.tune_report['chosen']}")
    runs, traces, series, latency, sens = [], None, {}, {}, []
    for cid, seed, sc in itertools.product(campaigns, seeds, cfg["scenarios"]):
        c, a = load(cid), agents[cid]
        msgs = generate(c, cfg["world"], seed, sc)
        feats = a.features([m.text for m in msgs])
        if cid not in latency and sc == "steady":
            latency[cid] = det_latency(a, msgs)
        det_ms = latency.get(cid, {}).get("single_p50_ms", 1.0)
        want_series = sc == "viral" and seed == seeds[0] and cid == campaigns[0]
        for d in DESIGNS:
            ds = decide(d, msgs, c, cfg, a, feats)
            r = simulate(msgs, ds, c, cfg, SCHEDULER.get(d, "priority"), det_ms=det_ms,
                         series=want_series and d in ("compiled", "compiled_fifo", "keyword_flow"))
            recs = r.pop("records")
            if want_series and "series" in r:
                series[d] = r.pop("series")
            if want_series and d in ("compiled", "llm_no_guard"):
                traces = traces or {}
                traces[d] = _traces(msgs, ds, recs, d)
            runs.append({"campaign": cid, "seed": seed, "scenario": sc, "design": d, **r})
        for scale in cfg["llm"]["sensitivity_scale"]:
            for d in ("llm_every_turn", "compiled"):
                r = simulate(msgs, decide(d, msgs, c, cfg, a, feats, llm_scale=scale), c, cfg, "priority", det_ms=det_ms)
                sens.append({"scale": scale, "design": d, "net_eur_per_1k": r["net_eur_per_1k"], "wrong_rate": r["wrong_rate"],
                             "campaign": cid, "seed": seed, "scenario": sc})
        _log(f"[{split}] {cid} seed {seed} {sc}: compiled {next(x['net_eur_per_1k'] for x in runs[-len(DESIGNS):] if x['design'] == 'compiled'):.0f} €/1k")
    return aggregate(split, cfg, campaigns, seeds, runs, compile_info, latency, series, traces, sens)


def _traces(msgs, ds, recs, design: str, n: int = 14) -> list[dict]:
    rng = np.random.default_rng(7)
    pool = list(range(len(msgs)))
    if design == "llm_no_guard":
        pool = [i for i in pool if recs[i].grade in ("violation", "wrong")]
    else:
        by = {}
        for i in pool:
            by.setdefault((recs[i].route, recs[i].intent), []).append(i)
        pool = [v[int(rng.integers(len(v)))] for v in by.values()]
    pick = sorted(rng.choice(pool, size=min(n, len(pool)), replace=False).tolist())
    out = []
    for i in pick:
        m, d, r = msgs[i], ds[i], recs[i]
        delay = (r.sent_at - m.t) if r.sent_at is not None else (r.human_at - m.t) if r.human_at is not None else None
        out.append({"text": m.text, "channel": m.channel, "intent": m.intent, "route": d.route, "action": d.action,
                    "grade": r.grade, "guard": d.guard, "delay_min": delay, "lost": r.lost, "eur": r.eur})
    return out


def aggregate(split, cfg, campaigns, seeds, runs, compile_info, latency, series, traces, sens) -> dict:
    designs = {}
    for d in DESIGNS:
        rs = [r for r in runs if r["design"] == d]
        row = {k: _mean([r[k] for r in rs]) for k in SCALARS}
        per_seed = [np.mean([r["net_eur_per_1k"] for r in rs if r["seed"] == s]) for s in seeds]
        row["net_eur_per_1k_sd"] = float(np.std(per_seed))
        row["funnel"] = {k: int(sum(r["funnel"][k] for r in rs)) for k in rs[0]["funnel"]}
        row["money"] = {k: float(sum(r[k] for r in rs) / sum(r["messages"] for r in rs) * 1000)
                        for k in ("lead_eur", "order_eur", "saved_eur", "penalties_eur", "llm_cost_eur", "human_cost_eur")}
        designs[d] = row
    by_scenario = {sc: {d: {k: _mean([r[k] for r in runs if r["design"] == d and r["scenario"] == sc]) for k in SCALARS}
                        for d in DESIGNS} for sc in cfg["scenarios"]}
    by_campaign = {cid: {d: {k: _mean([r[k] for r in runs if r["design"] == d and r["campaign"] == cid])
                             for k in ("net_eur_per_1k", "llm_share", "correct_rate")} for d in DESIGNS} for cid in campaigns}

    def paired(a: str, b: str, scenario: str | None = None, metric: str = "net_eur_per_1k") -> dict:
        key = lambda r: (r["campaign"], r["seed"], r["scenario"])  # noqa: E731
        ra = {key(r): r[metric] for r in runs if r["design"] == a and (scenario is None or r["scenario"] == scenario)}
        rb = {key(r): r[metric] for r in runs if r["design"] == b and (scenario is None or r["scenario"] == scenario)}
        return _boot([ra[k] - rb[k] for k in ra])

    paired_ = {"compiled_vs_llm": paired("compiled", "llm_every_turn"),
               "compiled_vs_keyword": paired("compiled", "keyword_flow"),
               "compiled_vs_untuned": paired("compiled", "compiled_untuned"),
               "guard_compiled": paired("compiled", "compiled_no_guard"),
               "guard_llm": paired("llm_every_turn", "llm_no_guard"),
               "priority_vs_fifo_viral": paired("compiled", "compiled_fifo", "viral")}

    taus, blind = [], []
    groups = {(r["campaign"], r["seed"], r["scenario"]) for r in runs}
    for g in sorted(groups):
        rs = {r["design"]: r for r in runs if (r["campaign"], r["seed"], r["scenario"]) == g}
        taus.append(kendalltau([rs[d]["proxy"] for d in DESIGNS], [rs[d]["net_eur_per_1k"] for d in DESIGNS]).statistic)
        a, b = rs["llm_no_guard"], rs["llm_every_turn"]
        blind.append((a["proxy"] >= b["proxy"] - 0.01) and a["net_eur_per_1k"] < b["net_eur_per_1k"])
    proxy = {"tau_mean": float(np.mean(taus)), "tau_min": float(np.min(taus)), "groups": len(taus),
             "blind_spot_share": float(np.mean(blind)),
             "by_design": {d: {"proxy": designs[d]["proxy"], "violation_rate": designs[d]["violation_rate"],
                               "net_eur_per_1k": designs[d]["net_eur_per_1k"]} for d in DESIGNS}}

    viral = [r for r in runs if r["scenario"] == "viral"]
    n_viral = cfg["world"]["messages"]["viral"]
    peak_per_s = n_viral * 0.8 / 90.0 / 60.0  # exponential arrivals with mean 90 min: the rate at t = 0
    lat_med = cfg["llm"]["latency_median_s"] * float(np.exp(cfg["llm"]["latency_sigma"] ** 2 / 2))
    load_ = {"peak_msgs_per_s_per_account": peak_per_s,
             "det_single_p50_ms": _mean([v["single_p50_ms"] for v in latency.values()]),
             "det_single_p95_ms": _mean([v["single_p95_ms"] for v in latency.values()]),
             "det_batch_msgs_per_s": _mean([v["batch_msgs_per_s"] for v in latency.values()]),
             "llm_mean_latency_s": lat_med, "llm_call_usd": llm.call_cost_usd(cfg)}
    for d in ("llm_every_turn", "compiled"):
        share = designs[d]["llm_share"]
        load_[d] = {"llm_calls_per_s_at_peak": peak_per_s * share,
                    "llm_concurrency_needed": peak_per_s * share * lat_med,
                    "llm_usd_per_1m_messages": 1000 * designs[d]["llm_cost_per_1k"],
                    "llm_usd_per_day_at_10m": 10 * 1000 * designs[d]["llm_cost_per_1k"],
                    "comment_reply_p95_min_viral": _mean([r["comment_reply_p95_min"] for r in viral if r["design"] == d])}
    sensitivity = []
    for scale in cfg["llm"]["sensitivity_scale"]:
        row = {"scale": scale}
        for d in ("llm_every_turn", "compiled"):
            row[d] = _mean([s["net_eur_per_1k"] for s in sens if s["scale"] == scale and s["design"] == d])
            row[f"{d}_wrong"] = _mean([s["wrong_rate"] for s in sens if s["scale"] == scale and s["design"] == d])
        row["mean_llm_accuracy"] = float(np.mean([min(a * scale, 0.999) for a in cfg["llm"]["accuracy"].values()]))
        sensitivity.append(row)
    return {"split": split, "seeds": seeds, "campaigns": campaigns, "scenarios": cfg["scenarios"],
            "messages": int(sum(r["messages"] for r in runs if r["design"] == "compiled")),
            "designs": designs, "by_scenario": by_scenario, "by_campaign": by_campaign, "paired": paired_,
            "proxy": proxy, "load": load_, "sensitivity": sensitivity, "compile": compile_info,
            "traces": traces, "series": series}
