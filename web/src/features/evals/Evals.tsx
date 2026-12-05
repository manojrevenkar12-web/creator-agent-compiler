import type { Split } from "../../shared/types";
import { DESIGNS, LABEL, eur, num, pct } from "../../shared/format";
import styles from "./Evals.module.css";

/** The reaction score a live system could compute, set against the truth only the simulation knows. */
export function Evals({ s }: { s: Split }) {
  const rows = DESIGNS.map((d) => ({ d, ...s.proxy.by_design[d] }));
  return (
    <div className={styles.wrap}>
      <div className={styles.copy}>
        <p>
          A live system never sees what a follower wanted. It sees a reply, a click, a complaint or silence. Scored that way, the designs rank
          much as they do on true value: Kendall τ <strong className="num">{num(s.proxy.tau_mean, 2)}</strong>.
        </p>
        <p>
          But a follower who gets a discount code they should not have is happy, not angry. In <strong className="num">{pct(s.proxy.blind_spot_share, 0)}</strong> of
          runs the reaction score rates the LLM without its guard as good as the guarded one, though it is worth less. A release gate needs the
          rule checks too.
        </p>
      </div>
      <table className={styles.table}>
        <caption className={styles.caption}>Reaction score against the truth</caption>
        <thead>
          <tr><th scope="col">Design</th><th scope="col">Reaction score</th><th scope="col">Rule broken</th><th scope="col">Net per 1k</th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.d} className={r.violation_rate > 0 ? styles.flag : undefined}>
              <th scope="row">{LABEL[r.d]}</th>
              <td className="num">{num(r.proxy, 3)}</td>
              <td className="num">{pct(r.violation_rate, 2)}</td>
              <td className="num">{eur(r.net_eur_per_1k)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
