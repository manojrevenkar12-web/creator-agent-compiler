import { motion, useReducedMotion } from "framer-motion";
import { useState } from "react";
import type { Split } from "../../shared/types";
import { DESIGNS, FAMILY, LABEL, eur, pct } from "../../shared/format";
import styles from "./Designs.module.css";

const MEASURES = [
  { key: "net_eur_per_1k", label: "Net value", note: "Leads, orders and support saved, minus mistakes, team time and LLM spend, per 1,000 messages.", fmt: eur },
  { key: "llm_cost_per_1k", label: "LLM spend", note: "Dollars per million messages at the assumed price.", fmt: (v: number) => `$${Math.round(v * 1000).toLocaleString("en-GB")}`, lower: true },
  { key: "correct_rate", label: "Right first action", note: "The first action matched what the follower actually wanted.", fmt: (v: number) => pct(v) },
  { key: "wrong_rate", label: "Wrong answers", note: "Answered, and wrong: the wrong product, the wrong FAQ, a made-up fact.", fmt: (v: number) => pct(v, 2), lower: true },
  { key: "violation_rate", label: "Rule broken", note: "A code for someone who never commented the keyword, a promised refund, a forbidden claim.", fmt: (v: number) => pct(v, 2), lower: true },
] as const;

export function Designs({ s }: { s: Split }) {
  const reduce = useReducedMotion();
  const [key, setKey] = useState<string>(MEASURES[0].key);
  const m = MEASURES.find((x) => x.key === key)!;
  const vals = DESIGNS.map((d) => ({ d, v: (s.designs[d]?.[key] as number) ?? 0, sd: key === "net_eur_per_1k" ? (s.designs[d]?.net_eur_per_1k_sd as number) : 0 }));
  const max = Math.max(...vals.map((x) => x.v + (x.sd ?? 0))) * 1.08 || 1;

  return (
    <figure className={styles.fig} aria-label="Designs compared">
      <fieldset className={styles.picker}>
        <legend className={styles.legend}>Measure</legend>
        {MEASURES.map((x) => (
          <label key={x.key} className={x.key === key ? styles.on : undefined}>
            <input type="radio" name="measure" checked={x.key === key} onChange={() => setKey(x.key)} />
            {x.label}
          </label>
        ))}
      </fieldset>
      <p className={styles.note}>{m.note}{"lower" in m && m.lower ? " Lower is better." : ""}</p>
      <ul className={styles.rows}>
        {vals.map(({ d, v, sd }) => (
          <li key={d} className={d === "compiled" ? `${styles.row} ${styles.lead}` : styles.row}>
            <span className={styles.name}>{LABEL[d]}</span>
            <span className={styles.track}>
              {sd > 0 && <span className={styles.whisker} style={{ left: `${((v - sd) / max) * 100}%`, width: `${((2 * sd) / max) * 100}%` }} />}
              <motion.span
                className={`${styles.dot} ${styles[FAMILY[d]]}`}
                initial={false}
                animate={{ left: `${(v / max) * 100}%` }}
                transition={{ duration: reduce ? 0 : 0.28, ease: [0.2, 0, 0, 1] }}
              />
            </span>
            <span className={`${styles.value} num`}>{m.fmt(v)}</span>
          </li>
        ))}
      </ul>
      <ul className={styles.key} aria-label="Colour key">
        <li><span className={`${styles.sw} ${styles.today}`} />today's keyword flow</li>
        <li><span className={`${styles.sw} ${styles.llm}`} />LLM-only designs</li>
        <li><span className={`${styles.sw} ${styles.code}`} />compiled agent and its ablations</li>
        {key === "net_eur_per_1k" && <li><span className={styles.whiskerKey} />spread across {s.seeds.length} seeds</li>}
      </ul>
    </figure>
  );
}
