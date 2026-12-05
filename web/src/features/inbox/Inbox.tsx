import { motion, useReducedMotion } from "framer-motion";
import type { Split } from "../../shared/types";
import { ACTION_LABEL, eur, pct, secs } from "../../shared/format";
import styles from "./Inbox.module.css";

const ROUTE: Record<string, { label: string; cls: string }> = {
  det: { label: "in code", cls: "code" }, llm: { label: "LLM", cls: "llm" }, rule: { label: "rule", cls: "today" }, none: { label: "no reply", cls: "today" },
};

/** The hero: real messages from the simulated Reel, each tagged with how the compiled agent handled it. */
export function Inbox({ s, split, hasHeldout, onSplit }: { s: Split; split: string; hasHeldout: boolean; onSplit: (v: "heldout" | "dev") => void }) {
  const reduce = useReducedMotion();
  const c = s.designs.compiled;
  const l = s.designs.llm_every_turn;
  const p = s.paired.compiled_vs_llm;
  const traces = (s.traces?.compiled ?? []).slice(0, 7);
  const det = c.det_share ?? 0;

  return (
    <section className={styles.hero} aria-labelledby="hero-title">
      <div className={styles.copy}>
        <h1 id="hero-title">Most creator DMs never need a model.</h1>
        <p className={styles.sub}>
          A creator's campaign — the task, the tools, the rules — compiled into an Instagram DM agent.{" "}
          <span className="num">{pct(det, 0)}</span> of messages are answered in code in about {secs(c.dm_reply_p50_s)};
          the LLM takes the rest. It earns <span className="num">{eur(c.net_eur_per_1k)}</span> per 1,000 messages against{" "}
          <span className="num">{eur(l.net_eur_per_1k)}</span> for the LLM on every message ({p.mean >= 0 ? "+" : ""}{eur(p.mean)}, 95% interval{" "}
          {eur(p.lo)} to {eur(p.hi)}), with <span className="num">{pct(1 - (c.llm_cost_per_1k ?? 0) / (l.llm_cost_per_1k ?? 1), 0)}</span> less LLM spend
          and no broken rules.
        </p>
        {hasHeldout && (
          <div className={styles.toggle} role="radiogroup" aria-label="Which creators">
            {([["heldout", "Held-out creators"], ["dev", "Development creators"]] as const).map(([v, lab]) => (
              <button key={v} role="radio" aria-checked={split === v} className={split === v ? styles.on : undefined} onClick={() => onSplit(v)}>
                {lab}
              </button>
            ))}
          </div>
        )}
        <div className={styles.share} aria-label={`Compiled agent: ${pct(det, 0)} answered in code, ${pct(c.llm_share, 0)} by the LLM`}>
          <span className={styles.code} style={{ flexGrow: det }}>in code · {pct(det, 0)}</span>
          <span className={styles.llm} style={{ flexGrow: c.llm_share ?? 0 }}>LLM · {pct(c.llm_share, 0)}</span>
        </div>
      </div>
      <ol className={styles.inbox} aria-label="Messages from a viral Reel and what the agent did">
        {traces.length === 0 && <li className={styles.none}>No traces in this report.</li>}
        {traces.map((t, i) => {
          const r = ROUTE[t.route] ?? ROUTE.none;
          return (
            <motion.li
              key={`${split}-${i}`}
              className={styles.msg}
              initial={reduce ? false : { opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.32, delay: reduce ? 0 : 0.06 * i, ease: [0.2, 0, 0, 1] }}
            >
              <p className={styles.bubble}>{t.text}</p>
              <p className={styles.meta}>
                <span className={`${styles.chip} ${styles[r.cls]}`}>{r.label}</span>
                {ACTION_LABEL[t.action] ?? t.action}
                {t.guard && <span className={styles.guard}> · guard: {t.guard.replace("_", " ")}</span>}
                {t.grade !== "correct" && <span className={styles.grade}> · {t.grade}</span>}
              </p>
            </motion.li>
          );
        })}
      </ol>
    </section>
  );
}
