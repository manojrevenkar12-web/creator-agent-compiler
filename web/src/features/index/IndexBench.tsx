import { useState } from "react";
import type { Report } from "../../shared/types";
import { num, pct } from "../../shared/format";
import styles from "./IndexBench.module.css";

/** For each index, the first setting that reaches 99% recall (or its best), at one catalog size. */
export function IndexBench({ bench }: { bench: Report["bench"] }) {
  const [i, setI] = useState(0);
  if (!bench || bench.sizes.length === 0) return <p>No benchmark in this report. Run <code>cac bench</code>.</p>;
  const size = bench.sizes[Math.min(i, bench.sizes.length - 1)];
  const pickBest = (name: string) => {
    const rows = size.rows.filter((r) => r.index === name);
    return rows.find((r) => r.recall >= 0.99) ?? rows.reduce((a, b) => (b.recall > a.recall ? b : a));
  };
  const rows = ["exact", "int8", "ivf", "hnsw"].map(pickBest);
  const slowest = Math.max(...rows.map((r) => r.p50_ms));
  return (
    <div className={styles.wrap}>
      <div className={styles.tabs} role="tablist" aria-label="Catalog size">
        {bench.sizes.map((s, j) => (
          <button key={s.n} role="tab" aria-selected={j === i} className={j === i ? styles.on : undefined} onClick={() => setI(j)}>
            {s.n.toLocaleString("en-GB")} items
          </button>
        ))}
      </div>
      <table className={styles.table} role="tabpanel">
        <thead>
          <tr><th scope="col">Index</th><th scope="col">Recall@{bench.k}</th><th scope="col">Median query</th><th scope="col">Distances per query</th><th scope="col">Memory</th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.index}>
              <th scope="row">{r.index}{r.param !== "-" ? ` (${r.param})` : ""}</th>
              <td className="num">{pct(r.recall)}</td>
              <td>
                <span className={styles.bar}><span style={{ width: `${(r.p50_ms / slowest) * 100}%` }} /></span>
                <span className="num">{num(r.p50_ms, 2)} ms</span>
              </td>
              <td className="num">{Math.round(r.distances_per_query).toLocaleString("en-GB")}</td>
              <td className="num">{num(r.mb, 1)} MB</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className={styles.note}>
        One creator's catalog is a few hundred products, so the agent uses exact search. IVF is the step up for marketplace-size catalogs. The
        HNSW here is pure Python: it computes few distances but each one costs more than a matrix product.
      </p>
    </div>
  );
}
